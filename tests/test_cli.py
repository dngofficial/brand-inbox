import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from app.cli import make_answers
from scripts.generate_fixtures import generate


class CliTests(unittest.TestCase):
    def test_generated_multiple_creators(self):
        data, labels = generate(42)
        results = make_answers(data)["answers"]
        self.assertEqual(len(results), len(labels["labels"]))
        self.assertEqual(len({a["creator_id"] for a in results}), 3)
        self.assertEqual([a["rank"] for a in results], list(range(1, len(results)+1)))
        for a in results:
            self.assertIsNone(a["confidence"])
            self.assertIn("budget", a["deal_terms"])
            self.assertIn("body", a["drafted_reply"])
            self.assertTrue(a["needs_review"])

    def test_unknown_creator(self):
        data, _ = generate(42)
        data["threads"][0]["creator_id"] = "unknown"
        with self.assertRaises(ValueError):
            make_answers(data)

    def test_cli_json_and_failure(self):
        data, _ = generate(42)
        with tempfile.TemporaryDirectory() as td:
            inp, out = Path(td)/"input.json", Path(td)/"answers.json"
            inp.write_text(json.dumps(data))
            cmd = [sys.executable, "-m", "app.cli", "--input", str(inp), "--output", str(out)]
            subprocess.run(cmd, check=True, capture_output=True, env={**os.environ, "ADAPTION_API_KEY": "", "INBOX_PROVIDER": "fixture"})
            self.assertEqual(json.loads(out.read_text(encoding="utf-8"))["schema_version"], "1.0")
            old = out.read_bytes()
            result = subprocess.run(cmd + ["--provider", "adaption"], capture_output=True, env={**os.environ, "ADAPTION_API_KEY": "", "INBOX_PROVIDER": "fixture"})
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(old, out.read_bytes())


if __name__ == "__main__":
    unittest.main()
