"""离线回看只用仓库内的观察，测试不依赖网络或影片。"""
import json
import tempfile
import unittest
from pathlib import Path

from tools import calibrate_mv as cm, replay_mv as page


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = cm.read(cm.DEFAULT)
        cls.notes = (page.ROOT / "乐段证据.md").read_text(encoding="utf-8-sig")
        cls.compare = (page.ROOT / "同类对照.md").read_text(encoding="utf-8-sig")
        cls.template = Path(page.__file__).with_suffix(".html").read_text(encoding="utf-8-sig")

    def test_all_chapters_cover_trials(self):
        data = page.parse_notes(self.plan, self.notes)
        pairs = page.parse_pairs(data, self.compare)
        self.assertEqual(len(data), 15)
        self.assertEqual(len(pairs), 8)
        self.assertEqual({cue[0] for row in pairs for cue in row["clips"]}, set(data))
        self.assertEqual(data["S6"]["fields"][2]["clips"][0][0], 36.5)
        self.assertEqual(data["N2"]["fields"][1]["clips"][1][:2], [166, 171])
        self.assertEqual(pairs[0]["clips"][1][:3], ["M2", 34.75, 40.75])
        self.assertTrue(all(len(row["clips"]) == 4 for row in pairs))

    def test_missing_duplicated_or_outside(self):
        for a, b in (("## A1", "## S1"), ("## Y2", "### Y2"), ("00:36.5", "09:01"),
                     ("**反例**", "**普通**"), ("02:42–02:47", "01:25–01:29"),
                     ("01:25–01:29.5", "01:25–01:20")):
            with self.subTest(before=a):
                with self.assertRaises(ValueError):
                    page.parse_notes(self.plan, self.notes.replace(a, b, 1))
        data = page.parse_notes(self.plan, self.notes)
        for a, b in (("02:23.9", "02:34"), ("| A1 | M2 |", "| M2 | M2 |"),
                     ("| A1 | M2 |", "| A1 | Q2 |"), ("03:04–03:10", "03:04")):
            with self.subTest(before=a):
                with self.assertRaises(ValueError):
                    page.parse_pairs(data, self.compare.replace(a, b, 1))

    def test_replay_is_local_and_does_not_overwrite(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            (folder / "MV").mkdir()
            fake = folder / "MV" / "M1.mp4"
            fake.write_bytes(b"test-only")
            statuses = page.build(folder, self.plan, self.notes, self.template)
            self.assertEqual(statuses["M1"], "版本不同")
            self.assertEqual(statuses["A1"], "缺片")
            self.assertEqual(fake.read_bytes(), b"test-only")
            html = (folder / "index.html").read_text(encoding="utf-8")
            self.assertNotIn("http", html.replace("http-equiv", ""))
            self.assertNotIn(str(folder), html)
            self.assertNotIn("/*__WORKS__*/", html)
            payload = html.split("const {films:tracks,links}=", 1)[1].split(";\n", 1)[0]
            obj = json.loads(payload)
            self.assertEqual(len(obj["films"]), 15)
            self.assertEqual(len(obj["links"]), 8)
            with self.assertRaises(FileExistsError):
                page.build(folder, self.plan, self.notes, self.template)
            with self.assertRaises(ValueError):
                page.build(folder, self.plan, self.notes, self.template, "../index.html")

    def test_embedded_notes_cannot_close_script(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)
            sample = self.notes.replace("低声", "</script><script>test()", 1)
            page.build(folder, self.plan, sample, self.template)
            html = (folder / "index.html").read_text(encoding="utf-8")
            self.assertIn("\\u003c/script>", html)
            self.assertEqual(html.count("</script>"), 1)


if __name__ == "__main__":
    unittest.main()
