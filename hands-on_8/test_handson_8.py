import os, unittest
from unittest.mock import patch, MagicMock
import requests
import handson_8 as bot

os.environ.setdefault("OLLAMA_API_KEY", "dummy")
os.environ.setdefault("OLLAMA_MODEL", "dummy-model")

def ok(content="jawaban"):
    r = MagicMock()
    r.status_code = 200
    r.headers = {}
    r.json.return_value = {"message": {"content": content}}
    return r

def status(code, headers=None):
    r = MagicMock()
    r.status_code = code
    r.headers = headers or {}
    r.json.return_value = {}
    return r

MSGS = [{"role": "user", "content": "halo"}]

class TestRetry(unittest.TestCase):
    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_read_timeout_then_ok(self, mp, _):
        mp.side_effect = [requests.exceptions.ReadTimeout(), ok()]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(err)
        self.assertEqual(mp.call_count, 2)
        p1 = mp.call_args_list[0].kwargs["json"]["messages"]
        p2 = mp.call_args_list[1].kwargs["json"]["messages"]
        self.assertEqual(p1, p2)

    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_429_retry_after_2(self, mp, _):
        mp.side_effect = [status(429, {"Retry-After": "2"}), ok()]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(err)
        self.assertEqual(mp.call_count, 2)
        waited = [c.args[0] for c in bot.time.sleep.call_args_list]
        self.assertTrue(any(w >= 2 for w in waited))

    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_500_twice(self, mp, _):
        mp.side_effect = [status(500), status(500)]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(data)
        self.assertIsNotNone(err)
        self.assertEqual(mp.call_count, 2)

    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_401(self, mp, _):
        mp.side_effect = [status(401)]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(data)
        self.assertIn("401", err)
        self.assertEqual(mp.call_count, 1)

    @patch("handson_8.time.sleep", return_value=None)
    @patch("handson_8.requests.post")
    def test_200_empty_message(self, mp, _):
        r = MagicMock(); r.status_code = 200; r.headers = {}
        r.json.return_value = {"message": {}}
        mp.side_effect = [r]
        data, err = bot.send_chat(MSGS, bot.INFERENCE_OPTIONS)
        self.assertIsNone(data)
        self.assertIsNotNone(err)
        self.assertEqual(mp.call_count, 1)

if __name__ == "__main__":
    unittest.main()