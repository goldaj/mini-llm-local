from tempfile import TemporaryDirectory
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

PIN = "e5041c177f31f4f46d03eabd664e2c9ba9bf826f"
ROOT = Path(__file__).resolve().parents[1]
TOOLKIT = os.environ.get("AGENT_TOOLKIT_DIR")


def blob(path):
    return subprocess.check_output(
        ["git", "--no-replace-objects", "-C", TOOLKIT, "cat-file", "blob", PIN + ":" + path],
        env={**os.environ, "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1"},
    )


def entry(capability, path):
    catalog = json.loads(blob("catalog/capabilities.json"))
    if not any(item["id"] == capability and item["status"] == "available"
               and path in item["entrypoints"] for item in catalog["capabilities"]):
        raise ValueError(f"Missing pinned entry: {capability}")
    return blob(path)


class JavascriptParity(unittest.TestCase):
    def test_mobile(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            shared = root / "check.py"
            shared.write_bytes(entry("mobile-pwa-embedded-js-qa", "tools/mobile-qa/android/embedded_js_check.py"))
            native = root / "tests/check_mobile_js_syntax.py"
            native.parent.mkdir()
            native.write_bytes((ROOT / "tests" / native.name).read_bytes())
            source = root / "mobile/app.py"
            source.parent.mkdir()
            valid = b'INDEX = "<script>let n = 0;</script>"\nSERVICE_WORKER = "self.skipWaiting()"\n'
            for label, content, expected in (
                ("current", (ROOT / "mobile/app.py").read_bytes(), (True, True)),
                ("neutral", valid, (True, True)),
                ("bad inline", valid.replace(b"let n", b"let !"), (False, False)),
                ("bad worker", valid.replace(b"()", b"("), (False, False)),
                ("missing worker", valid.replace(b"SERVICE_WORKER", b"UNKNOWN"), (False, False)),
                ("second script", valid.replace(b"</script>", b"</script><script></script>"), (False, False)),
                ("missing end", valid.replace(b"</script>", b""), (True, False)),
            ):
                with self.subTest(case=label):
                    source.write_bytes(content)
                    results = tuple(
                        subprocess.run([sys.executable, "-B", "-I", *args], cwd=root,
                                       capture_output=True, timeout=60).returncode == 0
                        for args in ([native], [shared, source])
                    )
                    self.assertEqual(results, expected)


if __name__ == "__main__":
    if not TOOLKIT:
        sys.exit("Set AGENT_TOOLKIT_DIR to a trusted local clone")
    unittest.main(verbosity=2)
