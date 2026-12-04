"""Launch: python main.py [--data-dir PATH] [--demo]."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import tempfile

from app_info import VERSION, resource_path


def self_check(report_path):
    """Exercise the installed runtime without opening or modifying a user's library."""
    from data_manager import TemplateLibrary
    from extractor import export_template, inspect_presentation
    from ui import TemplateApp
    with tempfile.TemporaryDirectory(prefix="slidemold-check-") as temporary:
        directory = Path(temporary)
        library = TemplateLibrary(directory / "library")
        record, _ = library.import_file(resource_path("examples", "校园创新项目汇报.pptx"))
        app = TemplateApp(library)
        try:
            app.withdraw()
            app._load_record(record["id"])
            app.update()
            result = export_template(library.source_path(record), directory / "check.pptx")
            library.record_export(record["id"], result)
            if inspect_presentation(directory / "check.pptx").slide_count != 5:
                raise RuntimeError("示例文件校验失败")
        finally:
            app._close()
    Path(report_path).write_text(json.dumps({"version": VERSION, "passed": True,
        "checks": ["bundled-example", "sqlite", "tkinter", "pptx-export", "saved-template"]},
        ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    if sys.version_info < (3, 9):
        raise SystemExit("请使用 Python 3.9 或更新版本运行。")
    parser = argparse.ArgumentParser(description="幻灯模具 · PPT 模板提取与管理")
    parser.add_argument("--version", action="version", version=f"SlideMold {VERSION}")
    parser.add_argument("--data-dir", type=Path, help="指定模板库目录（默认使用系统用户数据目录）")
    parser.add_argument("--demo", action="store_true", help="导入项目附带示例，已有时不会重复添加")
    parser.add_argument("--self-check", type=Path, help=argparse.SUPPRESS)
    options = parser.parse_args()
    try:
        if options.self_check:
            self_check(options.self_check)
            return
        from data_manager import TemplateLibrary
        from ui import TemplateApp
        library = TemplateLibrary(options.data_dir)
        if options.demo:
            source = resource_path("examples", "校园创新项目汇报.pptx")
            if not source.exists():
                from sample_deck import create_demo
                create_demo(source)
            library.import_file(source)
        app = TemplateApp(library)
        app.mainloop()
    except ImportError as exc:
        raise SystemExit(f"缺少依赖：{exc}\n请先运行：python -m pip install -r requirements.txt") from exc


if __name__ == "__main__":
    main()
