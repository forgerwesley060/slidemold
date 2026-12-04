"""Conservative, editable PPTX template extraction (Python 3.9+)."""
from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import hashlib
import os
import re
import tempfile
import zipfile

from lxml import etree

NS = {
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "p": "http://schemas.openxmlformats.org/presentationml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "rel": "http://schemas.openxmlformats.org/package/2006/relationships",
    "ct": "http://schemas.openxmlformats.org/package/2006/content-types",
}
PRESENTATION_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml"
TEMPLATE_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.template.main+xml"


class ExtractionError(ValueError):
    """A user-readable file or extraction error."""


@dataclass(frozen=True)
class TextUnit:
    key: str
    part: str
    paragraph_index: int
    scope: str
    page: int
    shape: str
    role: str
    original: str
    suggested: str

    @property
    def location(self) -> str:
        return f"第 {self.page} 页" if self.scope == "slide" else f"{self.role} {self.page}"


@dataclass(frozen=True)
class Inspection:
    slide_count: int
    units: tuple[TextUnit, ...]
    width: int
    height: int
    image_count: int
    chart_count: int
    has_notes: bool
    has_comments: bool
    has_external_links: bool
    sha256: str

    @property
    def slide_text_count(self) -> int:
        return sum(unit.scope == "slide" for unit in self.units)


@dataclass(frozen=True)
class ExportResult:
    output: str
    changed_paragraphs: int
    changed_parts: int
    notes_cleared: int
    slide_count: int


def _xml(data: bytes):
    try:
        return etree.fromstring(data, etree.XMLParser(
            resolve_entities=False, no_network=True, remove_blank_text=False,
        ))
    except (etree.XMLSyntaxError, ValueError) as exc:
        raise ExtractionError("演示文稿包含无法解析的 XML，建议用 PowerPoint 重新另存后导入。") from exc


def _serialize(root) -> bytes:
    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)


def _validate(archive: zipfile.ZipFile):
    entries = archive.infolist()
    names = [info.filename for info in entries]
    if len(entries) > 20000 or len(set(names)) != len(names):
        raise ExtractionError("文件的压缩包结构异常，或包含过多条目。")
    if sum(info.file_size for info in entries) > 1024 ** 3:
        raise ExtractionError("展开后的文件超过 1 GB，请先精简演示文稿。")
    if any(info.file_size > 256 * 1024 ** 2 for info in entries):
        raise ExtractionError("文件中的单个素材超过 256 MB，请先压缩素材。")
    if not {"[Content_Types].xml", "ppt/presentation.xml"}.issubset(names):
        raise ExtractionError("这不是有效的 PPTX / POTX 演示文稿。")
    types = _xml(archive.read("[Content_Types].xml"))
    main = types.xpath("./ct:Override[@PartName='/ppt/presentation.xml']/@ContentType", namespaces=NS)
    if len(main) != 1 or main[0] not in (PRESENTATION_TYPE, TEMPLATE_TYPE):
        raise ExtractionError("仅支持不含宏的 PPTX / POTX；请先在 PowerPoint 中另存为 .pptx。")


def _open(path: Path):
    if path.suffix.lower() not in (".pptx", ".potx"):
        raise ExtractionError("请选择 .pptx 或 .potx 文件；旧版 .ppt 请先转换。")
    try:
        archive = zipfile.ZipFile(path)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ExtractionError("无法打开演示文稿。请检查文件是否存在、损坏或已加密。") from exc
    try:
        _validate(archive)
    except Exception:
        archive.close()
        raise
    return archive


def _ordered_slides(archive):
    """Use presentation relationships, never assume slide filenames imply order."""
    import posixpath
    presentation = _xml(archive.read("ppt/presentation.xml"))
    rels = _xml(archive.read("ppt/_rels/presentation.xml.rels"))
    mapping = {}
    for rel in rels:
        if rel.get("TargetMode") == "External":
            continue
        target = rel.get("Target", "")
        mapping[rel.get("Id")] = (
            posixpath.normpath(target.lstrip("/")) if target.startswith("/")
            else posixpath.normpath(posixpath.join("ppt", target))
        )
    names = []
    for slide_id in presentation.findall("p:sldIdLst/p:sldId", NS):
        target = mapping.get(slide_id.get(f"{{{NS['r']}}}id"))
        if not target or target not in archive.namelist():
            raise ExtractionError("幻灯片关系不完整，建议重新另存文件后导入。")
        names.append(target)
    return presentation, names


