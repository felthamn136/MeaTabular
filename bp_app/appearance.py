"""Application appearance and chart accessibility preferences."""

import json
import os
import tempfile
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageDraw, ImageTk

from .palette import (
    APPROVED_BACKGROUND, APPROVED_BLUE, APPROVED_BORDER, APPROVED_HOVER,
    APPROVED_MUTED, APPROVED_SELECTED, APPROVED_SURFACE, APPROVED_TEXT,
)


LIGHT_THEME = "MeaTabularLight"
ALTERNATE_ROW_BACKGROUND = "#d7e3f5"
ALTERNATE_ROW_TAG = "alternate-row"


def configure_alternating_rows(table):
    table.tag_configure(ALTERNATE_ROW_TAG, background=ALTERNATE_ROW_BACKGROUND)


def alternating_row_tags(index):
    return (ALTERNATE_ROW_TAG,) if index % 2 else ()


def _rounded_style_image(root, fill, outline, background, size, radius):
    scale = 3
    # Tk tiles the image's centre when drawing large widgets.
    size = max(size, 128)
    image = Image.new("RGBA", (size * scale, size * scale), background)
    ImageDraw.Draw(image).rounded_rectangle(
        (scale, scale, (size - 1) * scale - 1, (size - 1) * scale - 1),
        radius=radius * scale, fill=fill, outline=outline, width=scale,
    )
    return ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS), master=root)


def load_chart_accessibility(path, choices):
    try:
        with path.open(encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return "Normal Vision"
    if not isinstance(data, dict) or not isinstance(data.get("palette"), str) or data["palette"] not in choices:
        raise ValueError("The chart accessibility preference is invalid.")
    return data["palette"]


def save_chart_accessibility(path, palette):
    _save_preference(path, {"palette": palette}, ".chart-accessibility-")


def _save_preference(path, data, prefix):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, prefix=prefix, suffix=".tmp", delete=False,
        ) as file:
            temporary = file.name
            json.dump(data, file)
            file.write("\n")
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            os.unlink(temporary)


def apply_popup_appearance(window):
    appearance = getattr(window._root(), "_appearance_controller", None)
    if appearance is not None:
        window._themed_popup = True
        appearance.apply_popup_tree(window)


def center_window(window, parent):
    root = parent._root()
    apply_popup_appearance(window)
    root.update_idletasks()
    window.update_idletasks()
    x = root.winfo_rootx() + (root.winfo_width() - window.winfo_reqwidth()) // 2
    y = root.winfo_rooty() + (root.winfo_height() - window.winfo_reqheight()) // 2
    window.geometry(f"{x:+d}{y:+d}")
    window.deiconify()
    window.update_idletasks()
    x += round(root.winfo_rootx() + root.winfo_width() / 2 - window.winfo_rootx() - window.winfo_width() / 2)
    y += round(root.winfo_rooty() + root.winfo_height() / 2 - window.winfo_rooty() - window.winfo_height() / 2)
    window.geometry(f"{x:+d}{y:+d}")


