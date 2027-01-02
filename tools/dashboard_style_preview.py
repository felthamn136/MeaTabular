"""Run an isolated dashboard design review: python -m tools.dashboard_style_preview.

The preview uses temporary example data, which is discarded when the window closes.
It never opens the application's normal database or connects to a monitor.
"""

import tempfile
import tkinter as tk
from datetime import date, datetime, time, timedelta
from pathlib import Path
from tkinter import ttk
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageTk

from bp_app import display
from bp_app.branding import set_application_icon
from bp_app.chart_data import daily_average_data
from bp_app.dashboard import CHART_DISPLAY_MODES, CHART_PALETTES, Dashboard, draw_dashboard_chart
from bp_app.palette import (
    APPROVED_BACKGROUND, APPROVED_BLUE, APPROVED_BLUE_HOVER, APPROVED_BORDER, APPROVED_HOVER,
    APPROVED_ICON, APPROVED_SURFACE, APPROVED_TEXT,
)
from bp_app.storage import archive_readings
from bp_app.targets import Targets, load_targets, save_targets


BACKGROUND = APPROVED_BACKGROUND
SURFACE = APPROVED_SURFACE
PLOT = APPROVED_SURFACE
TEXT = APPROVED_TEXT
BLUE = APPROVED_BLUE
PALETTE = ("#f51c16", "#0065e8", "#009b20")


def seed_example_data(database):
    if database.exists():
        raise FileExistsError(f"Refusing to overwrite an existing database: {database}")
    values = (
        (125, 84, 72), (127, 85, 70), (137, 86, 60), (133, 93, 55),
        (140, 84, 59), (134, 83, 58), (131, 90, 52), (140, 88, 49),
    )
    today = date.today()
    rows = []
    for offset, (systolic, diastolic, pulse) in enumerate(values):
        day = today - timedelta(days=7 - offset)
        for hour in (8, 9, 18, 19):
            timestamp = datetime.combine(day, time(hour)).strftime("%Y-%m-%d %H:%M:%S")
            rows.append((timestamp, systolic, diastolic, pulse, 0, 0))
    archive_readings(database, rows)
    save_targets(database, load_targets(database), Targets(135, 85))


class ReviewDashboard(Dashboard):
    def redraw(self, _event=None):
        if self.chart_data is None:
            self.chart.configure(background=PLOT)
            return
        session_period = CHART_DISPLAY_MODES[self.active_display_mode]
        empty_message = (
            f"No readings assigned to {session_period} sessions in this range"
            if session_period is not None else "No readings in this range"
        )
        data = daily_average_data(self.chart_data) if self.show_daily_averages.get() else self.chart_data
        normal = self.palette_name == "Normal Vision"
        dyslexia = self.palette_name == "Dyslexia"
        self.point_details = draw_dashboard_chart(
            self.chart, self.chart.winfo_width(), self.chart.winfo_height(), data,
            PALETTE if normal else CHART_PALETTES[self.palette_name],
            normal or self.palette_name in ("Protanopia", "Deuteranopia", "Tritanopia"), dyslexia,
            self.targets if self.show_target_lines.get() else None, empty_message,
        )
        if not dyslexia:
            self.chart.configure(background=PLOT)
            self.chart.itemconfigure("plot-background", fill=PLOT)
            for item in self.chart.find_all():
                if self.chart.type(item) == "text" and self.chart.itemcget(item, "fill") == "#333333":
                    self.chart.itemconfigure(item, fill=TEXT)
            for item in self.chart.find_withtag("pulse-series"):
                if self.chart.itemcget(item, "fill") == "white":
                    self.chart.itemconfigure(item, fill=PLOT)


def rounded_image(root, fill, outline, *, size=20, radius=6, backdrop=(0, 0, 0, 0)):
    scale = 3
    image = Image.new("RGBA", (size * scale, size * scale), backdrop)
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (scale, scale, (size - 1) * scale - 1, (size - 1) * scale - 1), radius=radius * scale,
        fill=fill, outline=outline, width=scale,
    )
    return ImageTk.PhotoImage(image.resize((size, size), Image.Resampling.LANCZOS), master=root)


