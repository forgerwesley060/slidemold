"""Generate the included editable Chinese project deck used by the demo and screenshots."""
from __future__ import annotations

from pathlib import Path
import tempfile
import os
import zipfile

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

NAVY = "132543"
BLUE = "3768E8"
CYAN = "53C9D6"
INK = "203149"
MUTED = "6B7C91"
PALE = "F3F6FB"
LINE = "DFE6F0"
WHITE = "FFFFFF"
MINT = "CFF2E7"


def rgb(hex_value):
    return RGBColor.from_string(hex_value)


def fill(shape, color, transparency=0):
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.fill.transparency = transparency


def textbox(slide, x, y, w, h, text, *, size=16, color=INK, bold=False,
            font="Microsoft YaHei", valign=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.LEFT,
            margin=0.02, spacing=None):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    frame = box.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = frame.margin_right = Inches(margin)
    frame.margin_top = frame.margin_bottom = Inches(margin)
    frame.vertical_anchor = valign
    for index, line in enumerate(text.split("\n")):
        p = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        p.text = line
        p.alignment = align
        if spacing is not None:
            p.space_after = Pt(spacing)
        for run in p.runs:
            run.font.name = font
            run.font.size = Pt(size)
            run.font.bold = bold
            run.font.color.rgb = rgb(color)
    return box


def rounded(slide, x, y, w, h, color, radius_shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    shape = slide.shapes.add_shape(radius_shape, Inches(x), Inches(y), Inches(w), Inches(h))
    fill(shape, color)
    shape.line.fill.background()
    return shape


def circle(slide, x, y, diameter, color):
    shape = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(diameter), Inches(diameter))
    fill(shape, color)
    shape.line.fill.background()
    return shape


def set_background(slide, color):
    slide.background.fill.solid()
    slide.background.fill.fore_color.rgb = rgb(color)


def footer(slide, page, dark=False):
    text_color = "AAB9CD" if dark else MUTED
    textbox(slide, 0.58, 7.14, 6.0, 0.22, "校园创新项目  /  项目方案与阶段汇报", size=8, color=text_color)
    textbox(slide, 12.15, 7.11, 0.55, 0.26, f"{page:02d}  /  05", size=8, color=text_color, align=PP_ALIGN.RIGHT)


def heading(slide, kicker, title, subtitle=None):
    textbox(slide, 0.72, 0.47, 7.5, 0.27, kicker.upper(), size=9, color=BLUE, bold=True)
    textbox(slide, 0.68, 0.88, 11.4, 0.64, title, size=28, color=NAVY, bold=True)
    if subtitle:
        textbox(slide, 0.72, 1.63, 10.8, 0.38, subtitle, size=11, color=MUTED)


def connector(slide, x1, y1, x2, y2, color=LINE, width=1.4):
    shape = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    shape.line.color.rgb = rgb(color)
    shape.line.width = Pt(width)
    return shape


