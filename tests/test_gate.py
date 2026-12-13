"""仅验证流程。临时测试文档不代表题面质量或真实素材。"""
import contextlib
import io
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools import gate, new_mv


def write(path, s):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(s, encoding="utf-8")


def replace(path, old, new):
    s = gate.contents(path)
    assert old in s
    write(path, s.replace(old, new, 1))


class Order(unittest.TestCase):
    def setUp(self):
        base = TemporaryDirectory()
        self.addCleanup(base.cleanup)
        with patch.object(new_mv, "ROOT", Path(base.name)):
            self.main = new_mv.create_project("演习曲", ["起", "止"])
        self.root = self.main.parents[1]
        self.review = self.root / "审核/审核记录.md"
        self.music = self.root / "题面/素材/音乐/校时.csv"
        self.shot = self.main.with_suffix("") / "分镜_A_起.md"
        self.preview = self.root / "审核/预演/预演.html"
        self.marker = self.root / "marker"
        self.command = ["run", sys.executable, "-c",
                        "import pathlib,sys;pathlib.Path(sys.argv[1]).touch()", str(self.marker)]

    def invoke(self, *args, ok=True):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = gate.main([str(self.root), *args])
        self.assertEqual(code == 0, ok, out.getvalue())
        return out.getvalue()

    def fixture(self):
        # 通过模板生成可测试的文档结构。仅写入临时目录。
        for path in self.root.rglob("*.md"):
            s = gate.contents(path)
            if path == self.review:
                s = re.sub(r"(?m)^素材核对.*$", "素材核对　冻结前未生成或采用新美术素材。委托未指定图片。", s)
                s = s.replace("方式〔自审 / 独立复核〕", "方式自审").replace("结论〔退回 / 待补证 / 通过〕", "结论通过")
                s = s.replace("|  |  |  | 证据不足 |  |", "| 原题 | 位置 | 反例 | 达标 | Q01 |")
                s = s.replace("未复测", "复测通过")
            write(path, re.sub("〔[^〕]*〕", "测试值", s))
        write(self.music, "test")
        write(self.preview, "<html>test</html>")

    def through(self, n):
        for step in ("1", "2", "3", "4", "freeze")[:n]:
            self.invoke(step)

    def test_blank(self):
        self.invoke("1", ok=False)
        self.invoke(*self.command, ok=False)
        self.assertFalse(self.marker.exists())

    def test_cannot_skip(self):
        self.fixture()
        for step in ("2", "3", "4", "freeze", "verify"):
            self.assertIn("尚未签收 1", self.invoke(step, ok=False))
        self.invoke("1")
        self.assertIn("尚未签收 2", self.invoke("3", ok=False))

    def test_provenance_and_music_lock(self):
        self.fixture()
        self.music.unlink()
        self.invoke("1", ok=False)
        write(self.music, "ok")
        self.invoke("1")
        replace(self.main, "3.2　实测", "3.2　修订实测")
        self.assertIn("音乐拆解", self.invoke("2", ok=False))

    def test_art_before_freeze_blocked(self):
        self.fixture()
        self.through(2)
        for directory in ("题面", "制作", "交付", "临时"):
            path = self.root / directory / "试作.png"
            write(path, "mock")
            self.assertIn("隔离", self.invoke("3", ok=False))
            path.unlink()

    def test_input_needs_record(self):
        self.fixture()
        path = self.root / "题面/指定输入/参照.jpg"
        write(path, "mock")
        self.invoke("1", ok=False)
        write(path.parent / "登记.md", "委托指定 来源客户 限制仅本片 参照.jpg")
        self.invoke("1")
        write(path, "changed")
        self.invoke("2", ok=False)

    def test_unchecked_art_statement(self):
        self.fixture()
        self.through(2)
        replace(self.review, "冻结前未生成或采用新美术素材", "〔冻结前未生成或采用新美术素材〕")
        self.assertIn("素材核对", self.invoke("3", ok=False))

    def test_each_verdict(self):
        self.fixture()
        for reason in ("证据不足", "低于", "待核", ""):
            original = gate.contents(self.review)
            replace(self.review, "| 达标 |", f"| {reason} |")
            self.invoke("1", ok=False)
            write(self.review, original)
        replace(self.review, "| 原题 |", "|  |")
        self.invoke("1", ok=False)

    def test_missing_heading_and_link(self):
        self.fixture()
        self.through(3)
        original = gate.contents(self.main)
        replace(self.main, "## 6　", "## 66　")
        self.invoke("4", ok=False)
        write(self.main, original + "\n[坏链](lost.md)")
        self.invoke("4", ok=False)

    def test_shots_and_preview(self):
        self.fixture()
        self.through(3)
        original = gate.contents(self.shot)
        for bad in (original + original, original.replace("A1　", "B1　"),
                    original.replace("**排版**", "**歌词**"),
                    original.replace("**入场状态**", "**退场状态**")):
            write(self.shot, bad)
            self.invoke("4", ok=False)
        write(self.shot, original)
        self.preview.unlink()
        self.assertIn("预演", self.invoke("4", ok=False))

    def test_whole_review(self):
        self.fixture()
        self.through(4)
        original = gate.contents(self.review)
        for bad in (original.replace("复测通过", "未复测"),
                    original.replace("整1　目录", "整2　目录"),
                    original.replace("结论通过", "结论待核"),
                    original.replace("| B　止 |", "| A　起 |"),
                    original.replace("| Q01 | 测试值", "| Q01 | ")):
            write(self.review, bad)
            self.invoke("freeze", ok=False)

    def test_run_and_resign(self):
        self.fixture()
        self.through(4)
        self.invoke(*self.command, ok=False)
        self.assertFalse(self.marker.exists())
        self.invoke("freeze")
        self.invoke("verify")
        self.invoke(*self.command)
        self.assertTrue(self.marker.exists())
        self.marker.unlink()
        write(self.root / "制作/后期.png", "mock")
        self.invoke("verify")
        self.invoke("1")
        self.invoke("verify")
        replace(self.main, "全片构思", "全片构思修订")
        self.assertIn("导演构思", self.invoke(*self.command, ok=False))
        self.assertFalse(self.marker.exists())
        self.invoke("2")
        self.assertIn("美术设定", self.invoke("verify", ok=False))
        self.invoke("3")
        self.invoke("4")
        self.invoke("freeze")
        self.invoke("verify")
        self.assertTrue(list((self.root / "审核/签收/历史").glob("*.json")))
        write(self.preview, "altered")
        self.invoke("verify", ok=False)

    def test_changed_audit_after_freeze(self):
        self.fixture()
        self.through(5)
        replace(self.review, "原题", "新依据")
        self.invoke("verify", ok=False)


if __name__ == "__main__":
    unittest.main()
