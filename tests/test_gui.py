"""Optional desktop smoke test: requires Tkinter and an available display."""

import importlib.util
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch


HAS_TK = importlib.util.find_spec("tkinter") is not None
HAS_DISPLAY = os.name == "nt" or bool(os.environ.get("DISPLAY"))


@unittest.skipUnless(HAS_TK and HAS_DISPLAY, "Tkinter / desktop display unavailable")
class GuiTests(unittest.TestCase):
    def test_manual_hook_overlay_language_history_and_pause(self):
        from vntranslator.app import Application

        def fake_api(_url, payload, _headers):
            target = "Vietnamese" in payload["messages"][0]["content"]
            return {"choices": [{"message": {"content": "Chào buổi sáng." if target else "Good morning."}}]}

        with patch("vntranslator.app.load_preferences", return_value={}), patch("vntranslator.core.Translator._post", side_effect=fake_api):
            app = Application()
            try:
                def wait_for(predicate):
                    deadline = time.monotonic() + 3
                    while time.monotonic() < deadline:
                        app.update()
                        if predicate():
                            return
                        time.sleep(0.01)
                    self.fail("GUI did not reach expected state")

                app.insert_sample()
                app.translate_manual()
                wait_for(lambda: len(app.history) == 1)
                self.assertIn("Chào buổi sáng.", app.output.get("1.0", "end"))
                app.show_overlay()
                app.update()
                self.assertIn("Chào buổi sáng.", app.overlay.text.get("1.0", "end"))

                screenshot = os.environ.get("VN_GUI_SCREENSHOT")
                if screenshot:
                    from PIL import ImageGrab
                    app.overlay.withdraw()
                    app.update()
                    ImageGrab.grab(xdisplay=os.environ.get("DISPLAY")).save(screenshot)

                app.language.set("English")
                app.change_language()
                app.translate_manual()
                wait_for(lambda: len(app.history) == 2)
                self.assertIn("Good morning.", app.overlay.text.get("1.0", "end"))
                self.assertEqual(app.history[-1]["target"], "en")

                app.clipboard_clear()
                app.clipboard_append("元の内容")
                app.delay.set("150")
                app.toggle_listening()
                app.clipboard_clear()
                app.clipboard_append("おはようございます。")
                wait_for(lambda: len(app.history) == 3)
                self.assertIn("おはようございます。", app.source.get("1.0", "end"))
                app.toggle_listening()
                self.assertFalse(app.listening)

                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "history.json"
                    with patch("vntranslator.app.filedialog.asksaveasfilename", return_value=str(path)):
                        app.export_history()
                    self.assertEqual(len(json.loads(path.read_text(encoding="utf-8"))), 3)
                app.clear_history()
                self.assertEqual(app.history, [])
            finally:
                app.close()


if __name__ == "__main__":
    unittest.main()