def _part_sort(name):
    match = re.search(r"(\d+)\.xml$", name)
    return int(match.group(1)) if match else 0


def _unit(part, paragraph, paragraph_index, scope, page):
    # Fields (slide numbers etc.) are deliberately not ordinary text runs.
    nodes = paragraph.findall("a:r/a:t", NS)
    original = "".join(node.text or "" for node in nodes)
    if not original.strip():
        return None
    shape_node = next((node for node in paragraph.iterancestors()
                       if etree.QName(node).localname in ("sp", "graphicFrame")), None)
    shape = "文本框"
    placeholder_type = ""
    if shape_node is not None:
        names = shape_node.xpath(".//p:cNvPr/@name", namespaces=NS)
        if names:
            shape = names[0]
        placeholders = shape_node.xpath(".//p:ph", namespaces=NS)
        if placeholders:
            placeholder_type = placeholders[0].get("type", "obj")
    if scope != "slide":
        role = "版式" if scope == "layout" else "母版"
        suggested = "示例文字"
    elif placeholder_type in ("title", "ctrTitle"):
        role, suggested = "标题", "在此填写标题"
    elif placeholder_type == "subTitle":
        role, suggested = "副标题", "在此填写副标题"
    elif placeholder_type in ("dt", "ftr", "hdr", "sldNum"):
        role, suggested = "页脚", "页脚文字"
    elif any(etree.QName(node).localname == "tc" for node in paragraph.iterancestors()):
        role, suggested = "表格", "示例"
    else:
        role, suggested = "正文", "在此填写内容"
        sizes = paragraph.xpath("./a:r/a:rPr/@sz | ./a:pPr/a:defRPr/@sz", namespaces=NS)
        if re.fullmatch(r"\d+\s*/\s*\d+", original.strip()):
            # Pagination remains useful in a reusable template and often has a tiny box.
            role, suggested = "页码", original
        elif re.fullmatch(r"[\d\s.,，。%％+\-/:：年月日]+", original.strip()):
            role, suggested = "数据", re.sub(r"\d", "0", original)
        elif sizes and max(int(size) for size in sizes) >= 2800 and len(original) < 80:
            role, suggested = "标题", "在此填写标题"
    # Use complete, compact words for tiny boxes; never cut a Chinese phrase in half.
    original_length = len(original.strip())
    if role == "正文":
        suggested = "内容" if original_length <= 3 else "填写内容" if original_length <= 6 else "在此填写内容"
    elif role == "标题" and original_length <= 3:
        suggested = "标题"
    elif role == "副标题" and original_length <= 4:
        suggested = "副题"
    elif role == "表格":
        suggested = "示例" if original_length <= 3 else "输入示例"
    elif role == "页脚" and original_length <= 3:
        suggested = "页脚"
    return TextUnit(f"{part}#{paragraph_index}", part, paragraph_index,
                    scope, page, shape, role, original, suggested)


def inspect_presentation(source) -> Inspection:
    path = Path(source)
    with _open(path) as archive:
        presentation, slides = _ordered_slides(archive)
        names = archive.namelist()
        parts = [(name, "slide", index + 1) for index, name in enumerate(slides)]
        for folder, scope in (("slideLayouts", "layout"), ("slideMasters", "master")):
            pattern = re.compile(rf"ppt/{folder}/[^/]+\.xml$")
            parts.extend((name, scope, index + 1) for index, name in enumerate(
                sorted((name for name in names if pattern.fullmatch(name)), key=_part_sort)))
        units = []
        for part, scope, page in parts:
            root = _xml(archive.read(part))
            for index, paragraph in enumerate(root.findall(".//a:p", NS)):
                unit = _unit(part, paragraph, index, scope, page)
                if unit:
                    units.append(unit)
        size = presentation.find("p:sldSz", NS)
        external = False
        for name in names:
            if name.endswith(".rels"):
                root = _xml(archive.read(name))
                external |= any(rel.get("TargetMode") == "External" for rel in root)
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return Inspection(
            len(slides), tuple(units), int(size.get("cx", 0)) if size is not None else 0,
            int(size.get("cy", 0)) if size is not None else 0,
            sum(name.startswith("ppt/media/") and not name.endswith("/") for name in names),
            sum(bool(re.fullmatch(r"ppt/charts/chart\d+\.xml", name)) for name in names),
            any(name.startswith("ppt/notesSlides/notesSlide") and name.endswith(".xml") for name in names),
            any("comment" in name.lower() for name in names), external, digest.hexdigest(),
        )


