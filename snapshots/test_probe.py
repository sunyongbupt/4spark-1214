import importlib.util
import io
import json
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.dont_write_bytecode = True
probe_path = pathlib.Path(__file__).resolve().parents[1] / "scripts/public_probe.py"
spec = importlib.util.spec_from_file_location("public_probe", probe_path)
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class ProbeTests(unittest.TestCase):
    def test_url(self):
        self.assertEqual(probe.make_url("http://example.test:8890/?q=1", "/api/stats"), "http://example.test:8890/api/stats")
        for bad in ("file:///tmp", "ftp://x", "http://x/y?secret", "http://user@x", "#fragment"):
            with self.subTest(url=bad), self.assertRaises(ValueError):
                probe.make_url(bad, "/")
    def test_only_get(self):
        seen = []
        class F(io.BytesIO):
            status = 200
            def __enter__(self):
                return self
            def __exit__(self, *extra):
                return False
        with patch.object(probe.urllib.request, "urlopen", lambda req, timeout: seen.append(req) or F(b"{}")):
            self.assertEqual(probe.read_public("http://example.test", "/api/stats", 1)["status"], 200)
        self.assertEqual([x.get_method() for x in seen], ["GET"])
    def test_allow_list(self):
        d = probe.summarize({"status": 200, "json": {"secret": "1", "engine": {"healthy": True, "unexpected": "2"},
                            "nodes": [{"host": "a", "auth": "3", "containers": ["svc|Up 1 hour (healthy)", "private-token"]}]}})
        self.assertEqual(d["json"]["engine"], {"healthy": True, "running": None, "queued": None, "token_usage": None, "gen_throughput": None,
                                                "cache_hit_rate": None, "model": None, "max_total_tokens": None, "output_tps": None,
                                                "output_window_s": None, "window_s": None})
        self.assertEqual(d["json"]["nodes"][0]["containers"], ["svc|Up 1 hour (healthy)"])
        self.assertNotIn("private-token", json.dumps(d))
    def test_never_removes_output(self):
        f = pathlib.Path(__file__).resolve()
        orig = f.read_bytes()
        with patch.object(probe, "read_public") as r:
            with patch.object(probe, "make_url") as m:
                m.return_value = "http://example.test/"
                with self.assertRaises(SystemExit) as e:
                    probe.main(["--output", str(f)])
                self.assertEqual(e.exception.code, 2)
                r.assert_not_called()
        self.assertEqual(f.read_bytes(), orig)
    def test_unavailable(self):
        with patch.object(probe.urllib.request, "urlopen", side_effect=probe.urllib.error.URLError("offline")):
            self.assertEqual(probe.read_public("http://example.test", "/", 1)["status"], None)
        with tempfile.TemporaryDirectory() as d, patch.object(probe, "make_url", return_value="http://x"), patch.object(probe, "read_public", return_value={"status": None}), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(probe.main(["--output", d + "/missing.json"]), 2)


if __name__ == "__main__":
    unittest.main()
