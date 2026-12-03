import io
import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from vntranslator.core import (ClipboardBuffer, PROVIDERS, Settings, Translator,
                               TranslationError, TranslationWorker, clean_text, contains_japanese)
from vntranslator.storage import load_preferences, save_preferences


class ClipboardTests(unittest.TestCase):
    def test_startup_ignored_and_typewriter_debounced(self):
        buffer = ClipboardBuffer("既存の内容", delay=0.5)
        self.assertIsNone(buffer.observe("既存の内容", 1))
        self.assertIsNone(buffer.observe("こ", 2))
        self.assertIsNone(buffer.observe("こんにちは", 2.3))
        self.assertIsNone(buffer.observe("こんにちは", 2.7))
        self.assertEqual(buffer.observe("こんにちは", 2.9), "こんにちは")
        self.assertIsNone(buffer.observe("こんにちは", 4))

    def test_filter_duplicates_and_new_dialogue(self):
        buffer = ClipboardBuffer(delay=0)
        self.assertIsNone(buffer.observe("private English clipboard", 0))
        self.assertEqual(buffer.observe("はい", 1), "はい")
        self.assertIsNone(buffer.observe(" はい ", 2))
        self.assertEqual(buffer.observe("いいえ", 3), "いいえ")
        self.assertEqual(buffer.observe("はい", 4), "はい")
        self.assertEqual(buffer.observe("English name", 5, japanese_only=False), "English name")

    def test_cleanup_does_not_destroy_repetition(self):
        self.assertEqual(clean_text("\x00 いいえ\r\nああ！\t \x01"), "いいえ\nああ！")
        self.assertTrue(contains_japanese("ｺﾝﾆﾁﾊ"))
        self.assertTrue(contains_japanese("学校"))
        self.assertFalse(contains_japanese("Hello 123"))


class TranslationTests(unittest.TestCase):
    def setUp(self):
        self.translator = Translator()

    @patch("vntranslator.core.urlopen")
    def test_ollama_payload_and_cache_separate_languages(self, open_url):
        def response(*_args, **_kwargs):
            return io.BytesIO(json.dumps({"choices": [{"message": {"content": " Xin chào "}}]}).encode())
        open_url.side_effect = response
        vi = Settings()
        self.assertEqual(self.translator.translate("こんにちは", vi), "Xin chào")
        self.assertEqual(self.translator.translate("こんにちは", vi), "Xin chào")
        self.assertEqual(open_url.call_count, 1)
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "http://localhost:11434/v1/chat/completions")
        payload = json.loads(request.data)
        self.assertIn("Vietnamese", payload["messages"][0]["content"])
        self.assertEqual(payload["messages"][1]["content"], "こんにちは")
        self.translator.translate("こんにちは", Settings(target="en"))
        self.assertEqual(open_url.call_count, 2)

    @patch("vntranslator.core.urlopen")
    def test_libre_payload(self, open_url):
        open_url.return_value = io.BytesIO(b'{"translatedText":"Hello"}')
        settings = Settings(provider=PROVIDERS[1], endpoint="https://example.test/", target="en", api_key="secret")
        self.assertEqual(self.translator.translate("こんにちは", settings), "Hello")
        request = open_url.call_args.args[0]
        self.assertEqual(request.full_url, "https://example.test/translate")
        self.assertEqual(json.loads(request.data), {"q": "こんにちは", "source": "ja", "target": "en", "format": "text", "api_key": "secret"})

    @patch("vntranslator.core.urlopen")
    def test_google_payload_and_entities(self, open_url):
        open_url.return_value = io.BytesIO(b'{"data":{"translations":[{"translatedText":"It&#39;s me"}]}}')
        self.assertEqual(self.translator.translate("私だ", Settings(provider=PROVIDERS[2], api_key="secret", target="en")), "It's me")
        request = open_url.call_args.args[0]
        self.assertNotIn("secret", request.full_url)
        self.assertEqual(request.get_header("X-goog-api-key"), "secret")

    @patch("vntranslator.core.urlopen")
    def test_http_errors_hide_secrets(self, open_url):
        open_url.side_effect = HTTPError("https://example.test?key=secret", 429, "secret", {}, None)
        with self.assertRaises(TranslationError) as error:
            self.translator.translate("こんにちは", Settings())
        self.assertIn("429", str(error.exception))
        self.assertNotIn("secret", str(error.exception))

    @patch("vntranslator.core.urlopen")
    def test_bad_and_empty_response(self, open_url):
        for response in (b'not JSON', b'{}', b'{"choices":[]}', b'{"choices":[{"message":{"content":null}}]}'):
            with self.subTest(response=response):
                open_url.return_value = io.BytesIO(response)
                with self.assertRaises(TranslationError):
                    self.translator.translate("こんにちは", Settings())

    @patch("vntranslator.core.urlopen", side_effect=URLError("secret"))
    def test_network_error(self, _open_url):
        with self.assertRaisesRegex(TranslationError, "Không kết nối"):
            self.translator.translate("こんにちは", Settings())

    def test_validation_before_network(self):
        for settings in (Settings(target="fr"), Settings(endpoint="http://remote.test/v1"),
                         Settings(endpoint="file:///tmp/key"), Settings(model=""),
                         Settings(provider=PROVIDERS[2]), Settings(endpoint="https://user:pass@example.test"),
                         Settings(endpoint="http://[broken"), Settings(endpoint="http://localhost:wrong")):
            with self.subTest(settings=settings), self.assertRaises(TranslationError):
                self.translator.translate("こんにちは", settings)
        for text in (" ", "あ" * 6001):
            with self.assertRaises(TranslationError):
                self.translator.translate(text, Settings())


