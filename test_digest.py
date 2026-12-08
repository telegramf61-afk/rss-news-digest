import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

from digest import clean_url, entries, headlines, key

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

    def run_cli(self, *arguments):
        import os
        return subprocess.run(
            [sys.executable, str(HERE / "digest.py"), *map(str, arguments)],
            capture_output=True,
            env=dict(os.environ, PYTHONIOENCODING="utf-8"),
        )

    def test_cleanup_preserves_nontracking_params_and_fragment(self):
        self.assertEqual(
            clean_url("https://EXAMPLE.com/a?id=2&UTM_source=x&fbclid=abc&filter=a%2Bb#story"),
            "https://EXAMPLE.com/a?id=2&filter=a%2Bb#story",
        )
        for url in ("file:///tmp/x", "https://user@example.com/a", "https://example.com:bad/a"):
            self.assertIsNone(clean_url(url))

    def test_deduplicate_tracking_variants_with_different_titles(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "atom.xml"
            path.write_text(
                '<feed xmlns="http://www.w3.org/2005/Atom"><title>Source A</title>'
                '<entry><title>First</title><link href="https://Example.com:443/a?utm_campaign=x"/></entry>'
                '<entry><title>Second</title><link href="https://example.com/a?fbclid=x"/></entry>'
                '<entry><title>Distinct</title><link href="https://example.com/a?id=2"/></entry>'
                '</feed>', encoding="utf-8"
            )
            out = list(entries([path]))
            self.assertEqual([e.title for e in out], ["First", "Distinct"])
            self.assertEqual(out[0].source, "Source A")

    def test_json_newest_limit_and_normalised_date(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "dated.xml"
            path.write_text(
                '<rss><channel><title>Feed</title>'
                '<item><title>Old</title><link>https://example.com/x</link><pubDate>Tue, 01 Dec 2026 22:00:00 +0300</pubDate></item>'
                '<item><title>New</title><link>https://example.com/y</link><pubDate>Wed, 02 Dec 2026 02:00:00 +0300</pubDate></item>'
                '<item><title>Undated</title><link>https://example.com/z</link></item>'
                '</channel></rss>', encoding="utf-8"
            )
            result = self.run_cli("--format", "json", "--newest", "--limit", 1, path)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = json.loads(result.stdout)
            self.assertEqual(result, [
                {"title": "New", "url": "https://example.com/y", "source": "Feed",
                 "published": "2026-12-01T23:00:00.000000+00:00"}
            ])

    def test_invalid_feed_reports_error_or_can_be_skipped(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "broken.xml"
            path.write_text("<bad", encoding="utf-8")
            self.assertEqual(self.run_cli(path, HERE / "sample.xml").returncode, 2)
            result = self.run_cli("--skip-invalid", "--show-source", path, HERE / "sample.xml")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn(b"Warning:", result.stderr)
            self.assertIn(b"(Example News)", result.stdout)
            self.assertEqual(self.run_cli("--skip-invalid", path).returncode, 2)

    def test_limit_rejects_zero(self):
        self.assertEqual(self.run_cli("--limit", 0, HERE / "sample.xml").returncode, 2)

if __name__ == "__main__":
    unittest.main()
