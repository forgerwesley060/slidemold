"""Check publishable files and an optional PyInstaller bundle for private data."""
from __future__ import annotations

import argparse
import marshal
from pathlib import Path
import re
import subprocess
import types
import zipfile

ROOT = Path(__file__).resolve().parents[1]
IGNORED = {".git", ".venv", "__pycache__", "build", "dist", "release", "tmp"}
RULES = {
    "personal-directory": re.compile(rb"(?i)[a-z]:[\\/]+Users[\\/]+[^\\/\s\"'<>\x00]+"),
    "mac-home-directory": re.compile(rb"/Users/[a-zA-Z0-9_.-]+/"),
    "github-token": re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})"),
    "cloud-key": re.compile(rb"(?<![A-Za-z0-9+/])AKIA[0-9A-Z]{16}(?![A-Za-z0-9+/])"),
    "private-key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
}
PRIVATE_NAMES = {"library.sqlite3", ".env", "conversation_history.md"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--tracked", action="store_true", help="Check staged/tracked repository files only")
    parser.add_argument("--bundle", type=Path, help="Also inspect an unpacked PyInstaller distribution")
    args = parser.parse_args()
    problems = set()
    count = 0

    def inspect(data, label):
        for rule, pattern in RULES.items():
            if pattern.search(data):
                problems.add((label, rule))
        # Native Windows resources can encode paths as UTF-16 rather than UTF-8.
        if b"\x00" in data:
            for offset in (0, 1):
                decoded = data[offset:].decode("utf-16-le", errors="ignore").encode("utf-8")
                for rule, pattern in RULES.items():
                    if pattern.search(decoded):
                        problems.add((label, rule + "-utf16"))

    def inspect_code(code, label):
        if not isinstance(code, types.CodeType):
            return
        inspect(code.co_filename.encode("utf-8"), label + ":filename")
        for value in code.co_consts:
            if isinstance(value, types.CodeType):
                inspect_code(value, label)
            elif isinstance(value, str):
                inspect(value.encode("utf-8"), label + ":constant")
            elif isinstance(value, bytes):
                inspect(value, label + ":constant")

    def inspect_file(path, label):
        nonlocal count
        count += 1
        lower = path.name.lower()
        if lower in PRIVATE_NAMES or lower.endswith((".sqlite3", ".db", ".pfx", ".pem")) or "对话" in path.name:
            problems.add((label, "private-file"))
        inspect(path.read_bytes(), label)
        if path.suffix.lower() in (".zip", ".pptx", ".potx"):
            with zipfile.ZipFile(path) as archive:
                for name in archive.namelist():
                    data = archive.read(name)
                    inspect(data, label + "!" + name)
                    if name.endswith(".pyc"):
                        inspect_code(marshal.loads(data[16:]), label + "!" + name)
        if path.suffix.lower() in (".png", ".jpg", ".jpeg"):
            from PIL import Image
            with Image.open(path) as image:
                if image.getexif():
                    problems.add((label, "image-exif-metadata"))
        if path.name == "SlideMold.exe":
            from PyInstaller.archive.readers import CArchiveReader
            archive = CArchiveReader(str(path))
            for name, entry in archive.toc.items():
                if entry[-1] == "s":
                    inspect_code(marshal.loads(archive.extract(name)), label + ":" + name)
                elif entry[-1] == "z":
                    embedded = archive.open_embedded_archive(name)
                    for module in embedded.toc:
                        code = embedded.extract(module)
                        if isinstance(code, types.CodeType):
                            inspect_code(code, label + ":" + module)

    if args.tracked:
        output = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        files = [ROOT / name.decode("utf-8") for name in output.split(b"\0") if name]
    else:
        files = [path for path in ROOT.rglob("*") if path.is_file()
                 and not any(part in IGNORED for part in path.relative_to(ROOT).parts)]
    for path in files:
        inspect_file(path, path.relative_to(ROOT).as_posix())
    if args.bundle:
        for path in args.bundle.rglob("*"):
            if path.is_file():
                inspect_file(path, "bundle/" + path.relative_to(args.bundle).as_posix())
    for label, rule in sorted(problems):
        # Only report file and rule; never print the matched private value.
        print(f"FAIL {label}: {rule}")
    print(f"Checked {count} files; privacy findings: {len(problems)}")
    return bool(problems)


if __name__ == "__main__":
    raise SystemExit(main())