class Appearance:
    def __init__(self, root, heading_font):
        self.root = root
        self.heading_font = heading_font
        self.style = ttk.Style(root)
        if LIGHT_THEME not in self.style.theme_names():
            self.style.theme_create(LIGHT_THEME, parent="clam")
        self.style.theme_use(LIGHT_THEME)
        root.configure(background=APPROVED_BACKGROUND)
        for option, value in (
            ("background", APPROVED_SURFACE),
            ("foreground", APPROVED_TEXT),
            ("insertBackground", APPROVED_TEXT),
            ("selectBackground", APPROVED_SELECTED),
            ("selectForeground", APPROVED_TEXT),
        ):
            root.option_add(f"*Text.{option}", value)
        self.configure_light_theme()
        self.configure_dashboard_styles()
        self.configure_approved_dashboard()
        root.bind_all("<Map>", self.on_map, add="+")

    def configure_light_theme(self):
        style = self.style
        style.configure(".", background=APPROVED_BACKGROUND, foreground=APPROVED_TEXT, fieldbackground=APPROVED_SURFACE)
        style.configure("TFrame", background=APPROVED_BACKGROUND)
        style.configure("TLabel", background=APPROVED_BACKGROUND, foreground=APPROVED_TEXT)
        style.configure("TLabelframe", background=APPROVED_BACKGROUND, foreground=APPROVED_TEXT)
        style.configure("TLabelframe.Label", background=APPROVED_BACKGROUND, foreground=APPROVED_TEXT,
                        font=self.heading_font)
        style.configure("TButton", background=APPROVED_SURFACE, foreground=APPROVED_TEXT, bordercolor=APPROVED_BORDER,
                        padding=(5, 1))
        style.map("TButton", background=[("disabled", "#edf1f5"), ("active", APPROVED_HOVER)],
                  foreground=[("disabled", "#707880")])
        style.configure("TCheckbutton", background=APPROVED_BACKGROUND, foreground=APPROVED_TEXT)
        style.map("TCheckbutton", background=[("active", APPROVED_BACKGROUND)], foreground=[("disabled", "#707880")],
                  indicatorbackground=[("disabled", "#edf1f5"), ("selected", APPROVED_BLUE)],
                  indicatorforeground=[("disabled", "#707880"), ("selected", "#ffffff")])
        style.configure("TEntry", fieldbackground=APPROVED_SURFACE, foreground=APPROVED_TEXT)
        for name in ("TCombobox", "TSpinbox"):
            style.configure(name, fieldbackground=APPROVED_SURFACE, background=APPROVED_SURFACE,
                            foreground=APPROVED_TEXT, arrowcolor=APPROVED_MUTED)
            style.map(name, fieldbackground=[("readonly", APPROVED_SURFACE), ("disabled", "#edf1f5")],
                      foreground=[("disabled", "#707880")])
        style.configure("Treeview", background=APPROVED_SURFACE, fieldbackground=APPROVED_SURFACE,
                        foreground=APPROVED_TEXT,
                        rowheight=27)
        style.map("Treeview", background=[("selected", APPROVED_SELECTED)], foreground=[("selected", APPROVED_TEXT)])
        style.configure("Treeview.Heading", background=APPROVED_SELECTED, foreground=APPROVED_TEXT)
        for name in ("Horizontal.TScrollbar", "Vertical.TScrollbar"):
            style.configure(name, background=APPROVED_SURFACE, troughcolor=APPROVED_BACKGROUND,
                            bordercolor=APPROVED_BORDER, arrowcolor=APPROVED_BLUE)
            style.map(name, background=[("active", APPROVED_HOVER)])
        style.configure("Horizontal.TProgressbar", background=APPROVED_BLUE, troughcolor=APPROVED_SURFACE,
                        bordercolor=APPROVED_BORDER)
        style.configure("TSeparator", background=APPROVED_BORDER)

    def configure_dashboard_styles(self):
        background = APPROVED_BACKGROUND
        surface = APPROVED_SURFACE
        foreground = APPROVED_TEXT
        muted = APPROVED_MUTED
        style = self.style
        style.configure("Dashboard.TFrame", background=background)
        border = APPROVED_BORDER
        style.configure("DashboardCard.TFrame", background=surface, bordercolor=border,
                        lightcolor=border, darkcolor=border)
        style.configure("DashboardCard.TLabel", background=surface, foreground=foreground)
        style.configure("DashboardMuted.TLabel", background=surface, foreground=muted)
        style.configure("SettingsCard.TLabelframe", background=surface, foreground=foreground,
                        relief="solid", borderwidth=1, bordercolor=border, lightcolor=border, darkcolor=border)
        style.configure("SettingsCard.TLabelframe.Label", background=surface, foreground=foreground,
                        font=self.heading_font)
        style.configure("DashboardCard.TCheckbutton", background=surface, foreground=foreground)
        style.map("DashboardCard.TCheckbutton", background=[("active", surface)],
                  foreground=[("disabled", "#707880")])
        style.configure("Dashboard.TButton", padding=(5, 1))
        style.configure("DashboardPrimary.TButton", padding=(7, 1),
                        background=APPROVED_BLUE, foreground="#ffffff")
        style.map("DashboardPrimary.TButton",
                  background=[("disabled", "#edf1f5"),
                              ("active", "#0057c8")],
                  foreground=[("disabled", "#707880")])
        style.configure("DashboardBrand.TLabel", background=background, foreground=foreground,
                        font=("TkDefaultFont", 12, "bold"))
        style.configure("History.Treeview", background=surface, fieldbackground=surface, foreground=foreground,
                        rowheight=27)
        style.map("History.Treeview", background=[("selected", APPROVED_SELECTED)],
                  foreground=[("selected", foreground)])
        style.configure("History.Treeview.Heading", background=APPROVED_SELECTED,
                        foreground=foreground)
        style.configure("App.TNotebook", background=background, borderwidth=0)
        style.configure("App.TNotebook.Tab", padding=(9, 5), foreground=foreground,
                        background=background)
        style.map("App.TNotebook.Tab",
                  background=[("selected", APPROVED_SELECTED)],
                  foreground=[("selected", APPROVED_BLUE)])
        for prefix, color in (("Popup", background), ("PopupCard", surface)):
            style.configure(f"{prefix}.TFrame", background=color)
            style.configure(f"{prefix}.TLabel", background=color, foreground=foreground)
            style.configure(f"{prefix}.TCheckbutton", background=color, foreground=foreground)
            style.map(f"{prefix}.TCheckbutton", background=[("active", color)],
                      foreground=[("disabled", "#707880")])
        style.configure("Popup.TLabelframe", background=surface, foreground=foreground)
        style.configure("Popup.TLabelframe.Label", background=surface, foreground=foreground)
        style.configure("Popup.TButton", background=surface, foreground=foreground)
        style.map("Popup.TButton", background=[("active", APPROVED_HOVER)],
                  foreground=[("disabled", "#707880")])
        style.configure("Popup.Treeview", background=surface, fieldbackground=surface, foreground=foreground)
        style.map("Popup.Treeview", background=[("selected", APPROVED_SELECTED)],
                  foreground=[("selected", foreground)])
        style.configure("Popup.Treeview.Heading", background=APPROVED_SELECTED,
                        foreground=foreground)
        timer = "#f7f9fc"
        breathing = "#d9eeec"
        breathing_text = "#173238"
        safety = "#fff9ee"
        safety_text = "#5a4a2d"
        for name, color in (("ProtocolTimer", timer), ("ProtocolBreathing", breathing)):
            style.configure(f"{name}.TFrame", background=color)
            style.configure(f"{name}.TLabel", background=color,
                            foreground=breathing_text if name == "ProtocolBreathing" else foreground)
        style.configure("ProtocolSafety.TLabel", background=safety, foreground=safety_text)
        style.configure("ProtocolHeading.TLabel", background=background, foreground=foreground,
                        font=("TkDefaultFont", 14, "bold"))
        style.configure("ProtocolMuted.TLabel", background=background, foreground=muted)

    def configure_approved_dashboard(self):
        style = self.style
        background = APPROVED_BACKGROUND
        surface = APPROVED_SURFACE
        text = APPROVED_TEXT
        border = APPROVED_BORDER
        hover = APPROVED_HOVER
        primary = APPROVED_BLUE
        primary_hover = "#0057c8"
        disabled = "#edf1f5"
        disabled_text = "#707880"
        selected = APPROVED_SELECTED

        if not hasattr(self.root, "_approved_dashboard_images"):
            self.root._approved_dashboard_images = {}
        images_by_theme = self.root._approved_dashboard_images
        theme = style.theme_use()
        if theme not in images_by_theme:
            images = {
                name: _rounded_style_image(self.root, fill, outline, background, size, radius)
                for name, fill, outline, size, radius in (
                    ("card", surface, border, 20, 6),
                    ("button", surface, border, 16, 4),
                    ("hover", hover, border, 16, 4),
                    ("primary", primary, primary, 16, 4),
                    ("primary_hover", primary_hover, primary_hover, 16, 4),
                    ("primary_disabled", disabled, border, 16, 4),
                    ("selected", selected, selected, 20, 6),
                )
            }
            images_by_theme[theme] = images
            style.element_create("ApprovedCard.border", "image", images["card"],
                                 border=6, width=20, height=20, sticky="nsew")
            style.element_create("ApprovedButton.border", "image", images["button"],
                                 ("active", images["hover"]), border=4, width=16, height=16, sticky="nsew")
            style.element_create("ApprovedPrimary.border", "image", images["primary"],
                                 ("disabled", images["primary_disabled"]), ("active", images["primary_hover"]),
                                 border=4, width=16, height=16, sticky="nsew")
            style.element_create("ApprovedTab.border", "image", images["button"],
                                 ("selected", images["selected"]), ("active", images["hover"]),
                                 border=6, width=16, height=16, sticky="nsew")

        style.layout("ApprovedCard.TFrame", [("ApprovedCard.border", {"sticky": "nswe"})])
        style.layout("SettingsCard.TLabelframe", [("ApprovedCard.border", {"sticky": "nswe"})])
        for name, element in (("TButton", "ApprovedButton.border"),
                              ("ApprovedAction.TButton", "ApprovedButton.border"),
                              ("DashboardPrimary.TButton", "ApprovedPrimary.border"),
                              ("ApprovedPrimary.TButton", "ApprovedPrimary.border")):
            style.layout(name, [(element, {"sticky": "nswe", "children": [
                ("Button.focus", {"sticky": "nswe", "children": [
                    ("Button.padding", {"sticky": "nswe", "children": [
                        ("Button.label", {"sticky": "nswe"}),
                    ]}),
                ]}),
            ]})])
        style.layout("App.TNotebook.Tab", [("ApprovedTab.border", {"sticky": "nswe", "children": [
            ("Notebook.padding", {"sticky": "nswe", "children": [
                ("Notebook.focus", {"sticky": "nswe", "children": [
                    ("Notebook.label", {"sticky": ""}),
                ]}),
            ]}),
        ]})])

        style.configure("Approved.TFrame", background=background)
        style.configure("ApprovedContent.TFrame", background=surface)
        style.configure("ApprovedCard.TFrame", background=surface)
        style.configure("ApprovedCard.TLabel", background=surface, foreground=text)
        style.configure("ApprovedCard.TCheckbutton", background=surface, foreground=text)
        style.map("ApprovedCard.TCheckbutton", background=[("active", surface)],
                  foreground=[("disabled", disabled_text)],
                  indicatorbackground=[("disabled", disabled), ("selected", primary)],
                  indicatorforeground=[("selected", "#ffffff")])
        style.configure("Approved.TCombobox", background=surface, fieldbackground=surface, foreground=text)
        style.map("Approved.TCombobox", fieldbackground=[("readonly", surface), ("disabled", disabled)],
                  foreground=[("disabled", disabled_text)])
        style.configure("ApprovedAction.TButton", background=surface, foreground=text, padding=(5, 1))
        style.map("ApprovedAction.TButton", background=[("active", hover)],
                  foreground=[("disabled", disabled_text)])
        style.configure("ApprovedPrimary.TButton", background=primary, foreground="#ffffff", padding=(7, 1))
        style.map("ApprovedPrimary.TButton", background=[("disabled", disabled), ("active", primary_hover)],
                  foreground=[("disabled", disabled_text)])
        style.configure("DashboardBrand.TLabel", background=background, foreground=text,
                        font=("TkDefaultFont", 16, "bold"))
        style.configure("ApprovedStatus.TLabel", background=background, foreground=text)
        style.configure("App.TNotebook", background=background, borderwidth=0,
                        bordercolor=background, lightcolor=background, darkcolor=background)
        style.configure("App.TNotebook.Tab", background=surface, foreground=text, padding=(6, 3))
        style.map("App.TNotebook.Tab", background=[("selected", selected)],
                  foreground=[("selected", APPROVED_BLUE),
                              ("disabled", disabled_text)])

    def apply_popup_tree(self, widget):
        self.apply_popup_widget(widget)
        for child in widget.winfo_children():
            self.apply_popup_tree(child)

    def apply_popup_widget(self, widget):
        if isinstance(widget, (tk.Toplevel, tk.Canvas)) and not getattr(widget, "_preserve_appearance", False):
            widget.configure(background=APPROVED_BACKGROUND)
        if not isinstance(widget, ttk.Widget):
            return
        style = str(widget.cget("style"))
        if style and not style.startswith(("Popup.", "PopupCard.")):
            return
        if isinstance(widget, ttk.LabelFrame):
            widget.configure(style="Popup.TLabelframe")
            return
        if isinstance(widget, ttk.Treeview):
            widget.configure(style="Popup.Treeview")
            return
        if isinstance(widget, ttk.Button):
            widget.configure(style="Popup.TButton")
            return
        parent = widget.master
        while parent is not None and not isinstance(parent, (tk.Tk, tk.Toplevel, ttk.LabelFrame)):
            parent = parent.master
        prefix = "PopupCard" if isinstance(parent, ttk.LabelFrame) else "Popup"
        for kind, suffix in ((ttk.Frame, "TFrame"), (ttk.Label, "TLabel"), (ttk.Checkbutton, "TCheckbutton")):
            if isinstance(widget, kind):
                widget.configure(style=f"{prefix}.{suffix}")
                break

    def on_map(self, event):
        if isinstance(event.widget, tk.Misc) and getattr(event.widget.winfo_toplevel(), "_themed_popup", False):
            self.apply_popup_widget(event.widget)
