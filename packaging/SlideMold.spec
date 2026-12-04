# Build from the repository root: python -m PyInstaller packaging/SlideMold.spec --noconfirm --clean
from pathlib import Path

root = Path(SPECPATH).parent
a = Analysis(
    [str(root / "main.py")],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / "examples" / "校园创新项目汇报.pptx"), "examples"),
        (str(root / "assets" / "slidemold.ico"), "assets"),
        (str(root / "THIRD_PARTY_NOTICES.md"), "."),
        (str(root / "packaging" / "licenses"), "licenses"),
    ],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["unittest", "pytest", "pip", "setuptools", "pydoc", "pydoc_data"],
    noarchive=False,
    optimize=1,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [], exclude_binaries=True, name="SlideMold",
    debug=False, bootloader_ignore_signals=False, strip=False, upx=False,
    console=False, disable_windowed_traceback=False,
    icon=str(root / "assets" / "slidemold.ico"),
    version=str(root / "packaging" / "version_info.txt"),
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="SlideMold")
