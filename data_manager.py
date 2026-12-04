"""SQLite-backed template library; originals are copied, never edited."""
from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
import json
import os
import shutil
import sqlite3
import tempfile
import uuid

from extractor import ExtractionError, inspect_presentation


def default_data_dir() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local")) / "SlideMold"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share")) / "slide-mold"


def _now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


class TemplateLibrary:
    def __init__(self, directory=None):
        self.directory = Path(directory or default_data_dir()).resolve()
        self.originals = self.directory / "originals"
        self.originals.mkdir(parents=True, exist_ok=True)
        self.generated = self.directory / "generated"
        self.generated.mkdir(parents=True, exist_ok=True)
        self.database = self.directory / "library.sqlite3"
        with self.connection() as connection:
            connection.executescript("""
                CREATE TABLE IF NOT EXISTS templates (
                    id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL DEFAULT '未分类',
                    tags TEXT NOT NULL DEFAULT '', description TEXT NOT NULL DEFAULT '',
                    original_name TEXT NOT NULL, stored_name TEXT NOT NULL UNIQUE,
                    sha256 TEXT NOT NULL UNIQUE, slide_count INTEGER NOT NULL,
                    text_count INTEGER NOT NULL, replacements TEXT NOT NULL DEFAULT '{}',
                    created_at TEXT NOT NULL, updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS exports (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    template_id TEXT NOT NULL REFERENCES templates(id) ON DELETE CASCADE,
                    destination TEXT NOT NULL, stored_name TEXT NOT NULL DEFAULT '',
                    changed_count INTEGER NOT NULL, exported_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS text_index (
                    template_id TEXT PRIMARY KEY REFERENCES templates(id) ON DELETE CASCADE,
                    content TEXT NOT NULL DEFAULT ''
                );
            """)
            columns = {row[1] for row in connection.execute("PRAGMA table_info(exports)")}
            if "stored_name" not in columns:
                connection.execute("ALTER TABLE exports ADD COLUMN stored_name TEXT NOT NULL DEFAULT ''")

    @contextmanager
    def connection(self):
        connection = sqlite3.connect(self.database, timeout=15)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def import_file(self, source):
        source = Path(source).resolve()
        # Inspect a private snapshot so a changing source cannot invalidate its digest.
        descriptor, temporary = tempfile.mkstemp(prefix="import-", suffix=source.suffix, dir=self.originals)
        os.close(descriptor)
        try:
            shutil.copyfile(source, temporary)
            inspection = inspect_presentation(temporary)
            with self.connection() as connection:
                existing = connection.execute("SELECT id FROM templates WHERE sha256=?", (inspection.sha256,)).fetchone()
                if existing:
                    return self.get(existing["id"]), False
                identifier = uuid.uuid4().hex
                stored_name = identifier + source.suffix.lower()
                destination = self.originals / stored_name
                os.replace(temporary, destination)
                try:
                    connection.execute("""
                        INSERT INTO templates (id,name,original_name,stored_name,sha256,slide_count,text_count,created_at,updated_at)
                        VALUES (?,?,?,?,?,?,?,?,?)
                    """, (identifier, source.stem, source.name, stored_name, inspection.sha256,
                          inspection.slide_count, inspection.slide_text_count, _now(), _now()))
                except Exception:
                    destination.unlink(missing_ok=True)
                    raise
                connection.execute("INSERT INTO text_index (template_id,content) VALUES (?,?)",
                                   (identifier, " ".join(unit.original for unit in inspection.units)[:250000].casefold()))
            return self.get(identifier), True
        finally:
            Path(temporary).unlink(missing_ok=True)

    def get(self, identifier):
        with self.connection() as connection:
            row = connection.execute("SELECT * FROM templates WHERE id=?", (identifier,)).fetchone()
        if row is None:
            raise ExtractionError("这条模板记录已不存在，请刷新列表。")
        return dict(row)

    def list_templates(self, query=""):
        # Literal substring matching also handles %, _, quotes, and Chinese safely.
        query = query.strip().casefold()
        with self.connection() as connection:
            rows = connection.execute("""SELECT t.*, COUNT(e.id) AS export_count,
                COALESCE(GROUP_CONCAT(e.destination,' '),'') AS export_names,
                COALESCE(i.content,'') AS search_text
                FROM templates t LEFT JOIN exports e ON t.id=e.template_id
                LEFT JOIN text_index i ON i.template_id=t.id
                GROUP BY t.id ORDER BY t.updated_at DESC, t.name""").fetchall()
        matching = []
        for item in rows:
            row = dict(item)
            replacements = json.loads(row["replacements"])
            searchable = " ".join(
                str(row[column]) for column in (
                    "name", "category", "tags", "description", "original_name",
                    "export_names", "search_text",
                )
            ) + " " + " ".join(value for value in replacements.values() if isinstance(value, str))
            if not query or query in searchable.casefold():
                matching.append(row)
        return matching

    def update(self, identifier, *, name, category="未分类", tags="", description=""):
        name = name.strip()
        if not name:
            raise ExtractionError("模板名称不能为空。")
        with self.connection() as connection:
            cursor = connection.execute("""UPDATE templates SET name=?,category=?,tags=?,description=?,updated_at=? WHERE id=?""",
                                        (name, category.strip() or "未分类", tags.strip(), description.strip(), _now(), identifier))
            if cursor.rowcount != 1:
                raise ExtractionError("这条模板记录已不存在。")

    def save_replacements(self, identifier, replacements):
        with self.connection() as connection:
            connection.execute("UPDATE templates SET replacements=?,updated_at=? WHERE id=?",
                               (json.dumps(replacements, ensure_ascii=False), _now(), identifier))

    def source_path(self, record):
        path = (self.originals / record["stored_name"]).resolve()
        if path.parent != self.originals.resolve():
            raise ExtractionError("模板库中的文件路径异常。")
        if not path.is_file():
            raise ExtractionError("模板库原稿丢失，请重新导入原始文件。")
        return path

    def delete(self, identifier):
        record = self.get(identifier)
        # Stored filenames are internally generated, not taken from the user.
        path = (self.originals / record["stored_name"]).resolve()
        if path.parent != self.originals.resolve():
            raise ExtractionError("模板库文件路径异常。")
        # Deleting a library entry never deletes exports or the external original.
        generated_paths = [self.export_path(row) for row in self.history(identifier)]
        with self.connection() as connection:
            connection.execute("DELETE FROM templates WHERE id=?", (identifier,))
        path.unlink(missing_ok=True)
        for generated_path in generated_paths:
            if generated_path.parent == self.generated.resolve():
                generated_path.unlink(missing_ok=True)

    def record_export(self, identifier, result):
        stored_name = uuid.uuid4().hex + Path(result.output).suffix.lower()
        destination = self.generated / stored_name
        try:
            shutil.copyfile(result.output, destination)
            with self.connection() as connection:
                connection.execute("""INSERT INTO exports
                    (template_id,destination,stored_name,changed_count,exported_at) VALUES (?,?,?,?,?)""",
                                   (identifier, result.output, stored_name, result.changed_paragraphs, _now()))
        except Exception:
            destination.unlink(missing_ok=True)
            raise

    def export_path(self, row):
        if not row.get("stored_name"):
            return Path(row["destination"]).resolve()
        path = (self.generated / row["stored_name"]).resolve()
        if path.parent != self.generated.resolve():
            raise ExtractionError("提取模板的存储路径异常。")
        return path

    def history(self, identifier=None):
        sql = "SELECT e.*,t.name,t.category,t.tags FROM exports e JOIN templates t ON t.id=e.template_id"
        params = ()
        if identifier:
            sql += " WHERE e.template_id=?"
            params = (identifier,)
        with self.connection() as connection:
            return [dict(row) for row in connection.execute(sql + " ORDER BY e.id DESC", params).fetchall()]

    def stats(self):
        with self.connection() as connection:
            templates, slides = connection.execute("SELECT COUNT(*),COALESCE(SUM(slide_count),0) FROM templates").fetchone()
            exports = connection.execute("SELECT COUNT(*) FROM exports").fetchone()[0]
        return templates, slides, exports
