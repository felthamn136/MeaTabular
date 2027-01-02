import tempfile
import tkinter as tk
import unittest
from pathlib import Path
from tkinter import font, ttk
from unittest.mock import patch

from PIL import ImageChops, ImageColor, ImageTk

from bp_app import display
from bp_app.palette import APPROVED_ICON
from bp_app.storage import load_archive
from tools.dashboard_style_preview import BACKGROUND, BLUE, PALETTE, ReviewDashboard, create_review_app, seed_example_data


class DashboardStylePreviewTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = tk.Tk()
        self.root.withdraw()
        self.addCleanup(self.root.destroy)
        self.app = create_review_app(self.root, Path(self.folder.name))
        self.root.geometry("1152x768")
        self.root.deiconify()
        self.root.update()

    def test_preview_uses_isolated_example_data_and_disables_devices(self):
        self.assertIsInstance(self.app.dashboard, ReviewDashboard)
        self.assertEqual(len(load_archive(self.app.database)), 32)
        self.assertEqual(self.app.dashboard.chart_data.reading_count, 28)
        self.assertEqual(self.app.tabs.tab(self.app.device_tab, "state"), "disabled")
        self.assertNotIn("disabled", self.app.dashboard.sync_button.state())
        self.assertTrue(self.app.dashboard.sync_button.cget("image"))
        background = ImageTk.getimage(self.root._review_style_images["primary"]).convert("RGB")
        self.assertTrue(all(
            abs(actual - expected) <= 2
            for actual, expected in zip(background.getpixel((0, 0)), ImageColor.getrgb(BACKGROUND))
        ))
        self.assertEqual(background.getpixel((8, 8)), ImageColor.getrgb(BLUE))
        with patch.object(display.messagebox, "showinfo") as info, patch.object(self.app, "open_sync") as sync:
            self.app.dashboard.sync_button.invoke()
        info.assert_called_once()
        self.assertIn("No monitor will be contacted", info.call_args.args[1])
        sync.assert_not_called()
        self.assertFalse(hasattr(self.app.settings, "dark_mode_button"))
        self.assertIn("sample data", self.root.title())
        self.assertTrue(self.app.dashboard.chart.find_withtag("target-line"))
        item = self.app.dashboard.chart.find_withtag("systolic-series")[0]
        self.assertEqual(self.app.dashboard.chart.itemcget(item, "fill"), PALETTE[0])

    def test_filters_and_reference_lines_work(self):
        dashboard = self.app.dashboard
        dashboard.period.set("24 Hrs")
        dashboard.period.event_generate("<<ComboboxSelected>>")
        self.root.update()
        self.assertEqual(dashboard.chart_data.reading_count, 4)
        dashboard.target_checkbox.invoke()
        self.root.update()
        self.assertFalse(dashboard.chart.find_withtag("target-line"))
        dashboard.daily_average_checkbox.invoke()
        self.root.update()
        self.assertTrue(dashboard.chart.find_withtag("raw-point"))

    def test_assistant_action_uses_its_own_icon(self):
        expected = display.create_navigation_icon(self.root, "assistant", APPROVED_ICON)
        actual = self.app.review_icons[-1]
        self.assertIsNone(ImageChops.difference(ImageTk.getimage(actual), ImageTk.getimage(expected)).getbbox())

    def test_notebook_edge_matches_background_and_tabs_work(self):
        style = ttk.Style(self.root)
        for option in ("bordercolor", "lightcolor", "darkcolor"):
            self.assertEqual(style.lookup("App.TNotebook", option), BACKGROUND)
        self.app.tabs.select(self.app.statistics)
        self.root.update()
        self.assertEqual(self.app.tabs.select(), str(self.app.statistics))
        self.app.tabs.select(self.app.dashboard)
        self.root.update()
        self.assertEqual(self.app.tabs.select(), str(self.app.dashboard))

    def test_preview_fits_supported_window_sizes_and_preserves_chart_accessibility(self):
        dashboard = self.app.dashboard
        buttons = (dashboard.sync_button, dashboard.manual_entry_button, dashboard.statistics_button,
                   dashboard.import_csv_button,
                   dashboard.refresh_button, dashboard.report_button, dashboard.assessment_button,
                   dashboard.monitoring_protocol_button)
        compact_height = max(font.nametofont("TkDefaultFont").metrics("linespace"), 18) + 12
        dashboard.accessibility_choice.set("Protanopia")
        dashboard.change_accessibility(None)
        for geometry in ("1024x680", "1280x720"):
            with self.subTest(geometry=geometry):
                self.root.geometry(geometry)
                self.root.update()
                self.assertGreaterEqual(dashboard.chart.winfo_height(), 200)
                self.assertTrue(dashboard.chart.find_withtag("chart-axis"))
                for button in buttons:
                    self.assertTrue(button.winfo_ismapped())
                    self.assertGreaterEqual(button.winfo_width(), button.winfo_reqwidth())
                    self.assertLessEqual(button.winfo_height(), compact_height)
                if geometry == "1280x720":
                    self.assertEqual(len({button.winfo_y() for button in buttons}), 1)
                item = dashboard.chart.find_withtag("systolic-series")[0]
                self.assertEqual(dashboard.chart.itemcget(item, "fill"), "#D55E00")

    def test_existing_database_is_not_overwritten(self):
        original = self.app.database.read_bytes()
        with self.assertRaises(FileExistsError):
            seed_example_data(self.app.database)
        self.assertEqual(self.app.database.read_bytes(), original)


if __name__ == "__main__":
    unittest.main()
