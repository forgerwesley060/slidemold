# 幻灯模具 SlideMold

把喜欢的 PPT 设计保存为自己的可编辑模板。导入 PPTX / POTX，检查占位文字，保留配色与版式，一键提取并存入本地模板库。

![模板工作台](docs/screenshots/workspace.png)

## Windows 安装版

在仓库 **Releases** 中下载 `SlideMold-1.0.0-Setup-x64.exe`，按向导安装。支持 Windows 10 / 11 的 x64 环境，自带 Python 运行环境，无需安装 Python 或 Office。安装位置默认为当前用户的程序目录，不需要管理员权限。

也可下载 `SlideMold-1.0.0-Portable-x64.zip`，解压整个文件夹后运行 `SlideMold.exe`。便携版指程序免安装，模板库仍默认保存在当前用户的本地应用数据目录。下载文件可用同一发布中的 `SHA256SUMS.txt` 校验。

首次打开后，点击“载入示例”即可体验；也可以点击右上角“＋ 导入 PPT”选择自己的文件。

## 可以做什么

- 导入 PPTX / POTX，将原稿副本保存到本地库，重复文件自动识别。
- 编辑模板名称、分类、标签和备注，按名称、页面原文、替换内容、标签和文件名搜索。
- 逐段自定义占位内容、保留原文或恢复建议；切换项目、搜索和退出前自动保存当前编辑。
- 导出可编辑的 PPTX 或 POTX，并自动保留一份独立成品，方便以后打开或另存。
- 删除库内项目及其副本，保留外部原稿和外部导出文件。
- 缩小窗口时调整侧栏与表格，保留核心操作入口。

按 **Ctrl+O** 导入，**Ctrl+E** 提取，**F5** 刷新。标签页支持方向键和回车。

![自动保存的模板](docs/screenshots/saved-templates.png)

## 数据与隐私

模板库默认保存在 `%LOCALAPPDATA%\SlideMold`，含 SQLite 索引、原稿和导出副本。程序离线工作，不上传 PPT、收集账户信息或使用在线 AI 接口。卸载只移除应用，保留模板库；完整说明见 [PRIVACY.md](PRIVACY.md)。

本仓库仅包含通用示例和应用窗口截图。私人对话、运行数据库、真实用户文稿、凭据和本机绝对路径不属于发布内容。

## 支持范围

处理可编辑的普通文字段落，保留主题、版式、图形、图片和图表对象。可选择替换母版 / 版式文字、清空备注及常见作者属性。页码默认保留，数字标签使用等长占位。

图片内文字、SmartArt 内部文字、图表数据和 OLE 对象不会自动修改；批注与外部链接可能保留。复杂排版与较长自定义文字请在 PowerPoint 中复核。旧版 `.ppt`、加密文件和含宏文件需先转换为不含宏的 `.pptx`。清空备注及作者属性不等同于完整脱敏。

## 从源码运行

需要 Python 3.9+ 和 Tkinter。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

可指定独立模板库，或载入内置示例：

```powershell
python main.py --demo --data-dir .\demo_data
python -m unittest discover -s tests -v
```

## 目录

```text
main.py / app_info.py     入口、版本与资源定位
ui.py                    桌面交互与业务操作
ui_layout.py             工作台布局与样式
ui_components.py         图标和标签页
extractor.py              PPTX / POTX 检查与保格式导出
data_manager.py           SQLite 模板库与文件管理
sample_deck.py            通用示例的生成源码
assets/                   应用图标
examples/                 五页通用演示文稿
docs/screenshots/         实际应用截图
tests/                    工作流回归检查
packaging/                Windows 程序与安装包配置、依赖许可
scripts/                  构建、许可收集及发布内容检查
.github/workflows/        Windows 自动构建
```

## 构建安装包

Windows x64，使用 Python 3.14 和 Inno Setup 6.7.4：

```powershell
python -m pip install -r requirements-build.txt
python scripts/collect_licenses.py
powershell -ExecutionPolicy Bypass -File scripts/build_windows.ps1
```

编译器不在默认目录时，向构建脚本传入 `-InnoCompiler`。输出目录为 `release/`，包含安装版、免安装版和 SHA-256 校验值。也可以在仓库 Actions 手动运行构建；发布 `v1.0.0` 形式的标签时会把安装文件附加到对应 Release。

程序打包使用 PyInstaller，安装向导使用 Inno Setup。运行依赖及许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
