"""C26 的统计只检验观察一致性，不代表艺术质量。"""
import hashlib
import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

from tools import calibrate_mv as cm


def sample():
    return {
        "schema": 1, "batch": "TEST", "scale": "2.0", "condition": "测试", "criteria": ["A5", "C6"],
        "scale_sha256": "c"*64,
        "films": {
            "A1": {"name": "片一", "group": "训练", "duration": 100, "source": "本地甲", "sha256": "a"*64},
            "M1": {"name": "片二", "group": "保留", "duration": 80, "source": "本地乙", "sha256": "b"*64},
        }
    }


def record(code, seat):
    return {
        "code": code, "regular": "00:08 开口前吸气", "hard": "00:41 飞字落下",
        "counter": "00:11 画面有遮挡", "returns": "00:12 与 01:01 视角不同",
        "limit": "仅在本地练习，" + seat, "peak": 50 if seat == "B" else None,
        "checks": {"A5": {"verdict": "通过", "evidence": "00:15 重看细节"},
                   "C6": {"verdict": "待核" if seat == "B" else "未过", "evidence": "00:41 只有闪光"}}
    }


class Statistics(unittest.TestCase):
    def test_margins_and_asymmetry(self):
        data = ["++"]*4 + ["+-"] + ["-+"]*3 + ["--"]*2 + ["?+"]*2 + ["??"]
        r = cm.agreement(data)
        self.assertEqual((r["计划"], r["共同可判"], r["一方待核"], r["双方待核"]), (13, 10, 2, 1))
        self.assertEqual((r["同过"], r["仅甲过"], r["仅乙过"], r["同未过"]), (4, 1, 3, 2))
        self.assertEqual(r["一致率"], .6)
        self.assertAlmostEqual(r["通过一致"], 2/3, places=6)
        self.assertEqual(r["未过一致"], .5)
        self.assertEqual(r["kappa"], .2)
        self.assertEqual(cm.agreement([v[::-1] for v in data])["kappa"], .2)

    def test_all_positive_not_perfect_reliability(self):
        r = cm.agreement(["++"] * 8)
        self.assertEqual(r["一致率"], 1)
        self.assertIsNone(r["未过一致"])
        self.assertIsNone(r["kappa"])
        self.assertEqual(cm.agreement(["+-", "-+"])["kappa"], -1)
        self.assertEqual(cm.agreement(["++", "--"])["kappa"], 1)

    def test_unknown_is_neither_fail_nor_agreement(self):
        for cells in ([], ["??", "-?", "?+"], ["?+", "+?"]):
            r = cm.agreement(cells)
            self.assertEqual(r["共同可判"], 0)
            for key in ("一致率", "通过一致", "未过一致", "kappa"):
                self.assertIsNone(r[key])
        self.assertEqual(cm.agreement(["??"])["覆盖率"], 0)
        self.assertIsNone(cm.agreement([])["覆盖率"])
        with self.assertRaises(ValueError):
            cm.agreement(["++", "+x"])

    def test_whole_film_removal_and_missing_peak(self):
        rows = {key: {"pairs": dict(zip(("A5", "C6"), vals)), "peak_gap": gap}
                for key, vals, gap in [("A1", ["++", "??"], 0), ("M1", ["+-", "-+"], 43),
                                       ("Y0", ["--", "++"], None)]}
        out = cm.group_stats(rows, ["A5", "C6"])
        self.assertEqual(out["逐片剔除一致率范围"], [round(1/3, 6), 1])
        self.assertEqual(out["主峰绝对差中位秒"], 21.5)
        self.assertEqual(out["汇总"]["一致率"], .6)
        self.assertEqual(out["缺峰值对的部数"], 1)

    def test_public_trials_are_reproducible(self):
        plan = cm.read(cm.DEFAULT)
        data = cm.read(cm.DEFAULT.with_name("C26-pairs.json"))
        groups = cm.report(plan, data)
        self.assertEqual(len(data["parts"]), 3)
        train = groups["训练"]
        keep = groups["保留"]
        for r, counts in ((train, (93, 92, 1, 6, 1)), (keep, (48, 48, 0, 2, 0))):
            self.assertEqual(tuple(r["汇总"][k] for k in ("共同可判", "同过", "同未过", "一方待核", "双方待核")),
                             counts)
            self.assertTrue(all(a["覆盖率"] == 1 for k, a in r["分条"].items() if k != "H5"))
        self.assertIsNone(keep["汇总"]["kappa"])
        self.assertIsNone(groups["训练·会话组2"]["汇总"]["未过一致"])
        gaps = [x["peak_gap"] for b in data["parts"] for x in b.values()]
        self.assertEqual(gaps.count(0), 9)
        self.assertEqual(gaps.count(None), 1)
        self.assertEqual(sorted(x for x in gaps if x), [1, 1, 8, 10, 43])

    def test_exploratory_trial_is_not_another_four_films(self):
        plan = cm.read(cm.DEFAULT.with_name("C26-X.json"))
        films = cm.read(cm.DEFAULT)["films"]
        for code, spec in plan["films"].items():
            self.assertEqual(spec, films[code])
        raw = cm.read(cm.DEFAULT.with_name("C26-X-pairs.json"))
        stats = cm.report(plan, raw)["训练"]
        total = stats["汇总"]
        self.assertEqual(tuple(total[k] for k in ("计划", "共同可判", "同过", "同未过", "仅甲过", "仅乙过")),
                         (48, 37, 29, 3, 0, 5))
        self.assertAlmostEqual(total["未过一致"], 6/11, places=6)
        self.assertAlmostEqual(total["通过一致"], 58/63, places=6)
        self.assertAlmostEqual(total["kappa"], 174/359, places=6)
        self.assertEqual(stats["逐片剔除一致率范围"], [.821429, .925926])
        self.assertEqual(stats["分条"]["D6"]["一致率"], .5)
        self.assertIsNone(stats["分条"]["D8"]["一致率"])
        self.assertEqual(stats["分条"]["H8"]["共同可判"], 1)

    def test_frozen_plans(self):
        for name, count, items in (("C26", 15, 10), ("C26-X", 4, 12)):
            plan = cm.read(cm.DEFAULT.with_name(name + ".json"))
            cm.plan_ok(plan)
            self.assertEqual(len(plan["films"]), count)
            self.assertEqual(len(plan["criteria"]), items)
            path = cm.DEFAULT.parents[1] / "成片盲评.md"
            data = path.read_text(encoding="utf-8-sig").encode()
            self.assertEqual(hashlib.sha256(data).hexdigest(), plan["scale_sha256"])


