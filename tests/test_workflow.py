"""Regression checks for saved edits, editable exports, and library persistence."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from lxml import etree
from pptx import Presentation

from data_manager import TemplateLibrary
from extractor import NS, TEMPLATE_TYPE, export_template, inspect_presentation

SOURCE = ROOT / "examples" / "校园创新项目汇报.pptx"


class LibraryWorkflowTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.library = TemplateLibrary(self.root / "library")
        self.record, self.created = self.library.import_file(SOURCE)

    def test_import_deduplicates_and_searches_page_text(self):
        self.assertTrue(self.created)
        same, created = self.library.import_file(SOURCE)
        self.assertFalse(created)
        self.assertEqual(same["id"], self.record["id"])
        self.assertEqual(len(self.library.list_templates("校园低碳")), 1)
        self.assertEqual(self.library.stats(), (1, 5, 0))

    def test_metadata_and_custom_text_survive_reopening(self):
        self.library.update(self.record["id"], name="课程汇报", category="学习", tags="答辩, 100%_完成")
        inspection = inspect_presentation(self.library.source_path(self.record))
        key = inspection.units[0].key
        self.library.save_replacements(self.record["id"], {key: "自定义课程标题"})
        reopened = TemplateLibrary(self.library.directory)
        for query in ("课程汇报", "答辩", "100%_完成", "自定义课程标题"):
            self.assertEqual(len(reopened.list_templates(query)), 1, query)
        self.assertEqual(json.loads(reopened.get(self.record["id"])["replacements"])[key], "自定义课程标题")

    def test_export_preserves_original_and_design_parts(self):
        original_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
        inspection = inspect_presentation(SOURCE)
        title = next(unit for unit in inspection.units if unit.scope == "slide" and unit.original == "校园低碳")
        kept = next(unit for unit in inspection.units if unit.scope == "slide" and unit.original != title.original)
        output = self.root / "课程模板.pptx"
        result = export_template(self.library.source_path(self.record), output,
                                 {title.key: "低碳校园", kept.key: None})
        self.assertEqual(result.slide_count, 5)
        self.assertEqual(hashlib.sha256(SOURCE.read_bytes()).hexdigest(), original_hash)
        texts = {unit.key: unit.original for unit in inspect_presentation(output).units}
        self.assertEqual(texts[title.key], "低碳校园")
        self.assertEqual(texts[kept.key], kept.original)
        before, after = Presentation(SOURCE), Presentation(output)
        self.assertEqual([len(slide.shapes) for slide in before.slides],
                         [len(slide.shapes) for slide in after.slides])
        with zipfile.ZipFile(SOURCE) as source_zip, zipfile.ZipFile(output) as output_zip:
            for name in source_zip.namelist():
                if name.startswith(("ppt/theme/", "ppt/media/", "ppt/charts/", "ppt/slideMasters/", "ppt/slideLayouts/")):
                    self.assertEqual(source_zip.read(name), output_zip.read(name), name)
        self.library.record_export(self.record["id"], result)
        output.unlink()
        reopened = TemplateLibrary(self.library.directory)
        self.assertEqual(len(reopened.list_templates("课程模板.pptx")), 1)
        stored = reopened.export_path(reopened.history()[0])
        self.assertEqual(inspect_presentation(stored).slide_count, 5)

    def test_potx_has_the_template_content_type(self):
        output = self.root / "课程模板.potx"
        export_template(self.library.source_path(self.record), output)
        self.assertEqual(inspect_presentation(output).slide_count, 5)
        with zipfile.ZipFile(output) as archive:
            root = etree.fromstring(archive.read("[Content_Types].xml"))
            content_type = root.xpath("./ct:Override[@PartName='/ppt/presentation.xml']/@ContentType", namespaces=NS)
        self.assertEqual(content_type, [TEMPLATE_TYPE])

    def test_page_numbers_and_short_numeric_labels_stay_compact(self):
        inspection = inspect_presentation(SOURCE)
        page_numbers = [unit for unit in inspection.units if unit.scope == "slide" and unit.role == "页码"]
        self.assertEqual(len(page_numbers), 5)
        output = self.root / "紧凑页码.pptx"
        export_template(self.library.source_path(self.record), output)
        exported = {unit.key: unit.original for unit in inspect_presentation(output).units}
        for unit in page_numbers:
            self.assertEqual(exported[unit.key], unit.original)
        for unit in inspection.units:
            if unit.role == "数据":
                self.assertLessEqual(len(unit.suggested), len(unit.original))

    def test_delete_keeps_external_source_and_export(self):
        output = self.root / "保留的外部文件.pptx"
        result = export_template(self.library.source_path(self.record), output)
        self.library.record_export(self.record["id"], result)
        private_source = self.library.source_path(self.record)
        private_export = self.library.export_path(self.library.history()[0])
        self.library.delete(self.record["id"])
        self.assertEqual(self.library.stats(), (0, 0, 0))
        self.assertFalse(private_source.exists())
        self.assertFalse(private_export.exists())
        self.assertTrue(SOURCE.is_file())
        self.assertTrue(output.is_file())


class DesktopWorkflowTests(unittest.TestCase):
    def setUp(self):
        from ui import TemplateApp
        self.temporary = tempfile.TemporaryDirectory()
        self.library = TemplateLibrary(Path(self.temporary.name) / "library")
        self.record, _ = self.library.import_file(SOURCE)
        self.app = TemplateApp(self.library)
        self.app._load_record(self.record["id"])
        self.app.update()
        self.addCleanup(self.temporary.cleanup)
        self.addCleanup(self.app._close)

    def test_search_saves_the_current_uncommitted_edit(self):
        key = self.app.editor_key
        self.app.replacement_var.set("搜索前尚未点击保存的内容")
        self.app.search_var.set("没有任何匹配的模板")
        self.app.update()
        self.assertIsNone(self.app.record)
        saved = json.loads(self.library.get(self.record["id"])["replacements"])
        self.assertEqual(saved[key], "搜索前尚未点击保存的内容")
        self.app.search_var.set("")
        self.app.update()
        self.assertEqual(self.app.overrides[key], "搜索前尚未点击保存的内容")

    def test_keep_and_reset_are_persistent(self):
        key = self.app.editor_key
        self.app.keep_selected()
        self.assertIsNone(json.loads(self.library.get(self.record["id"])["replacements"])[key])
        self.app.reset_selected()
        self.assertNotIn(key, json.loads(self.library.get(self.record["id"])["replacements"]))

    def test_small_window_keeps_library_and_export_usable(self):
        self.app.geometry("1040x700")
        self.app.update()
        self.assertGreater(self.app.library_tree.winfo_height(), 80)
        for widget in (self.app.export_button, self.app.replacement_entry):
            self.assertTrue(widget.winfo_ismapped())
            bottom = widget.winfo_rooty() + widget.winfo_height()
            self.assertLess(bottom, self.app.winfo_rooty() + self.app.winfo_height())
        self.app.tabs.select(1)
        self.app.update()
        self.assertTrue(self.app.history_tree.winfo_ismapped())
        self.app.tabs.select(0)
        self.app.update()
        self.assertTrue(self.app.export_button.winfo_ismapped())


if __name__ == "__main__":
    unittest.main()
