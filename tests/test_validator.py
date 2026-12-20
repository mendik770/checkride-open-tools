import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import validate_questions as vq

def samples():
    return json.loads((ROOT / "examples/sample-questions.json").read_text())["questions"]

def run_cli(questions):
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump({"questions": questions}, f); path = f.name
    try:
        return subprocess.run([sys.executable, str(ROOT/"tools/validate_questions.py"), path],
                              capture_output=True, text=True)
    finally:
        os.unlink(path)

class TestValidator(unittest.TestCase):
    def test_samples_pass_cli(self):
        r = subprocess.run([sys.executable, str(ROOT/"tools/validate_questions.py"),
                            str(ROOT/"examples/sample-questions.json")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("3 PASS / 0 FAIL", r.stdout)

    def test_length_bias_gate(self):
        q = samples()[0]
        q["options"] = ["Lift equals weight exactly in straight level unaccelerated flight always",
                        "Lift is bigger", "Weight is bigger"]
        q["correct"] = 0
        r = run_cli([q])
        self.assertEqual(r.returncode, 1)
        self.assertIn("length", r.stdout.lower())

    def test_cancelled_citation_rejected(self):
        q = samples()[0]
        q["source"] = dict(q["source"], book="AWH", edition="AC 00-45H")
        fails, _ = vq.citation_issues(q)
        self.assertTrue(fails)

    def test_all_of_the_above_rejected(self):
        q = samples()[0]
        q["options"] = ["Lift equals weight", "Thrust equals drag", "All of the above"]
        r = run_cli([q])
        self.assertEqual(r.returncode, 1)

    def test_missing_citation_rejected(self):
        q = samples()[0]
        q["source"] = dict(q["source"], quote="")
        fails, _ = vq.citation_issues(q)
        self.assertTrue(fails)

if __name__ == "__main__":
    unittest.main()
