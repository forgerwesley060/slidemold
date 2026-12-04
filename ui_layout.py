"""Visual layout for the native, local presentation workspace."""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

from ui_components import (
    BG, BLUE, FONT, GREEN, INK, LINE, MUTED, PALE_BLUE, WHITE,
    WorkspaceTabs, icon, rounded_rect,
)


def style_workspace(app):
    style = ttk.Style(app)
    style.theme_use("clam")
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=WHITE)
    style.configure("TLabel", background=WHITE, foreground=INK, font=(FONT, 10))
    style.configure("Muted.TLabel", foreground=MUTED, font=(FONT, 9))
    style.configure("Title.TLabel", font=(FONT, 20, "bold"))
    style.configure("Section.TLabel", font=(FONT, 11, "bold"))
    app.button_images = []
    for name, fills, outline, foreground in [
        ("TButton", (WHITE, "#F5F7FA", "#EDF0F5", "#F7F8FA"), LINE, INK),
        ("Primary.TButton", (BLUE, "#265EE2", "#1E50C5", "#B2C4EC"), None, WHITE),
    ]:
        images = []
        for fill in fills:
            image = Image.new("RGB", (32, 32), WHITE)
            ImageDraw.Draw(image).rounded_rectangle((0, 0, 31, 31), radius=6,
                                                   fill=fill, outline=outline or fill)
            photo = ImageTk.PhotoImage(image, master=app)
            app.button_images.append(photo)
            images.append(photo)
        element = "MoldPrimary" if name.startswith("Primary") else "MoldButton"
        style.element_create(element, "image", images[0], ("disabled", images[3]),
                             ("pressed", images[2]), ("active", images[1]),
                             border=7, sticky="nsew")
        style.layout(name, [(element, {"sticky": "nsew", "children": [
            ("Button.padding", {"sticky": "nsew", "children": [
                ("Button.focus", {"sticky": "nsew", "children": [
                    ("Button.label", {"sticky": "nsew"}),
                ]}),
            ]}),
        ]})])
        style.configure(name, font=(FONT, 10), foreground=foreground,
                        padding=(12, 3), borderwidth=0)
        style.map(name, foreground=[("disabled", "#93A0B3" if foreground == INK else WHITE)])
    style.configure("TEntry", font=(FONT, 10), fieldbackground=WHITE, padding=(10, 9),
                    borderwidth=1, bordercolor=LINE, lightcolor=LINE, darkcolor=LINE)
    style.map("TEntry", bordercolor=[("focus", BLUE)], lightcolor=[("focus", BLUE)])
    style.configure("Treeview", font=(FONT, 10), rowheight=37, background=WHITE,
                    fieldbackground=WHITE, foreground=INK, borderwidth=0,
                    lightcolor=WHITE, darkcolor=WHITE)
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.configure("Treeview.Heading", font=(FONT, 9), padding=(9, 11),
                    background="#F5F7FA", foreground=MUTED, relief="flat", borderwidth=0)
    style.map("Treeview.Heading", background=[("active", "#EEF1F6")])
    style.map("Treeview", background=[("selected", PALE_BLUE)],
              foreground=[("selected", "#2756C3")])
    style.configure("Library.Treeview", rowheight=46)
    check_images = []
    for selected in (False, True):
        image = Image.new("RGB", (19, 16), WHITE)
        draw = ImageDraw.Draw(image)
        draw.rounded_rectangle((1, 1, 14, 14), radius=3,
                               fill=BLUE if selected else WHITE,
                               outline=BLUE if selected else "#C7CFDB")
        if selected:
            draw.line((4, 7, 7, 10, 12, 5), fill=WHITE, width=2)
        photo = ImageTk.PhotoImage(image, master=app)
        app.button_images.append(photo)
        check_images.append(photo)
    style.element_create("MoldCheck", "image", check_images[0], ("selected", check_images[1]))
    style.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("MoldCheck", {"side": "left", "sticky": ""}),
        ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [
            ("Checkbutton.label", {"sticky": "nswe"}),
        ]}),
    ]})])
    style.configure("TCheckbutton", background=WHITE, foreground=MUTED, font=(FONT, 9))
    style.map("TCheckbutton", background=[("active", WHITE)])
    style.configure("Vertical.TScrollbar", background="#DCE1E9", troughcolor=WHITE,
                    borderwidth=0, arrowsize=8, lightcolor=WHITE, darkcolor=WHITE,
                    gripcount=0)
    style.layout("Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {
        "sticky": "ns", "children": [("Vertical.Scrollbar.thumb", {
            "expand": True, "sticky": "nswe",
        })],
    })])


def _card(parent, **kwargs):
    return tk.Frame(parent, bg=WHITE, highlightthickness=1,
                    highlightbackground=LINE, bd=0, **kwargs)