class WorkerTests(unittest.TestCase):
    def test_only_latest_pending_and_stale_revision(self):
        started = threading.Event()
        release = threading.Event()
        calls = []

        class BlockingTranslator:
            def translate(self, text, _settings):
                calls.append(text)
                if text == "一":
                    started.set()
                    release.wait(3)
                return text + " translated"

        worker = TranslationWorker(BlockingTranslator())
        try:
            first = worker.submit("一", Settings())
            self.assertTrue(started.wait(2))
            worker.submit("二", Settings())
            last = worker.submit("三", Settings(target="en"))
            release.set()
            old = worker.results.get(timeout=2)
            new = worker.results.get(timeout=2)
            self.assertEqual(old[0].revision, first)
            self.assertNotEqual(old[0].revision, worker.revision)
            self.assertEqual(new[0].revision, last)
            self.assertEqual(calls, ["一", "三"])
            self.assertEqual(new[1], "三 translated")
            worker.invalidate()
            self.assertNotEqual(new[0].revision, worker.revision)
        finally:
            release.set()
            worker.close()
            worker.thread.join(2)

    def test_error_does_not_kill_worker(self):
        class FailingTranslator:
            def translate(self, text, _settings):
                if text == "一":
                    raise TranslationError("API offline")
                return "OK"

        worker = TranslationWorker(FailingTranslator())
        try:
            worker.submit("一", Settings())
            self.assertEqual(worker.results.get(timeout=2)[2], "API offline")
            worker.submit("二", Settings())
            self.assertEqual(worker.results.get(timeout=2)[1], "OK")
        finally:
            worker.close()
            worker.thread.join(2)


class StorageTests(unittest.TestCase):
    def test_key_is_never_saved_and_corrupt_config_is_tolerated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "settings.json"
            self.assertEqual(load_preferences(path), {})
            save_preferences(Settings(api_key="private-key"), "C:/Textractor.exe", path)
            self.assertNotIn("private-key", path.read_text())
            self.assertNotIn("api_key", load_preferences(path))
            self.assertEqual(load_preferences(path)["textractor"], "C:/Textractor.exe")
            path.write_text("broken")
            self.assertEqual(load_preferences(path), {})


if __name__ == "__main__":
    unittest.main()