def read_thumbnail(source) -> bytes | None:
    try:
        with _open(Path(source)) as archive:
            for name in archive.namelist():
                if name.lower().startswith("docprops/thumbnail."):
                    data = archive.read(name)
                    return data if len(data) < 8 * 1024 ** 2 else None
    except (ExtractionError, OSError, zipfile.BadZipFile):
        return None
    return None


def _replace_paragraph(paragraph, text):
    """Distribute text over existing runs; keep run and paragraph properties."""
    nodes = paragraph.findall("a:r/a:t", NS)
    lengths = [len(node.text or "") for node in nodes]
    total = sum(lengths)
    consumed = 0
    cumulative = 0
    for index, node in enumerate(nodes):
        cumulative += lengths[index]
        end = len(text) if index == len(nodes) - 1 else round(len(text) * cumulative / max(total, 1))
        node.text = text[consumed:end]
        node.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        consumed = end
    # Original explicit line-breaks no longer describe the replacement text.
    for br in paragraph.findall("a:br", NS):
        paragraph.remove(br)


def export_template(source, destination, overrides=None, *, include_shared=False,
                    clear_notes=True, clear_properties=True) -> ExportResult:
    path, output = Path(source).resolve(), Path(destination).resolve()
    if path == output:
        raise ExtractionError("导出位置不能与原稿相同，请另选文件名。")
    if output.suffix.lower() not in (".pptx", ".potx"):
        raise ExtractionError("导出文件名必须以 .pptx 或 .potx 结尾。")
    overrides = overrides or {}
    inspection = inspect_presentation(path)
    selected = [unit for unit in inspection.units if unit.scope == "slide" or include_shared]
    changes = {}
    changed = 0
    for unit in selected:
        replacement = overrides.get(unit.key, unit.suggested)
        if replacement is None or replacement == unit.original:
            continue
        if not isinstance(replacement, str) or any(
            ord(ch) < 32 and ch not in "\t\n\r" for ch in replacement
        ):
            raise ExtractionError("替换文字含有不支持的控制字符。")
        if "\n" in replacement or "\r" in replacement or "\t" in replacement:
            raise ExtractionError("每条替换文字请使用单段文字，不要包含换行或制表符。")
        changes.setdefault(unit.part, []).append((unit.paragraph_index, replacement))
        changed += 1
    output.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".slide-mold-", suffix=output.suffix, dir=output.parent)
    os.close(descriptor)
    notes_cleared = 0
    try:
        with _open(path) as archive, zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as target:
            omitted = {name for name in archive.namelist() if name.lower().startswith("docprops/thumbnail.")}
            for info in archive.infolist():
                name = info.filename
                if name in omitted:
                    continue
                data = archive.read(name)
                if name in changes:
                    root = _xml(data)
                    paragraphs = root.findall(".//a:p", NS)
                    for index, replacement in changes[name]:
                        _replace_paragraph(paragraphs[index], replacement)
                    data = _serialize(root)
                elif clear_notes and re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", name):
                    root = _xml(data)
                    note_nodes = root.findall(".//a:r/a:t", NS)
                    if any(node.text for node in note_nodes):
                        notes_cleared += 1
                    for node in note_nodes:
                        node.text = ""
                    data = _serialize(root)
                elif clear_properties and name == "docProps/core.xml":
                    root = _xml(data)
                    for child in root:
                        if etree.QName(child).localname in {
                            "title", "subject", "creator", "description", "keywords", "lastModifiedBy", "category",
                        }:
                            child.text = ""
                    data = _serialize(root)
                if name == "[Content_Types].xml":
                    root = _xml(data)
                    for child in list(root):
                        if child.get("PartName", "").lstrip("/") in omitted:
                            root.remove(child)
                        elif child.get("PartName") == "/ppt/presentation.xml":
                            child.set("ContentType", TEMPLATE_TYPE if output.suffix.lower() == ".potx" else PRESENTATION_TYPE)
                    data = _serialize(root)
                elif name == "_rels/.rels" and omitted:
                    root = _xml(data)
                    for child in list(root):
                        if child.get("Target", "").lstrip("/") in omitted:
                            root.remove(child)
                    data = _serialize(root)
                target.writestr(info, data)
        with zipfile.ZipFile(temporary) as check:
            if check.testzip() is not None:
                raise ExtractionError("导出文件校验失败，请重试。")
            _validate(check)
        os.replace(temporary, output)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return ExportResult(str(output), changed, len(changes), notes_cleared, inspection.slide_count)