def build_workspace(app):
    app.grid_rowconfigure(1, weight=1)
    app.grid_columnconfigure(0, weight=1)
    header = tk.Frame(app, bg=WHITE, height=76)
    header.grid(row=0, column=0, sticky="ew")
    header.pack_propagate(False)
    logo = tk.Canvas(header, width=38, height=38, bg=WHITE, highlightthickness=0)
    rounded_rect(logo, 1, 1, 37, 37, radius=9, fill=BLUE, outline="")
    logo.create_rectangle(10, 9, 27, 28, outline=WHITE, width=1.5)
    logo.create_line(15, 14, 23, 14, fill=WHITE, width=1.5)
    logo.create_line(15, 19, 23, 19, fill=WHITE, width=1.5)
    logo.create_line(15, 24, 20, 24, fill=WHITE, width=1.5)
    logo.pack(side="left", padx=(24, 11))
    brand = tk.Frame(header, bg=WHITE)
    brand.pack(side="left")
    tk.Label(brand, text="幻灯模具", font=(FONT, 15, "bold"), fg=INK, bg=WHITE).pack(anchor="w")
    tk.Label(brand, text="让好设计再次使用", font=(FONT, 9), fg=MUTED, bg=WHITE).pack(anchor="w", pady=(2, 0))
    tk.Frame(header, bg=LINE, width=1, height=27).pack(side="left", padx=25)
    tk.Label(header, text="我的空间  /  模板工作台", font=(FONT, 10), bg=WHITE, fg=MUTED).pack(side="left")
    local = tk.Frame(header, bg=WHITE)
    local.pack(side="right", padx=(15, 25))
    tk.Label(local, text="●", font=(FONT, 8), bg=WHITE, fg=GREEN).pack(side="left", padx=(0, 6))
    tk.Label(local, text="本地工作空间", font=(FONT, 9), bg=WHITE, fg=MUTED).pack(side="left")
    ttk.Button(header, text="＋  导入 PPT", style="Primary.TButton",
               command=app.import_dialog).pack(side="right", padx=(10, 0))
    ttk.Button(header, text="使用帮助", command=app.show_help).pack(side="right", padx=(0, 2))
    tk.Frame(app, bg=LINE, height=1).grid(row=0, column=0, sticky="sew")

    workspace = tk.Frame(app, bg=BG)
    workspace.grid(row=1, column=0, sticky="nsew", padx=20, pady=(18, 16))
    workspace.grid_rowconfigure(0, weight=1)
    workspace.grid_columnconfigure(1, weight=1)
    library_card = _card(workspace, width=292)
    library_card.grid(row=0, column=0, sticky="ns", padx=(0, 16))
    library_card.grid_propagate(False)
    library_card.grid_columnconfigure(0, weight=1)
    library_card.grid_rowconfigure(0, weight=1)
    left = ttk.Frame(library_card, style="Card.TFrame", padding=(16, 17, 16, 15))
    left.grid(row=0, column=0, sticky="nsew")
    title = ttk.Frame(left, style="Card.TFrame")
    title.pack(fill="x", pady=(0, 17))
    icon(title, "grid", size=20, color=INK).pack(side="left", padx=(0, 8))
    ttk.Label(title, text="我的模板库", style="Section.TLabel").pack(side="left")
    app.library_count_label = ttk.Label(title, text="0 项", style="Muted.TLabel")
    app.library_count_label.pack(side="right")
    search = tk.Frame(left, bg="#F5F7FA", highlightthickness=1, highlightbackground=LINE)
    search.pack(fill="x", pady=(0, 7))
    icon(search, "search", size=17, background="#F5F7FA").pack(side="left", padx=(9, 4))
    app.search_entry = tk.Entry(search, textvariable=app.search_var, font=(FONT, 9),
                                bg="#F5F7FA", fg=INK, relief="flat", bd=0,
                                insertbackground=BLUE, highlightthickness=0)
    app.search_entry.pack(side="left", fill="x", expand=True, ipady=9, padx=(2, 8))
    ttk.Label(left, text="搜索名称、页面文字、标签或文件名", style="Muted.TLabel").pack(anchor="w", pady=(0, 12))
    bottom = ttk.Frame(left, style="Card.TFrame")
    bottom.pack(side="bottom", fill="x")
    list_box = ttk.Frame(left, style="Card.TFrame")
    list_box.pack(fill="both", expand=True)
    app.library_tree = ttk.Treeview(list_box, columns=("name", "status"), show="headings",
                                    style="Library.Treeview", selectmode="browse", height=4)
    for name, label, width, stretch in [("name", "模板项目", 170, True), ("status", "成品", 58, False)]:
        app.library_tree.heading(name, text=label)
        app.library_tree.column(name, width=width, minwidth=58, stretch=stretch)
    scroll = ttk.Scrollbar(list_box, orient="vertical", command=app.library_tree.yview)
    app.library_tree.configure(yscrollcommand=scroll.set)
    app.library_tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    app.library_tree.bind("<<TreeviewSelect>>", app._select_record)
    app.library_tree.bind("<Double-1>", lambda _: app.edit_metadata())
    preview_title = ttk.Frame(bottom, style="Card.TFrame")
    preview_title.pack(fill="x", pady=(13, 8))
    ttk.Label(preview_title, text="原稿封面", style="Section.TLabel").pack(side="left")
    tk.Label(preview_title, text="原稿保留", font=(FONT, 8), bg="#EFF8F3", fg=GREEN,
             padx=6, pady=3).pack(side="right")
    app.preview_canvas = tk.Canvas(bottom, height=125, bg="#EFF3FA", highlightthickness=0)
    app.preview_canvas.pack(fill="x")
    app.preview_canvas.bind("<Configure>", lambda _: app._draw_preview())
    app.meta_label = ttk.Label(bottom, text="支持 PPTX / POTX；原稿会复制到本地库。",
                               wraplength=246, style="Muted.TLabel", justify="left")
    app.meta_label.pack(fill="x", pady=(10, 12))
    actions = ttk.Frame(bottom, style="Card.TFrame")
    actions.pack(fill="x")
    ttk.Button(actions, text="编辑信息", command=app.edit_metadata).pack(side="left", expand=True, fill="x", padx=(0, 6))
    ttk.Button(actions, text="删除项目", command=app.delete_record).pack(side="left", expand=True, fill="x")
    metrics_line = tk.Frame(bottom, bg=LINE, height=1)
    metrics_line.pack(fill="x", pady=(15, 12))
    metrics = ttk.Frame(bottom, style="Card.TFrame")
    metrics.pack(fill="x")
    app.stat_labels = []
    for index, label in enumerate(("模板项目", "收录页面", "已存成品")):
        metrics.grid_columnconfigure(index, weight=1)
        item = ttk.Frame(metrics, style="Card.TFrame")
        item.grid(row=0, column=index, sticky="ew")
        number = ttk.Label(item, text="0", font=(FONT, 18, "bold"))
        number.pack(anchor="w")
        ttk.Label(item, text=label, style="Muted.TLabel").pack(anchor="w", pady=(3, 0))
        app.stat_labels.append(number)

    compact_mode = [None]

    def adapt_sidebar(event):
        if event.widget != app:
            return
        compact = app.winfo_height() < 820
        if compact == compact_mode[0]:
            return
        compact_mode[0] = compact
        if compact:
            metrics_line.pack_forget()
            metrics.pack_forget()
            app.preview_canvas.configure(height=90)
        else:
            metrics_line.pack(fill="x", pady=(15, 12))
            metrics.pack(fill="x")
            app.preview_canvas.configure(height=125)

    app.bind("<Configure>", adapt_sidebar, add="+")

    main = _card(workspace)
    main.grid(row=0, column=1, sticky="nsew")
    right = ttk.Frame(main, style="Card.TFrame", padding=(22, 18, 22, 16))
    right.pack(fill="both", expand=True)
    detail = ttk.Frame(right, style="Card.TFrame")
    detail.pack(fill="x")
    detail_actions = ttk.Frame(detail, style="Card.TFrame")
    detail_actions.pack(side="right")
    ttk.Button(detail_actions, text="载入示例", command=app.load_demo).pack(side="left", padx=(0, 7))
    ttk.Button(detail_actions, text="打开原稿", command=app.open_original).pack(side="left")
    app.detail_title = ttk.Label(detail, text="从一份好看的 PPT 开始", style="Title.TLabel")
    app.detail_title.pack(side="left", fill="x", expand=True)
    app.detail_info = ttk.Label(right, text="导入 → 检查替换文字 → 提取并保存 → 在模板库中查找", style="Muted.TLabel")
    app.detail_info.pack(anchor="w", pady=(6, 12))
    app.tabs = WorkspaceTabs(right)
    app.tabs.pack(fill="both", expand=True)
    extract = ttk.Frame(app.tabs.pages, style="Card.TFrame", padding=(0, 13, 0, 0))
    saved = ttk.Frame(app.tabs.pages, style="Card.TFrame", padding=(0, 15, 0, 0))
    app.tabs.add(extract, text="文字替换与提取")
    app.tabs.add(saved, text="已保存的模板")

    status = tk.Frame(app, bg=WHITE, padx=20, pady=8)
    status.grid(row=2, column=0, sticky="ew")
    tk.Label(status, text="●", bg=WHITE, fg=GREEN, font=(FONT, 8)).pack(side="left", padx=(0, 7))
    ttk.Label(status, text="PPTX  /  POTX", style="Muted.TLabel").pack(side="right", padx=(12, 0))
    app.progress = ttk.Progressbar(status, mode="indeterminate", length=100)
    tk.Label(status, textvariable=app.status_var, bg=WHITE, fg=MUTED,
             font=(FONT, 9), anchor="w").pack(side="left", fill="x", expand=True)
    tk.Frame(app, bg=LINE, height=1).grid(row=2, column=0, sticky="new")
    return extract, saved
