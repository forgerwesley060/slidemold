# Third-party components

SlideMold redistributes the following components with its Windows build. Their
licenses are retained under `packaging/licenses/` in the source repository and
under `_internal/licenses/` in the installed application.

| Component | Purpose | License |
|---|---|---|
| CPython | Python runtime and standard library | Python Software Foundation license |
| Tcl / Tk | Native desktop widgets | Tcl / Tk license |
| lxml | XML processing | BSD-3-Clause, with included libxml2 / libxslt notices |
| Pillow | Images and icons | MIT-CMU / HPND, with bundled dependency notices |
| python-pptx | Editable generic example generation | MIT |
| XlsxWriter | python-pptx dependency | BSD-2-Clause |
| typing-extensions | Compatibility typing helpers | PSF-2.0 |
| PyInstaller | Application bootloader and bundling | GPL-2.0-or-later with bootloader exception |

Inno Setup compiles the installer; its license is retained in the source license
folder. Individual license files take precedence over this summary. The build
script collects the actual notices from the environment used for the build.
