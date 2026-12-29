"""Offline checks. No credentials or outbound connections required."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

import run
from extractors.utils import save_dataset


class ExtractorTests(unittest.TestCase):
    def test_entrypoints(self):
        for step in run.PLAN["steps"]:
            path = run.ROOT / "extractors" / (step["name"] + ".py")
            compile(path.read_bytes(), str(path), "exec")
            self.assertTrue(any(step["outputs"].values()))

    def test_write_and_validate(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict("os.environ", {"DATASETS_DIR": tmp}):
            path = save_dataset(pd.DataFrame({"value": [3.5]}), "test.csv")
            self.assertTrue(run.has_data(path))
            self.assertEqual(pd.read_csv(path).value.tolist(), [3.5])
            path.write_text("value\n")
            self.assertFalse(run.has_data(path))
            with self.assertRaises(ValueError):
                save_dataset(pd.DataFrame(), "../escape.csv")

    def test_redaction(self):
        self.assertEqual(run.redact("secret=x+y url?key=example", ["x y"]),
                         "secret=[redacted] url?key=[redacted]")

    def test_load_source_modules_offline(self):
        """Import the actual pipeline with temporary outputs and networking disabled."""
        import os
        import subprocess
        import sys
        bootstrap = """
import json, os, runpy, socket, sys
from pathlib import Path
def forbid_network(*args, **kwargs):
    raise AssertionError('Network access at import time')
socket.socket.connect = forbid_network
socket.getaddrinfo = forbid_network
root = Path.cwd()
sys.path.insert(1, str(root / 'extractors'))
config = json.loads((root / 'source.json').read_text())
for step in config['steps']:
    for key in step['credentials']:
        os.environ[key] = 'offline-placeholder'
    runpy.run_path(str(root / 'extractors' / (step['name'] + '.py')), run_name='offline_check')
"""
        with tempfile.TemporaryDirectory() as tmp:
            env = {"PATH": os.environ["PATH"], "HOME": tmp, "DATASETS_DIR": tmp,
                   "ASSETS_DIR": tmp, "PYTHONDONTWRITEBYTECODE": "1"}
            result = subprocess.run([sys.executable, "-c", bootstrap], cwd=run.ROOT,
                                    env=env, capture_output=True, text=True, timeout=40)
            self.assertEqual(result.returncode, 0, result.stderr[-1200:])


if __name__ == "__main__":
    unittest.main()