class Intake(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.plan = sample()
        self.manifest = {"plan": cm.canonical_hash(self.plan),
                         "parts": [{"left": "A", "right": "B", "codes": ["A1"]},
                                   {"left": "C", "right": "D", "codes": ["M1"]}]}
        for part in self.manifest["parts"]:
            code = part["codes"][0]
            for seat in (part["left"], part["right"]):
                root = self.root / seat
                root.mkdir()
                (root / (code + "-first.md")).write_text("原始感想" + seat, encoding="utf-8")
                (root / (code + ".json")).write_text(json.dumps(record(code, seat)), encoding="utf-8-sig")

    def capture(self):
        return cm.pack(self.plan, self.manifest, self.root)

    def test_no_review_text_in_output_and_separate_groups(self):
        data = self.capture()
        public = json.dumps(data, ensure_ascii=False)
        for token in ("原始感想", "飞字落下", "00:15", str(self.root)):
            self.assertNotIn(token, public)
        result = cm.report(self.plan, data)
        self.assertEqual(result["训练"]["汇总"]["共同可判"], 1)
        self.assertEqual(result["保留"]["汇总"]["共同可判"], 2)
        self.assertIsNone(result["训练"]["主峰绝对差中位秒"])
        self.assertIsNone(result["训练"]["逐片剔除一致率范围"])

    def test_incomplete_first_pass_copy_and_duplicate_keys(self):
        p = self.root / "B" / "A1-first.md"
        p.write_text("原始感想A", encoding="utf-8")
        with self.assertRaises(ValueError):
            self.capture()
        p.unlink()
        with self.assertRaises(OSError):
            self.capture()
        p.write_text('{"a":1,"a":2}', encoding="utf-8")
        with self.assertRaises(ValueError):
            cm.read(p)

    def test_mismatched_stamp_duplicate_and_invalid_scale(self):
        for key, value in (("condition", "另一个版本"), ("scale", "1.0"), ("criteria", ["D3", "D3"])):
            with self.assertRaises(ValueError):
                cm.pack({**self.plan, key: value}, self.manifest, self.root)
        for key, value in (("right", "A"), ("codes", ["A1", "A1"]), ("codes", []), ("codes", ["Q9"])):
            m = deepcopy(self.manifest)
            m["parts"][0][key] = value
            with self.assertRaises(ValueError):
                cm.pack(self.plan, m, self.root)

    def test_bad_input_never_becomes_zero(self):
        for key, val in (("code", "M1"), ("peak", True), ("peak", -1), ("peak", 105),
                         ("peak", float("nan")), ("regular", "01:75 抬眼"), ("hard", "01:41 看不见"),
                         ("returns", "00:15 和 00:15.0 同一时刻"), ("limit", ""), ("checks", {})):
            with self.assertRaises(ValueError):
                cm.validate_record({**record("A1", "A"), key: val}, "A1", self.plan)
        for field, val in (("verdict", "可能"), ("evidence", "暂时看不清"), ("evidence", "00:05")):
            r = record("A1", "A")
            r["checks"]["C6"][field] = val
            with self.assertRaises(ValueError):
                cm.validate_record(r, "A1", self.plan)

    def test_cross_film_evidence_and_wrong_duration(self):
        plan = cm.read(cm.DEFAULT.with_name("C26-X.json"))
        good = {
            "other": "M2",
            "regular": {"self": "01:24 低声手势", "other": "00:35 字逐列亮起", "judgment": "都让主声靠前"},
            "hard": {"self": "02:45 举手和喊声", "other": "01:04 竖字切入", "judgment": "主次层级不同"}
        }
        cm.compare_evidence({"comparison": good}, "A1", plan)
        with self.assertRaises(ValueError):
            cm.compare_evidence({}, "A1", plan)
        for field, value in (("self", "01:24.0 与普通处相同"), ("other", "03:30 超过另一片"),
                             ("self", "03:24 只在另一片时长内"), ("other", "01:04"), ("judgment", "")):
            bad = deepcopy(good)
            bad["hard"][field] = value
            with self.assertRaises(ValueError):
                cm.compare_evidence({"comparison": bad}, "A1", plan)
        for code in ("A1", "S1", "UNK"):
            with self.assertRaises(ValueError):
                cm.compare_evidence({"comparison": {**good, "other": code}}, "A1", plan)

    def test_reject_private_fields_in_public_files(self):
        data = self.capture()
        with self.assertRaises(ValueError):
            cm.report(self.plan, {**data, "note": "私下评语"})
        data["parts"][1]["M1"]["author"] = "署名"
        with self.assertRaises(ValueError):
            cm.report(self.plan, data)

    def test_tampered_pair_data(self):
        data = self.capture()
        x, y = data["parts"]
        for parts in ([x], [x, y, y], [{**x, **y}], [x, {"Q9": y["M1"]}]):
            with self.assertRaises(ValueError):
                cm.report(self.plan, {**data, "parts": parts})
        for key, value in (("pairs", {"D3": "++"}), ("peak_gap", -1), ("peak_gap", True)):
            invalid = deepcopy(data)
            invalid["parts"][0]["A1"][key] = value
            with self.assertRaises(ValueError):
                cm.report(self.plan, invalid)


if __name__ == "__main__":
    unittest.main()
