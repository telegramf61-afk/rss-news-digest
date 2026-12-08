import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from digest import headlines, key

HERE = Path(__file__).resolve().parent

class DigestTests(unittest.TestCase):
    def test_title_normalisation(self):
        self.assertEqual(key("خبر تازه!"), key("خبر تازه"))
        self.assertEqual(key("يك خبر"), key("یک خبر"))

    def test_example_through_cli(self):
        result = subprocess.run(
            [sys.executable, str(HERE / "digest.py"), "--lang", "ckb", str(HERE / "sample.xml")],
            capture_output=True, check=True,
            env=dict(__import__("os").environ, PYTHONIOENCODING="utf-8"),
        )
        out = result.stdout.decode("utf-8")
        self.assertTrue(out.startswith("پوختەی هەواڵەکان"))
        self.assertEqual(out.count("• "), 2)
        self.assertIn("https://example.com/one", out)
        self.assertNotIn("/repost", out)

    def test_atom_and_unusable_link(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "atom.xml"
            path.write_text(
                '<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>Item</title>'
                '<link href="javascript:bad"/><link href="https://example.com/atom"/>'
                '</entry></feed>', encoding="utf-8"
            )
            self.assertEqual(list(headlines([path])), [("Item", "https://example.com/atom")])

    def test_reject_dtd(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bad.xml"
            path.write_text("<!DOCTYPE rss><rss/>", encoding="utf-8")
            with self.assertRaises(ValueError):
                list(headlines([path]))

if __name__ == "__main__":
    unittest.main()
