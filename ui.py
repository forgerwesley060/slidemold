"""Chinese Tkinter desktop UI. All Tk calls run on the UI thread."""
from __future__ import annotations

from datetime import datetime
from io import BytesIO
from pathlib import Path
import ctypes
import json
import os
import queue
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from PIL import Image, ImageTk

from extractor import ExtractionError, export_template, inspect_presentation, read_thumbnail

from ui_components import BG, INK, MUTED, BLUE, LINE, WHITE
from ui_layout import build_workspace, style_workspace
from app_info import resource_path


def open_file(path):
    path = Path(path)
    if not path.exists():
        raise ExtractionError("文件不存在。若移动了外部导出文件，请从模板库重新另存。")
    if sys.platform == "win32":
        os.startfile(str(path))
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path)])
    else:
        subprocess.Popen(["xdg-open", str(path)])


class TemplateApp(tk.Tk):
    def __init__(self, library):
        if sys.platform == "win32":
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except (AttributeError, OSError):
                pass
        super().__init__()
        self.library = library
        self.record = None
        self.inspection = None
        self.overrides = {}
        self.units = {}
        self.visible_units = []
        self.busy = False
        self.closed = False
        self.events = queue.Queue()
        self.thumbnail = None
        self.history_rows = {}
        self.editor_key = None
        self.editor_initial = ""
        self.editor_kept = False
        self.search_var = tk.StringVar()
        self.shared_var = tk.BooleanVar(value=False)
        self.notes_var = tk.BooleanVar(value=True)
        self.properties_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar(value="就绪。导入一份 PPTX，开始制作可编辑模板。")
        self.title("幻灯模具 · PPT 模板提取与管理")
        app_icon = resource_path("assets", "slidemold.ico")
        if sys.platform == "win32" and app_icon.is_file():
            self.iconbitmap(default=str(app_icon))
        self.configure(bg=BG)
        width = min(1450, self.winfo_screenwidth() - 80)
        height = min(930, self.winfo_screenheight() - 100)
        self.geometry(f"{width}x{height}+60+45")
        self.minsize(min(1040, width), min(660, height))
        self.protocol("WM_DELETE_WINDOW", self._close)
        self._style()
        self._build()
        self.search_var.trace_add("write", lambda *_: self.refresh_library())
        self.bind("<Control-o>", lambda _: self.import_dialog())
        self.bind("<Control-e>", lambda _: self.export_dialog())
        self.bind("<F5>", lambda _: self.refresh_library())
        self._poll_timer = self.after(80, self._poll)
        self.refresh_library()

    def _style(self):
        style_workspace(self)

    def _build(self):
        extract_tab, saved_tab = build_workspace(self)
        self._build_content(extract_tab, saved_tab)

    def _build_content(self, extract_tab, saved_tab):
        extract_tab.grid_columnconfigure(0, weight=1)
        extract_tab.grid_rowconfigure(1, weight=1)
        tools = ttk.Frame(extract_tab, style="Card.TFrame")
        tools.grid(row=0, column=0, sticky="ew", pady=(0, 7))
        ttk.Checkbutton(tools, text="同时替换版式 / 母版文字", variable=self.shared_var,
                        command=self._shared_changed).pack(side="left")
        self.unit_count = ttk.Label(tools, text="尚未载入", style="Muted.TLabel")
        self.unit_count.pack(side="right")
        box = ttk.Frame(extract_tab, style="Card.TFrame")
        box.grid(row=1, column=0, sticky="nsew")
        columns = ("location", "role", "original", "replacement", "state")
        self.text_tree = ttk.Treeview(box, columns=columns, show="headings", selectmode="extended", height=7)
        for name, label, width, stretch in [
            ("location", "位置", 85, False), ("role", "类型", 62, False),
            ("original", "原始文字", 235, True), ("replacement", "替换为", 210, True), ("state", "处理", 70, False),
        ]:
            self.text_tree.heading(name, text=label)
            self.text_tree.column(name, width=width, minwidth=width if not stretch else 95, stretch=stretch)
        scroll = ttk.Scrollbar(box, orient="vertical", command=self.text_tree.yview)
        self.text_tree.configure(yscrollcommand=scroll.set)
        self.text_tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.text_tree.bind("<Configure>", lambda event: self._fit_table(event.widget, ("original", "replacement")))
        self.text_tree.bind("<<TreeviewSelect>>", self._select_unit)
        self.text_tree.bind("<Double-1>", lambda _: self.replacement_entry.focus_set())
        self.text_tree.tag_configure("kept", foreground="#8A96A8")
        self.text_tree.tag_configure("stripe", background="#FAFBFD")
        self.text_empty = ttk.Frame(self.text_tree, style="Card.TFrame", padding=16)
        ttk.Label(self.text_empty, text="让好设计再次使用", style="Section.TLabel").pack(pady=(0, 8))
        ttk.Label(self.text_empty, text="导入一份 PPT，保留版式，替换内容。", style="Muted.TLabel").pack(pady=(0, 16))
        ttk.Button(self.text_empty, text="导入第一份 PPT", style="Primary.TButton", command=self.import_dialog).pack()
        editor = ttk.Frame(extract_tab, style="Card.TFrame", padding=(0, 11, 0, 0))
        editor.grid(row=2, column=0, sticky="ew")
        self.original_label = ttk.Label(editor, text="选择一段文字，可以自定义占位内容或保留原文。", style="Muted.TLabel",
                                        wraplength=720)
        self.original_label.pack(anchor="w", pady=(0, 6))
        editrow = ttk.Frame(editor, style="Card.TFrame")
        editrow.pack(fill="x")
        self.replacement_var = tk.StringVar()
        self.replacement_entry = ttk.Entry(editrow, textvariable=self.replacement_var)
        self.replacement_entry.pack(side="left", fill="x", expand=True, padx=(0, 7))
        self.replacement_entry.bind("<Return>", lambda _: self.apply_replacement())
        ttk.Button(editrow, text="保存修改", command=self.apply_replacement).pack(side="left", padx=(0, 5))
        ttk.Button(editrow, text="保留原文", command=self.keep_selected).pack(side="left", padx=(0, 5))
        ttk.Button(editrow, text="恢复建议", command=self.reset_selected).pack(side="left")
        options = ttk.Frame(extract_tab, style="Card.TFrame")
        options.grid(row=3, column=0, sticky="ew", pady=(10, 5))
        ttk.Checkbutton(options, text="清空演讲者备注文字", variable=self.notes_var).pack(side="left", padx=(0, 20))
        ttk.Checkbutton(options, text="清空作者等核心属性", variable=self.properties_var).pack(side="left")
        footer = ttk.Frame(extract_tab, style="Card.TFrame")
        footer.grid(row=4, column=0, sticky="ew", pady=(6, 0))
        ttk.Label(footer, text="保留图片、图形与图表；图片内文字不自动替换。", style="Muted.TLabel").pack(side="left")
        self.export_button = ttk.Button(footer, text="提取并保存模板", style="Primary.TButton", command=self.export_dialog)
        self.export_button.pack(side="right")
        ttk.Label(saved_tab, text="每次提取都会自动保存独立副本。这里显示当前搜索条件下的全部提取结果。",
                  style="Muted.TLabel", wraplength=750).pack(anchor="w", pady=(0, 10))
        history_box = ttk.Frame(saved_tab, style="Card.TFrame")
        history_box.pack(fill="both", expand=True)
        self.history_tree = ttk.Treeview(history_box, columns=("file", "name", "date", "count"), show="headings", height=9)
        for name, label, width in [("file", "模板文件", 235), ("name", "所属项目", 190), ("date", "保存时间", 160), ("count", "替换段数", 80)]:
            self.history_tree.heading(name, text=label)
            self.history_tree.column(name, width=width, minwidth=70, stretch=name in ("file", "name"))
        history_scroll = ttk.Scrollbar(history_box, orient="vertical", command=self.history_tree.yview)
        self.history_tree.configure(yscrollcommand=history_scroll.set)
        self.history_tree.tag_configure("stripe", background="#FAFBFD")
        self.history_tree.pack(side="left", fill="both", expand=True)
        history_scroll.pack(side="right", fill="y")
        self.history_tree.bind("<Configure>", lambda event: self._fit_table(event.widget, ("file", "name")))
        self.history_empty = ttk.Label(self.history_tree, text="暂无已保存的模板\n\n提取成功后，模板会自动保存在这里。",
                                       style="Muted.TLabel", justify="center")
        self.history_tree.bind("<Double-1>", lambda _: self.open_saved())
        history_actions = ttk.Frame(saved_tab, style="Card.TFrame")
        history_actions.pack(fill="x", pady=(12, 0))
        ttk.Button(history_actions, text="打开已保存模板", style="Primary.TButton", command=self.open_saved).pack(side="left", padx=(0, 8))
        ttk.Button(history_actions, text="另存一份", command=self.save_copy).pack(side="left", padx=(0, 8))
        ttk.Button(history_actions, text="查看存储目录", command=lambda: self._guard(lambda: open_file(self.library.directory))).pack(side="left")

    def _guard(self, function):
        try:
            return function()
        except Exception as exc:
            self.status_var.set(f"操作未完成：{exc}")
            messagebox.showerror("操作未完成", str(exc), parent=self)
            return None

    def _run(self, label, function, callback):
        if self.busy:
            return
        self.busy = True
        self.status_var.set(label)
        self.export_button.state(["disabled"])
        self.progress.pack(side="right", padx=(12, 0))
        self.progress.start(12)
        def worker():
            try:
                self.events.put((True, function(), callback))
            except Exception as exc:
                self.events.put((False, exc, callback))
        threading.Thread(target=worker, daemon=True).start()

    def _poll(self):
        try:
            while True:
                ok, result, callback = self.events.get_nowait()
                self.busy = False
                self.progress.stop()
                self.progress.pack_forget()
                self.export_button.state(["!disabled"])
                if ok:
                    self._guard(lambda: callback(result))
                else:
                    self._guard(lambda: self._raise(result))
        except queue.Empty:
            pass
        if not self.closed:
            self._poll_timer = self.after(80, self._poll)

    @staticmethod
    def _raise(error):
        raise error

    @staticmethod
    def _fit_table(tree, flexible):
        fixed = sum(tree.column(column, "width") for column in tree["columns"] if column not in flexible)
        available = max(190, tree.winfo_width() - fixed - 3)
        first = round(available * 0.56)
        tree.column(flexible[0], width=first)
        tree.column(flexible[1], width=available - first)

    def refresh_library(self, select_id=None):
        if self.busy:
            return
        try:
            self._commit_editor()
        except Exception as exc:
            self._guard(lambda: self._raise(exc))
            return
        query = self.search_var.get()
        records = self.library.list_templates(query)
        current_id = select_id or (self.record["id"] if self.record else None)
        self.library_tree.delete(*self.library_tree.get_children())
        for index, record in enumerate(records):
            status = f"{record['export_count']} 份" if record["export_count"] else "待提取"
            self.library_tree.insert("", "end", iid=record["id"], values=(record["name"], status),
                                     tags=("stripe",) if index % 2 else ())
        self.library_count_label.configure(text=f"{len(records)} 项")
        numbers = self.library.stats()
        for label, number in zip(self.stat_labels, numbers):
            label.configure(text=str(number))
        self._refresh_history({record["id"] for record in records})
        if records:
            target = current_id if any(record["id"] == current_id for record in records) else records[0]["id"]
            self.library_tree.selection_set(target)
            self.library_tree.see(target)
        else:
            self._clear_detail()
            self.status_var.set("没有符合条件的模板，请调整搜索条件。" if query else "模板库为空。点击“导入 PPTX”或“载入示例”。")

    def _refresh_history(self, allowed_ids):
        self.history_tree.delete(*self.history_tree.get_children())
        self.history_rows = {}
        for row_index, row in enumerate(self.library.history()):
            if row["template_id"] not in allowed_ids:
                continue
            key = str(row["id"])
            self.history_rows[key] = row
            date = datetime.fromisoformat(row["exported_at"]).strftime("%Y-%m-%d %H:%M")
            self.history_tree.insert("", "end", iid=key,
                                     values=(Path(row["destination"]).name, row["name"], date, row["changed_count"]),
                                     tags=("stripe",) if row_index % 2 else ())
        if self.history_rows:
            self.history_empty.place_forget()
        else:
            self.history_empty.place(relx=0.5, rely=0.5, anchor="center")

    def _clear_detail(self):
        self.record = self.inspection = None
        self.overrides = {}
        self.units = {}
        self.thumbnail = None
        self.text_tree.delete(*self.text_tree.get_children())
        self.text_empty.place(relx=0.5, rely=0.5, anchor="center")
        self.detail_title.configure(text="从一份好看的 PPT 开始")
        self.detail_info.configure(text="导入 → 检查替换文字 → 提取并保存 → 在模板库中查找")
        self.meta_label.configure(text="支持 PPTX / POTX；原稿会复制到本地库。")
        self.original_label.configure(text="选择一段文字，可以自定义占位内容或保留原文。")
        self.replacement_var.set("")
        self.editor_key = None
        self.unit_count.configure(text="尚未载入")
        self._draw_preview()

    def _select_record(self, _=None):
        if self.busy:
            return
        selection = self.library_tree.selection()
        if not selection:
            return
        identifier = selection[0]
        if self.record and identifier == self.record["id"]:
            self.record = self.library.get(identifier)
            self._update_details()
            return
        self._commit_editor()
        self._guard(lambda: self._load_record(identifier))

    def _load_record(self, identifier):
        record = self.library.get(identifier)
        inspection = inspect_presentation(self.library.source_path(record))
        self.record = record
        self.inspection = inspection
        self.overrides = json.loads(record["replacements"])
        self.units = {unit.key: unit for unit in inspection.units}
        self.editor_key = None
        self._update_details()
        self._fill_units()
        self._draw_preview()
        suffix = " · 注意：含批注或外部链接，导出后请人工检查。" if inspection.has_comments or inspection.has_external_links else ""
        self.status_var.set(f"已载入“{record['name']}”；修改会自动保存到本地。" + suffix)

    def _update_details(self):
        if not self.record or not self.inspection:
            return
        record, inspection = self.record, self.inspection
        title = record["name"]
        self.detail_title.configure(text=title[:27] + ("…" if len(title) > 27 else ""))
        self.detail_info.configure(text=f"{inspection.slide_count} 页  ·  {inspection.slide_text_count} 段文字  ·  {inspection.image_count} 个媒体文件  ·  {record['category']}")
        self.meta_label.configure(text=f"分类：{record['category']}\n标签：{record['tags'] or '未设置'}\n原文件：{record['original_name']}")

    def _draw_preview(self):
        canvas = self.preview_canvas
        canvas.delete("all")
        width = max(canvas.winfo_width(), 260)
        height = canvas.winfo_height() if canvas.winfo_height() > 1 else 125
        data = read_thumbnail(self.library.source_path(self.record)) if self.record else None
        self.thumbnail = None
        if data:
            try:
                with Image.open(BytesIO(data)) as image:
                    image = image.convert("RGB")
                    image.thumbnail((width - 12, height - 8))
                    self.thumbnail = ImageTk.PhotoImage(image)
                canvas.create_image(width // 2, height // 2, image=self.thumbnail)
                return
            except (OSError, ValueError):
                pass
        canvas.create_rectangle(0, 0, width, height, fill="#152C50", outline="")
        canvas.create_rectangle(width - 70, 0, width, height, fill="#2563EB", outline="")
        canvas.create_text(18, 24, text="EDITABLE  /  TEMPLATE", anchor="w", fill="#AFC8EE", font=("Segoe UI", 8))
        label = self.record["name"][:13] if self.record else "你的下一份好模板"
        canvas.create_text(18, 64, text=label, anchor="w", fill=WHITE, font=("Microsoft YaHei UI", 15, "bold"))
        count = self.inspection.slide_count if self.inspection else 0
        canvas.create_text(18, 102, text=f"{count:02d}  SLIDES  ·  ORIGINAL DESIGN", anchor="w", fill="#AFC8EE", font=("Segoe UI", 8))

    def _fill_units(self):
        previous = set(self.text_tree.selection())
        self.text_tree.delete(*self.text_tree.get_children())
        self.visible_units = [unit for unit in self.units.values() if unit.scope == "slide" or self.shared_var.get()]
        if self.visible_units:
            self.text_empty.place_forget()
        else:
            self.text_empty.place(relx=0.5, rely=0.5, anchor="center")
        for index, unit in enumerate(self.visible_units):
            text = self.overrides.get(unit.key, unit.suggested)
            kept = text is None or text == unit.original
            self.text_tree.insert("", "end", iid=unit.key,
                                  values=(unit.location, unit.role, unit.original,
                                          "（保留原文）" if kept else text, "保留原文" if kept else "使用提示"),
                                  tags=tuple(tag for tag, active in (("kept", kept), ("stripe", index % 2 == 1)) if active))
        self.unit_count.configure(text=f"{len(self.visible_units)} 段可编辑文字")
        valid = [unit.key for unit in self.visible_units if unit.key in previous]
        if valid:
            self.text_tree.selection_set(valid)
        elif self.visible_units:
            self.text_tree.selection_set(self.visible_units[0].key)
        self.editor_key = None
        self._select_unit()

    def _shared_changed(self):
        if self.busy:
            return
        self._commit_editor()
        self._fill_units()

    def _select_unit(self, _=None):
        if self.busy:
            return
        selected = self.text_tree.selection()
        target = selected[0] if selected else None
        if self.editor_key == target:
            return
        self._commit_editor()
        self.editor_key = target
        if not target or target not in self.units:
            return
        unit = self.units[target]
        value = self.overrides.get(target, unit.suggested)
        self.editor_kept = value is None
        self.editor_initial = unit.original if value is None else value
        self.replacement_var.set(self.editor_initial)
        self.original_label.configure(text=f"{unit.location} · {unit.shape}  |  原文：{unit.original[:140]}")

    def _commit_editor(self):
        if not self.editor_key or not self.record or self.editor_key not in self.units:
            return
        text = self.replacement_var.get()
        if text != self.editor_initial:
            self.overrides[self.editor_key] = text
            self.library.save_replacements(self.record["id"], self.overrides)
            self.editor_initial = text
            self.editor_kept = False
            unit = self.units[self.editor_key]
            if self.text_tree.exists(self.editor_key):
                row_index = next(index for index, item in enumerate(self.visible_units) if item.key == self.editor_key)
                self.text_tree.item(self.editor_key,
                                    values=(unit.location, unit.role, unit.original, text, "使用提示"),
                                    tags=("stripe",) if row_index % 2 else ())

    def apply_replacement(self):
        if self.busy:
            return
        def save():
            self._commit_editor()
            self.status_var.set("替换文字已保存。切换记录或关闭程序时，也会自动保存当前编辑。")
        self._guard(save)

    def keep_selected(self):
        if self.busy or not self.record:
            return
        self._commit_editor()
        for key in self.text_tree.selection():
            self.overrides[key] = None
        self.library.save_replacements(self.record["id"], self.overrides)
        self._fill_units()
        self.status_var.set("所选段落将保留原文；设置已保存。")

    def reset_selected(self):
        if self.busy or not self.record:
            return
        self._commit_editor()
        for key in self.text_tree.selection():
            self.overrides.pop(key, None)
        self.library.save_replacements(self.record["id"], self.overrides)
        self._fill_units()
        self.status_var.set("所选段落已恢复自动建议；设置已保存。")

    def import_dialog(self):
        if self.busy:
            return
        path = filedialog.askopenfilename(parent=self, title="导入演示文稿", filetypes=[("PowerPoint 演示文稿", "*.pptx *.potx")])
        if path:
            self.import_path(path)

    def import_path(self, path):
        self._commit_editor()
        def imported(result):
            record, created = result
            self.search_var.set("")
            self.refresh_library(record["id"])
            self._load_record(record["id"])
            self.tabs.select(0)
            self.status_var.set("导入成功，原稿已复制到本地模板库。" if created else "该文件已在模板库中，已为你定位。")
        self._run("正在导入并识别文字，请稍候…", lambda: self.library.import_file(path), imported)

    def load_demo(self):
        if self.busy:
            return
        source = resource_path("examples", "校园创新项目汇报.pptx")
        if not source.exists():
            from sample_deck import create_demo
            self._guard(lambda: create_demo(source))
        if source.exists():
            self.import_path(source)

    def edit_metadata(self):
        if self.busy or not self.record:
            return
        self._commit_editor()
        record = self.record.copy()
        dialog = tk.Toplevel(self)
        dialog.title("编辑模板信息")
        dialog.configure(bg=WHITE)
        dialog.transient(self)
        dialog.resizable(False, False)
        panel = ttk.Frame(dialog, style="Card.TFrame", padding=24)
        panel.pack(fill="both", expand=True)
        entries = {}
        for field, title in [("name", "模板名称"), ("category", "分类"), ("tags", "标签（多个标签可用逗号分隔）"), ("description", "备注")]:
            ttk.Label(panel, text=title).pack(anchor="w", pady=(8, 5))
            variable = tk.StringVar(value=record[field])
            ttk.Entry(panel, textvariable=variable, width=46).pack(fill="x")
            entries[field] = variable
        def save():
            try:
                self.library.update(record["id"], **{key: value.get() for key, value in entries.items()})
                dialog.destroy()
                self.search_var.set("")
                self.refresh_library(record["id"])
                self.record = self.library.get(record["id"])
                self._update_details()
                self._draw_preview()
                self.status_var.set("名称、分类、标签和备注已保存，可在左侧搜索。")
            except Exception as exc:
                messagebox.showerror("保存失败", str(exc), parent=dialog)
        ttk.Button(panel, text="保存信息", style="Primary.TButton", command=save).pack(anchor="e", pady=(20, 0))
        dialog.grab_set()
        dialog.update_idletasks()
        dialog.geometry(f"+{self.winfo_x()+160}+{self.winfo_y()+150}")

    def delete_record(self):
        if self.busy or not self.record:
            return
        record = self.record
        if messagebox.askyesno("删除模板项目", f"删除“{record['name']}”？\n\n将移除库内原稿、替换方案和库内提取副本。\n外部原稿及你另存的文件会保留。", parent=self):
            def delete():
                self.library.delete(record["id"])
                self._clear_detail()
                self.refresh_library()
                self.status_var.set("模板项目已从本地库删除。")
            self._guard(delete)

    def open_original(self):
        if self.record and not self.busy:
            self._guard(lambda: open_file(self.library.source_path(self.record)))

    def export_dialog(self):
        if self.busy:
            return
        if not self.record:
            messagebox.showinfo("先导入文件", "请先导入并选择一份 PPTX / POTX。", parent=self)
            return
        self._commit_editor()
        name = re.sub(r'[<>:"/\\|?*]', "_", self.record["name"])
        path = filedialog.asksaveasfilename(parent=self, title="提取并保存模板", initialfile=name + "_模板.pptx",
                                          defaultextension=".pptx", filetypes=[("可编辑演示文稿", "*.pptx"), ("PowerPoint 模板", "*.potx")])
        if path:
            self.export_to(path)

    def export_to(self, path, notify=True):
        if self.busy or not self.record:
            return
        self._commit_editor()
        record = self.record.copy()
        source = self.library.source_path(record)
        # Internal originals and generated assets are managed by the application.
        output = Path(path).resolve()
        protected = [self.library.originals.resolve(), self.library.generated.resolve()]
        if any(output == folder or folder in output.parents for folder in protected):
            self._guard(lambda: self._raise(ExtractionError("请选择模板库内部目录以外的导出位置。")))
            return
        overrides = dict(self.overrides)
        shared, notes, properties = self.shared_var.get(), self.notes_var.get(), self.properties_var.get()
        def work():
            result = export_template(source, output, overrides, include_shared=shared,
                                     clear_notes=notes, clear_properties=properties)
            try:
                self.library.record_export(record["id"], result)
                return result, None
            except Exception as exc:
                return result, str(exc)
        def completed(pair):
            result, storage_error = pair
            self.refresh_library(record["id"])
            self.status_var.set(f"提取成功：{result.slide_count} 页 / 替换 {result.changed_paragraphs} 段；" +
                                ("已导出，但库内保存失败。" if storage_error else "已导出并自动存入模板库。"))
            if notify:
                if storage_error:
                    messagebox.showwarning("文件已导出，库内保存失败", f"文件已保存在：\n{result.output}\n\n库内副本保存失败：{storage_error}", parent=self)
                else:
                    messagebox.showinfo("模板已提取并保存", f"已替换 {result.changed_paragraphs} 段文字，保留 {result.slide_count} 页原有设计。\n\n外部文件：{result.output}\n\n库内副本已自动保存，可在“已保存的模板”中搜索、打开或另存。\n复杂排版请用 PowerPoint 复核。", parent=self)
        self._run("正在提取模板并保存到本地库…", work, completed)

    def _selected_history(self):
        selected = self.history_tree.selection()
        if not selected:
            messagebox.showinfo("选择模板", "请在“已保存的模板”中选择一条记录。", parent=self)
            return None
        return self.history_rows.get(selected[0])

    def open_saved(self):
        row = self._selected_history()
        if row:
            self._guard(lambda: open_file(self.library.export_path(row)))

    def save_copy(self):
        row = self._selected_history()
        if not row:
            return
        source = self.library.export_path(row)
        path = filedialog.asksaveasfilename(parent=self, title="另存已提取的模板", initialfile=Path(row["destination"]).name,
                                          defaultextension=source.suffix, filetypes=[("PowerPoint 文件", "*" + source.suffix)])
        if path:
            def copy():
                output = Path(path).resolve()
                if output == source:
                    raise ExtractionError("请选择另一个文件名。")
                if output.suffix.lower() != source.suffix.lower():
                    raise ExtractionError(f"另存文件请保留 {source.suffix} 扩展名。")
                for directory in (self.library.originals, self.library.generated):
                    if directory.resolve() in output.parents:
                        raise ExtractionError("请选择模板库内部目录以外的位置。")
                shutil.copyfile(source, output)
                self.status_var.set(f"已另存模板：{output}")
            self._guard(copy)

    def show_help(self):
        messagebox.showinfo("使用帮助", "1. 导入 PPTX / POTX，或点击“载入示例”。\n"
                            "2. 检查文字替换列表，选中段落后可修改、保留原文、恢复建议。\n"
                            "3. 按需勾选替换版式和母版文字，点击“提取并保存模板”。\n"
                            "4. 导出结果自动存一份到本地库，左侧可搜索名称、分类、标签和文件名。\n"
                            "5. 在“已保存的模板”中打开或另存文件。\n\n"
                            "图片、图表、SmartArt 和嵌入对象保持原样；其中的文字不自动替换。"
                            "批注、外部链接及其他嵌入信息可能仍保留，本工具不作完整脱敏。\n"
                            "母版/版式开关及清空备注/属性开关按当前会话生效；文字替换方案自动保存。\n\n"
                            f"数据目录：{self.library.directory}\n\n快捷键：Ctrl+O 导入 / Ctrl+E 提取 / F5 刷新", parent=self)

    def _close(self):
        if self.busy:
            messagebox.showinfo("任务进行中", "正在处理文件，请等待完成后再关闭。", parent=self)
            return
        try:
            self._commit_editor()
        except Exception as exc:
            messagebox.showerror("保存失败", f"尚未保存当前修改，请检查磁盘空间后重试。\n{exc}", parent=self)
            return
        self.closed = True
        self.after_cancel(self._poll_timer)
        self.destroy()
