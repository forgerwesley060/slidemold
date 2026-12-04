"""Collect dependency notices without copying package caches or user metadata."""
from importlib import metadata
from pathlib import Path
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
DESTINATION = ROOT / "packaging" / "licenses"
PACKAGES = ("lxml", "Pillow", "python-pptx", "XlsxWriter", "typing-extensions", "pyinstaller")


def main():
    DESTINATION.mkdir(parents=True, exist_ok=True)
    count = 0
    for name in PACKAGES:
        distribution = metadata.distribution(name)
        for item in distribution.files or ():
            lower = str(item).lower()
            if "license" not in lower and "copying" not in lower and "notice" not in lower:
                continue
            source = Path(distribution.locate_file(item))
            if not source.is_file() or source.suffix in (".py", ".pyc", ".pyd"):
                continue
            relative = Path(str(item))
            if ".." in relative.parts:
                continue
            target = DESTINATION / name / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, target)
            count += 1
    base = Path(sys.base_prefix)
    for filename in ("LICENSE.txt", "LICENSE"):
        source = base / filename
        if source.is_file():
            shutil.copyfile(source, DESTINATION / "Python-LICENSE.txt")
            count += 1
            break
    for folder in ("tcl8.6", "tk8.6"):
        source = base / "tcl" / folder / "license.terms"
        if source.is_file():
            shutil.copyfile(source, DESTINATION / (folder + "-license.terms"))
            count += 1
    print(f"Collected {count} license and notice files.")


if __name__ == "__main__":
    main()