def synchronise_icon(root):
    scale = 3
    image = Image.new("RGBA", (18 * scale, 18 * scale))
    draw = ImageDraw.Draw(image)
    bounds = (3 * scale, 3 * scale, 15 * scale, 15 * scale)
    draw.arc(bounds, 30, 200, fill="white", width=scale)
    draw.arc(bounds, 210, 380, fill="white", width=scale)
    draw.polygon([(3 * scale, 8 * scale), (3 * scale, 4 * scale), (6 * scale, 6 * scale)], fill="white")
    draw.polygon([(15 * scale, 10 * scale), (15 * scale, 14 * scale), (12 * scale, 12 * scale)], fill="white")
    return ImageTk.PhotoImage(image.resize((18, 18), Image.Resampling.LANCZOS), master=root)


def configure_review_style(root):
    style = ttk.Style(root)
    images = {
        "card": rounded_image(root, SURFACE, APPROVED_BORDER),
        "button": rounded_image(root, SURFACE, APPROVED_BORDER, size=16, radius=4),
        "hover": rounded_image(root, APPROVED_HOVER, APPROVED_BORDER, size=16, radius=4),
        "primary": rounded_image(root, BLUE, BLUE, size=16, radius=4, backdrop=BACKGROUND),
        "primary_hover": rounded_image(root, APPROVED_BLUE_HOVER, APPROVED_BLUE_HOVER,
                                       size=16, radius=4, backdrop=BACKGROUND),
        "primary_disabled": rounded_image(root, "#a9bdda", "#a9bdda", size=16, radius=4, backdrop=BACKGROUND),
        "tab_selected": rounded_image(root, BLUE, BLUE),
    }
    root._review_style_images = images
    style.element_create("ReviewCard.border", "image", images["card"], border=6, sticky="nsew")
    style.element_create("ReviewButton.border", "image", images["button"],
                         ("active", images["hover"]), border=4, sticky="nsew")
    style.element_create("ReviewPrimary.border", "image", images["primary"],
                         ("disabled", images["primary_disabled"]), ("active", images["primary_hover"]),
                         border=4, sticky="nsew")
    style.element_create("ReviewTab.border", "image", images["button"],
                         ("selected", images["tab_selected"]), ("active", images["hover"]),
                         border=6, sticky="nsew")
    style.layout("ReviewCard.TFrame", [("ReviewCard.border", {"sticky": "nswe"})])
    for name, element in (("Dashboard.TButton", "ReviewButton.border"),
                          ("DashboardPrimary.TButton", "ReviewPrimary.border")):
        style.layout(name, [(element, {"sticky": "nswe", "children": [
            ("Button.focus", {"sticky": "nswe", "children": [
                ("Button.padding", {"sticky": "nswe", "children": [
                    ("Button.label", {"sticky": "nswe"}),
                ]}),
            ]}),
        ]})])
    style.layout("App.TNotebook.Tab", [("ReviewTab.border", {"sticky": "nswe", "children": [
        ("Notebook.padding", {"sticky": "nswe", "children": [
            ("Notebook.focus", {"sticky": "nswe", "children": [
                ("Notebook.label", {"sticky": ""}),
            ]}),
        ]}),
    ]})])
    style.configure(".", background=BACKGROUND, foreground=TEXT, fieldbackground=SURFACE)
    style.configure("Dashboard.TFrame", background=BACKGROUND)
    style.configure("ReviewCard.TFrame", background=SURFACE)
    style.configure("DashboardCard.TFrame", background=SURFACE, bordercolor=APPROVED_BORDER,
                    lightcolor=APPROVED_BORDER, darkcolor=APPROVED_BORDER)
    for name in ("DashboardCard.TLabel", "DashboardMuted.TLabel"):
        style.configure(name, background=SURFACE, foreground=TEXT)
    style.configure("DashboardCard.TCheckbutton", background=SURFACE, foreground=TEXT)
    style.map("DashboardCard.TCheckbutton", background=[("active", SURFACE)],
              indicatorbackground=[("selected", APPROVED_ICON)], indicatorforeground=[("selected", "white")])
    style.configure("DashboardBrand.TLabel", background=BACKGROUND, foreground=TEXT,
                    font=("TkDefaultFont", 16, "bold"))
    style.configure("Dashboard.TButton", background=SURFACE, foreground=TEXT,
                    bordercolor=APPROVED_BORDER, padding=(5, 1))
    style.map("Dashboard.TButton", background=[("active", APPROVED_HOVER)])
    style.configure("DashboardPrimary.TButton", background=BLUE, foreground="white",
                    bordercolor=BLUE, padding=(7, 1))
    style.map("DashboardPrimary.TButton",
              background=[("disabled", "#a9bdda"), ("active", APPROVED_BLUE_HOVER)],
              foreground=[("disabled", "#ffffff")])
    style.configure("App.TNotebook", background=BACKGROUND, borderwidth=0,
                    bordercolor=BACKGROUND, lightcolor=BACKGROUND, darkcolor=BACKGROUND)
    style.configure("App.TNotebook.Tab", background=SURFACE, foreground=TEXT, padding=(6, 3))
    style.map("App.TNotebook.Tab", background=[("selected", BLUE)],
              foreground=[("disabled", "#7385a0"), ("selected", "#ffffff")])
    style.configure("TCombobox", fieldbackground=SURFACE, background=SURFACE, foreground=TEXT)
    style.map("TCombobox", fieldbackground=[("readonly", SURFACE)])
    root.configure(background=BACKGROUND)