def create_demo(path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333333), Inches(7.5)
    blank = prs.slide_layouts[6]

    # 1: Cover: dark stage, editable type and geometric elements.
    slide = prs.slides.add_slide(blank)
    set_background(slide, NAVY)
    rounded(slide, 8.55, 0.0, 4.78, 7.5, "192F56")
    circle(slide, 10.0, 1.23, 2.0, BLUE)
    circle(slide, 10.98, 2.10, 1.22, CYAN)
    circle(slide, 8.93, 3.19, 0.78, MINT)
    connector(slide, 9.35, 3.55, 10.94, 2.72, "90ADDA", 1.6)
    connector(slide, 9.60, 2.52, 10.66, 2.17, "90ADDA", 1.6)
    connector(slide, 10.84, 2.32, 11.37, 2.66, "90ADDA", 1.6)
    textbox(slide, 0.82, 0.84, 4.7, 0.35, "PROJECT  /  2026", size=10, color=CYAN, bold=True)
    textbox(slide, 0.78, 2.02, 7.5, 1.45, "校园低碳\n出行计划", size=32, color=WHITE, bold=True, spacing=4)
    textbox(slide, 0.84, 3.85, 6.5, 0.65, "用小小的行动，设计一座更宜居的校园", size=16, color="C7D6EA")
    rounded(slide, 0.84, 5.26, 2.18, 0.48, BLUE)
    textbox(slide, 0.96, 5.31, 1.93, 0.34, "项目阶段汇报", size=11, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    textbox(slide, 0.85, 6.22, 5.5, 0.29, "环境与城市创新小组    ·    校园项目实践", size=9, color="9FAFC7")
    footer(slide, 1, dark=True)

    # 2: Problem overview.
    slide = prs.slides.add_slide(blank)
    set_background(slide, PALE)
    heading(slide, "01  /  WHY IT MATTERS", "一次短途出行，也能成为改变的起点", "从校园日常出发，把真实的问题拆解成可以行动的方案。")
    cards = [
        (0.75, "01", "距离短", "校园内的教学楼与\n生活区相距不远", BLUE, "距离"),
        (4.57, "02", "方式多", "步行、骑行与短途\n接驳各有适用场景", "149C9B", "方式"),
        (8.39, "03", "体验待提升", "高峰期路线拥挤、\n导视信息还不够清楚", "DE8B39", "体验"),
    ]
    for x, number, title, desc, accent, small in cards:
        rounded(slide, x, 2.57, 3.53, 2.92, WHITE)
        rounded(slide, x + 0.26, 2.86, 0.60, 0.12, accent, MSO_SHAPE.RECTANGLE)
        textbox(slide, x + 0.30, 3.25, 0.7, 0.32, number, size=10, color=accent, bold=True)
        textbox(slide, x + 0.30, 3.77, 2.9, 0.52, title, size=22, color=NAVY, bold=True)
        textbox(slide, x + 0.30, 4.42, 2.95, 0.75, desc, size=12, color=MUTED)
        circle(slide, x + 2.81, 2.89, 0.34, accent)
    rounded(slide, 0.75, 5.91, 11.17, 0.70, NAVY)
    textbox(slide, 1.06, 6.04, 10.55, 0.40, "核心判断   好方案要同时照顾环境影响、出行效率与使用体验。", size=12, color=WHITE)
    footer(slide, 2)

    # 3: Three-step implementation timeline.
    slide = prs.slides.add_slide(blank)
    set_background(slide, WHITE)
    heading(slide, "02  /  OUR APPROACH", "先理解需求，再设计可验证的行动", "以小范围试点逐步推进，优先解决同学每天都遇到的问题。")
    connector(slide, 1.63, 3.18, 10.96, 3.18, "D6E1F0", 2.1)
    steps = [
        (1.58, "01", "看见问题", "校园走访\n师生访谈"),
        (5.48, "02", "共创方案", "路线梳理\n信息设计"),
        (9.38, "03", "试点评估", "阶段实践\n收集反馈"),
    ]
    for x, number, title, desc in steps:
        circle(slide, x, 2.68, 0.98, BLUE if number == "01" else NAVY)
        textbox(slide, x, 2.94, 0.98, 0.32, number, size=14, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
        textbox(slide, x - 0.59, 3.93, 2.2, 0.47, title, size=18, color=NAVY, bold=True, align=PP_ALIGN.CENTER)
        textbox(slide, x - 0.62, 4.55, 2.25, 0.71, desc, size=12, color=MUTED, align=PP_ALIGN.CENTER)
    rounded(slide, 0.84, 5.91, 11.70, 0.70, "EEF4FF")
    textbox(slide, 1.12, 6.03, 10.9, 0.40, "从微小、具体、可复盘的实践开始，让改进真正发生。", size=13, color=BLUE, bold=True)
    footer(slide, 3)

    # 4: Editable native bar chart and milestones.
    slide = prs.slides.add_slide(blank)
    set_background(slide, PALE)
    heading(slide, "03  /  PILOT PLAN", "八周试点，以清晰的阶段指标复盘", "具体进度请替换为小组实际计划和调查数据。")
    rounded(slide, 0.78, 2.32, 7.04, 3.82, WHITE)
    textbox(slide, 1.08, 2.61, 5.7, 0.42, "试点阶段计划（示例）", size=16, color=NAVY, bold=True)
    items = [("校园调研", 76, BLUE), ("方案设计", 56, CYAN), ("小范围试点", 68, "4979DE"), ("结果复盘", 38, "92B7C6")]
    for index, (label, width, color) in enumerate(items):
        y = 3.28 + 0.57 * index
        textbox(slide, 1.12, y, 1.36, 0.29, label, size=10, color=INK)
        rounded(slide, 2.72, y + 0.04, 4.35, 0.18, "EEF2F7", MSO_SHAPE.RECTANGLE)
        rounded(slide, 2.72, y + 0.04, 4.35 * width / 100, 0.18, color, MSO_SHAPE.RECTANGLE)
        textbox(slide, 7.17, y - 0.02, 0.42, 0.3, f"{width}%", size=9, color=MUTED)
    textbox(slide, 1.12, 5.69, 6.22, 0.25, "示意数据 · 请更新为课程项目的实际进展", size=8, color=MUTED)
    rounded(slide, 8.17, 2.32, 4.00, 3.82, NAVY)
    textbox(slide, 8.54, 2.70, 3.22, 0.42, "交付里程碑", size=15, color=WHITE, bold=True)
    for index, (week, title, detail) in enumerate([
        ("第 2 周", "完成问题调研", "访谈与路线观察"),
        ("第 4 周", "确定试点方案", "明确场景与指标"),
        ("第 8 周", "完成阶段复盘", "汇总数据与建议"),
    ]):
        y = 3.39 + index * 0.77
        circle(slide, 8.56, y + 0.05, 0.16, CYAN)
        textbox(slide, 8.90, y, 0.88, 0.27, week, size=9, color=CYAN, bold=True)
        textbox(slide, 9.73, y - 0.02, 1.9, 0.29, title, size=10, color=WHITE, bold=True)
        textbox(slide, 9.73, y + 0.30, 2.1, 0.24, detail, size=8, color="BAC8DA")
    footer(slide, 4)

    # 5: Contact/ending page with simple prompt boxes.
    slide = prs.slides.add_slide(blank)
    set_background(slide, NAVY)
    rounded(slide, 8.78, 0, 4.55, 7.5, "1C3359")
    circle(slide, 9.80, 1.22, 1.68, BLUE)
    circle(slide, 10.88, 2.53, 0.86, CYAN)
    circle(slide, 9.30, 3.21, 0.53, MINT)
    textbox(slide, 0.86, 0.95, 4.5, 0.32, "NEXT  /  LET'S BEGIN", size=10, color=CYAN, bold=True)
    textbox(slide, 0.82, 1.86, 7.5, 1.05, "让校园出行，\n多一份从容。", size=31, color=WHITE, bold=True, spacing=2)
    textbox(slide, 0.87, 3.47, 6.8, 0.46, "从今天开始，邀请更多同学一起参与。", size=14, color="CEDAEC")
    rounded(slide, 0.86, 4.60, 5.20, 1.10, "21395F")
    textbox(slide, 1.08, 4.81, 4.7, 0.28, "项目联系人  /  项目邮箱", size=10, color="AEC2DF")
    textbox(slide, 1.08, 5.14, 4.7, 0.33, "姓名    ·    邮箱或联系方式", size=12, color=WHITE, bold=True)
    textbox(slide, 0.87, 6.50, 5.9, 0.28, "感谢聆听    ·    欢迎交流与合作", size=10, color="AEC2DF")
    footer(slide, 5, dark=True)

    # Editable core metadata makes the source deck generic and reusable too.
    prs.core_properties.title = "校园创新项目汇报模板（示例）"
    prs.core_properties.subject = "用于展示幻灯模具 PPT 模板提取器的示例项目"
    prs.core_properties.author = "幻灯模具示例项目"
    prs.save(path)
    preview = path.with_name("封面预览.jpg")
    if preview.is_file():
        _install_preview(path, preview)
    return path


def _install_preview(deck_path, preview_path):
    """Replace python-pptx's blank default thumbnail with a real cover render."""
    descriptor, temporary = tempfile.mkstemp(prefix=".cover-preview-", suffix=".pptx", dir=deck_path.parent)
    os.close(descriptor)
    try:
        with zipfile.ZipFile(deck_path) as source, zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as target:
            for info in source.infolist():
                data = preview_path.read_bytes() if info.filename == "docProps/thumbnail.jpeg" else source.read(info.filename)
                target.writestr(info, data)
        os.replace(temporary, deck_path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


if __name__ == "__main__":
    output = Path(__file__).parent / "examples" / "校园创新项目汇报.pptx"
    create_demo(output)
    print(output)
