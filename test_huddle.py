"""Runs huddle.py against a local fake OpenRouter. No network, no keys, no cost."""
import json, os, shutil, subprocess, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
IDS = [m["id"] for m in json.loads((HERE / "models.json").read_text(encoding="utf-8"))["models"].values()]


class Fake(BaseHTTPRequestHandler):
    posts = 0

    def log_message(self, *args):
        pass

    def reply(self, code, body):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def do_GET(self):
        self.reply(200, {"data": [{"id": i, "pricing": {"prompt": "0.000001", "completion": "0.000002"}} for i in IDS]})

    def do_POST(self):
        Fake.posts += 1
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "grok" in body["model"]:
            return self.reply(402, {"error": "no credits for test-key"})
        self.reply(200, {"model": body["model"], "usage": {"cost": 0.001},
                         "choices": [{"message": {"content": "answer"}, "finish_reason": "stop"}]})


class HuddleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.tmp = Path(tempfile.mkdtemp())
        cls.env = {**os.environ, "OPENROUTER_API_KEY": "test-key", "HOME": str(cls.tmp), "USERPROFILE": str(cls.tmp),
                   "HUDDLE_OPENROUTER_URL": f"http://127.0.0.1:{cls.server.server_port}"}

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def call(self, *args):
        p = subprocess.run([sys.executable, str(HERE / "huddle.py"), "run", *args],
                           capture_output=True, encoding="utf-8", env=self.env)
        return json.loads(p.stdout)

    def write(self, name, text):
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return str(path)

    def refused(self, *args):
        before = Fake.posts
        out = self.call(*args)
        self.assertFalse(out["ok"])
        self.assertEqual(Fake.posts, before, "something was sent")
        return out["error"]

    def test_two_rounds_with_one_failure(self):
        one = self.call("--models", "qwen,deepseek,grok", "--brief", self.write("q.md", "question"))
        self.assertTrue(one["ok"])
        self.assertEqual((one["asked"], one["answered"]), (3, 2))
        self.assertNotIn("test-key", one["results"]["grok"]["error"])
        two = self.call("--dir", one["dir"])
        self.assertEqual((two["round"], two["asked"], two["answered"]), (2, 2, 2))
        brief = (Path(one["dir"]) / "r2-qwen" / "brief.md").read_text(encoding="utf-8")
        self.assertIn('<answer from="', brief)
        self.assertNotIn("deepseek", brief.lower())

    def test_refusals_send_nothing(self):
        q = self.write("q2.md", "question")
        self.assertIn("limit", self.refused("--models", "qwen,glm", "--brief", q, "--max-usd", "0.001"))
        self.assertIn("pick 2 to", self.refused("--models", "qwen", "--brief", q))
        self.assertIn("unknown", self.refused("--models", "qwen,nope", "--brief", q))
        self.assertIn("secrets file", self.refused("--models", "qwen,glm", "--brief", q, "--file", self.write(".env", "A=1")))
        fake = self.write("s.md", "AKIA" + "A" * 16)
        self.assertIn("key or password", self.refused("--models", "qwen,glm", "--brief", fake))


if __name__ == "__main__":
    unittest.main()