def create_review_app(root, temporary_folder):
    database = temporary_folder / "review-readings.sqlite3"
    seed_example_data(database)
    with patch.object(display, "Dashboard", ReviewDashboard):
        app = display.ReadingDisplay(root, Path(__file__).resolve().parent.parent / "omblepy",
                                     temporary_folder, database)
    configure_review_style(root)
    root.title("Mea Tabula - Design Review - borderless (sample data)")
    for child in app.dashboard.winfo_children():
        if isinstance(child, ttk.Frame) and child.cget("style") == "DashboardCard.TFrame":
            child.configure(style="ReviewCard.TFrame")
    app.dashboard.chart.master.configure(padding=8)
    app.dashboard.sync_button.configure(
        state="normal", command=lambda: display.messagebox.showinfo(
            "Design review", "Synchronisation is unavailable in this preview. No monitor will be contacted.",
            parent=root,
        ),
    )
    app.tabs.tab(app.device_tab, state="disabled")

    review_label = ttk.Label(
        app.brand_title.master, text="DESIGN REVIEW - sample data; changes are discarded on close",
        style="DashboardBrand.TLabel", font=("TkDefaultFont", 9),
    )
    review_label.pack(side="left", padx=20)
    app.status.set("Design review: example readings only. Synchronisation is disabled.")

    sync_icon = synchronise_icon(root)
    app.review_icons = [sync_icon]
    app.dashboard.sync_button.configure(image=sync_icon, compound="left")
    for button, icon_name in (
        (app.dashboard.manual_entry_button, "history"),
        (app.dashboard.statistics_button, "statistics"),
        (app.dashboard.import_csv_button, "history"),
        (app.dashboard.refresh_button, "sessions"),
        (app.dashboard.report_button, "history"),
        (app.dashboard.assessment_button, "dashboard"),
        (app.dashboard.monitoring_protocol_button, "assistant"),
    ):
        icon = display.create_navigation_icon(root, icon_name, APPROVED_ICON)
        app.review_icons.append(icon)
        button.configure(image=icon, compound="left")
    app.dashboard.refresh()
    return app


def main():
    with tempfile.TemporaryDirectory(prefix="mea-tabula-design-review-") as folder:
        root = tk.Tk()
        root.withdraw()
        set_application_icon(root)
        create_review_app(root, Path(folder))
        root.deiconify()
        root.mainloop()


if __name__ == "__main__":
    main()
