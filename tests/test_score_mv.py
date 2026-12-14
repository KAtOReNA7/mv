"""只用合成判定检查刻度、门槛与核算，不代表任何作品的实际观感。"""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from tools import score_mv as mv
from tools import revisit_mv as revisit


def fixture(n=6, judge="甲"):
    data = mv.blank()
    data.update({"片码": "练习", "片版": "1", "评委": judge, "隔离": "独立",
                 "观看": "连续原速", "放映": "完整通过", "覆盖说明": "00:00 至 03:10 同步音画",
                 "最小尺寸": "360p", "首看记录": "练习记录", "参照池": "练习集",
                 "返工": "局部", "返工理由": "00:05 只需局修"})
    for key, row in data["项目"].items():
        for i in range(1, n + 1):
            row["逐档"][key + str(i)] = f"00:{i:02d} 合成样本，01:01 再查 {key}{i}"
        row.update({"止步": "满档" if n == 10 else key + str(n + 1), "反证": "00:08 反例",
                    "参照": {"作品": "练习片同版", "普通": {"本片": "00:05 普通", "参照片": "00:15 普通",
                                                  "判断": "练习比较"},
                            "困难": {"本片": "01:05 困难", "参照片": "01:15 困难", "判断": "练习比较"}}})
    return data


class Scale(unittest.TestCase):
    def test_all_110_levels(self):
        spec = mv.rules()
        self.assertEqual(len(spec), 110)
        self.assertEqual(len({v[0] for v in spec.values()}), 110)
        for grade in range(11):
            result = mv.review(fixture(grade))
            self.assertEqual(result["分项"], dict.fromkeys(mv.KEYS, grade))
            self.assertEqual(result["最终分"], grade * 10)

    def test_all_101_totals(self):
        for n in range(101):
            points = {key: (n + i) // 10 for i, key in enumerate(mv.KEYS)}
            self.assertEqual(mv.calculate(points, "无")["最终分"], n)

    def test_11_and_12_distinct_evidence(self):
        card = fixture(5)
        for key in "AB":
            card["项目"][key] = fixture(6)["项目"][key]
            score = mv.review(card)["分项"]
            self.assertEqual(score["A"] + score["B"], 11 if key == "A" else 12)

    def test_boundaries(self):
        for values, repair, expected in [
                ([5] * 10, "局部", 50), ([6, 10] * 5, "结构", 79),
                ([4] + [10] * 9, "局部", 79), ([7] + [10] * 9, "局部", 89),
                ([8] + [9] * 9, "无", 89), ([9] * 10, "无", 90),
                ([9] * 10, "结构", 79), ([10] * 10, "局部", 100),
                ([4] * 10, "结构", 40), ([5] + [10] * 9, "局部", 89)]:
            result = mv.calculate(dict(zip(mv.KEYS, values)), repair)
            self.assertEqual(result["最终分"], expected)
            self.assertEqual(result["受限差额"], sum(values) - expected)

    def test_ordinal_non_decreasing(self):
        for baseline in range(11):
            for repair in ("无", "结构"):
                results = [mv.calculate(dict(dict.fromkeys(mv.KEYS, baseline), A=i), repair)["最终分"]
                           for i in range(11)]
                self.assertEqual(results, sorted(results))

    def test_invalid_or_missing(self):
        for key, val in (("量表", "1.0"), ("放映", "有坏尾"), ("返工", "待核"),
                         ("观看", "只有截图"), ("首看记录", ""), ("覆盖说明", "00:00 一张图"),
                         ("隔离", "不详"), ("返工", "结构")):
            with self.assertRaises(ValueError):
                mv.review({**fixture(), key: val})
        for n in (True, -1, 11, 7.5):
            with self.assertRaises(ValueError):
                mv.calculate(dict(dict.fromkeys(mv.KEYS, 6), A=n), "无")
        with self.assertRaises(ValueError):
            mv.review(mv.blank())
        card = fixture()
        del card["项目"]["F"]
        with self.assertRaises(ValueError):
            mv.review(card)
        with self.assertRaises(ValueError):
            json.loads('{"A": 1, "A": 2}', object_pairs_hook=mv.distinct)

    def test_cannot_skip_or_invent_evidence(self):
        for changed, value in (("A1", ""), ("A2", "待核 00:12"), ("A3", "01:07"),
                               ("A4", "看到了"), ("A5", "〔待填〕 00:01"), ("A9", "01:03 孤立亮点")):
            card = fixture()
            card["项目"]["A"]["逐档"][changed] = value
            with self.assertRaises(ValueError):
                mv.review(card)
        for field, value in (("止步", "待核"), ("止步", "B1"), ("反证", "")):
            card = fixture()
            card["项目"]["A"][field] = value
            with self.assertRaises(ValueError):
                mv.review(card)

    def test_high_score_needs_reference_and_distinct_times(self):
        for n in (8, 9, 10):
            card = fixture(n)
            card["项目"]["J"]["参照"] = {}
            with self.assertRaises(ValueError):
                mv.review(card)
        card = fixture(10)
        card["项目"]["J"]["逐档"]["J10"] = "02:14 只有一次举证 2:14.00"
        with self.assertRaises(ValueError):
            mv.review(card)
        card = fixture(9)
        card["项目"]["D"]["参照"]["普通"]["本片"] = "01:05 相同位置"
        with self.assertRaises(ValueError):
            mv.review(card)

    def test_aggregation(self):
        self.assertEqual(mv.combine([fixture(6), fixture(7, "乙")])["均分"], 65.0)
        for a, b in ((5, 7), (7, 8), (8, 9)):
            report = mv.combine([fixture(a), fixture(b, "乙")])
            self.assertTrue(report["须复议"])
            self.assertNotIn("均分", report)
        self.assertNotIn("均分", mv.combine([fixture(), {**fixture(6, "乙"), "返工": "无"}]))
        for name, value in (("隔离", "知情"), ("观看", "分窗"), ("片版", "2"), ("评委", "甲"),
                            ("最小尺寸", "720p"), ("参照池", "另一套")):
            with self.assertRaises(ValueError):
                mv.combine([fixture(), {**fixture(6, "乙"), name: value}])
        self.assertIn("分窗诊断", mv.combine([{**fixture(), "观看": "分窗"}])["方式"])

    def test_structural_disagreement_and_windowed_disclosure(self):
        card = fixture(9)
        card.update({"返工": "结构", "返工理由": "01:10 到 01:24 需重做段落", "观看": "分窗"})
        report = mv.review(card)
        self.assertEqual(report["最终分"], 79)
        self.assertEqual(len(report["提示"]), 2)

    def test_trace_keeps_unknown_separate_from_zero(self):
        card = fixture(6)
        card["项目"]["A"] = fixture(0)["项目"]["A"]
        row = card["项目"]["D"] = fixture(8)["项目"]["D"]
        row.update({"止步": "待核", "反证": "01:33 未能在同尺寸对照强段", "参照": {}})
        result = mv.trace(card, 190)
        self.assertEqual(result["分项核对"]["A"]["已定档"], 0)
        self.assertEqual(result["分项核对"]["D"]["连续通过至"], "D8")
        self.assertEqual(result["待核"], ["D9"])
        self.assertNotIn("最终分", result)
        self.assertNotIn("已定档", result["分项核对"]["D"])
        with self.assertRaises(ValueError):
            mv.review(card)
        row["逐档"]["D9"] = "00:03 未提供实际参照"
        with self.assertRaises(ValueError):
            mv.trace(card)

    def test_trace_stops_at_first_unknown(self):
        card = fixture(0)
        row = card["项目"]["C"]
        row.update({"止步": "待核", "反证": "00:02 不能确认实际感受"})
        card["返工"] = "待核"
        self.assertIsNone(mv.trace(card)["分项核对"]["C"]["连续通过至"])
        self.assertEqual(mv.trace(card)["待核"], ["C1", "返工"])
        row["逐档"]["C2"] = "00:08 跳级"
        with self.assertRaises(ValueError):
            mv.trace(card)
        row["逐档"]["C2"] = ""
        row["反证"] = "未写具体时刻"
        with self.assertRaises(ValueError):
            mv.trace(card)

    def test_trace_duration_only_bounds_target(self):
        card = fixture(8)
        card["项目"]["G"]["参照"]["困难"]["参照片"] = "09:00 较长参照"
        self.assertEqual(mv.trace(card, 190)["待核"], [])
        for duration in (189, True, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                mv.trace(card, duration)
        card["项目"]["G"]["参照"]["困难"]["本片"] = "06:40 本片时间错了"
        with self.assertRaises(ValueError):
            mv.trace(card, 190)
        card = fixture(5)
        card["项目"]["F"]["逐档"]["F4"] = "06:41 超过时长"
        with self.assertRaises(ValueError):
            mv.trace(card, 190)
        card = fixture()
        card["放映"] = "未核"
        with self.assertRaises(ValueError):
            mv.trace(card)

    def test_compare_unknowns_is_not_a_score(self):
        a, b = fixture(5), fixture(8, "乙")
        for key in "ABCDEFGHIJ":
            a["项目"][key].update({"止步": "待核", "反证": "00:35 尚缺实时阅读"})
        item = mv.compare_traces([a, b], 190)
        self.assertFalse(item["须复议"])
        self.assertNotIn("均分", item)
        self.assertEqual(item["分项并列"]["C"]["甲"], {"连续通过至": "C5", "待核": "C6"})
        self.assertEqual(item["分项并列"]["C"]["乙"], {"已定档": 8})
        self.assertEqual(mv.compare_traces([a]), mv.trace(a))
        b["项目"]["D"] = fixture(3)["项目"]["D"]
        b.update({"返工": "无", "返工理由": "01:12 不需改动"})
        self.assertEqual(mv.compare_traces([a, b])["须复议"],
                         ["D 已证实相差至少两档", "返工性质不同"])
        for key, value in (("隔离", "知情"), ("片版", "2"), ("观看", "分窗"), ("评委", "甲")):
            with self.assertRaises(ValueError):
                mv.compare_traces([a, {**b, key: value}])

    def test_cli(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            dest = str(Path(d) / "未创建的目录" / "独立评委.json")
            self.assertEqual(mv.main(["new", dest]), 0)
            self.assertEqual(mv.main(["check", dest]), 1)
            contents = json.dumps(fixture(9), ensure_ascii=False)
            Path(dest).write_text(contents, encoding="utf-8-sig")
            self.assertEqual(mv.main(["new", dest]), 1)
            self.assertEqual(Path(dest).read_text(encoding="utf-8-sig"), contents)
            self.assertEqual(mv.main(["check", dest]), 0)
            self.assertEqual(mv.main(["trace", dest, "--seconds", "190"]), 0)
            self.assertEqual(mv.main(["show", "d8"]), 0)
            self.assertEqual(mv.main(["show", "K11"]), 1)


class Revisit(unittest.TestCase):
    def test_same_line_different_selections(self):
        a, b = fixture(8), fixture(5, "乙")
        a["项目"]["D"]["逐档"]["D6"] = "00:14 与 01:14 只看反复一"
        b["项目"]["D"]["反证"] = "00:31 与 01:31 只看反复二"
        a["返工"] = "无"
        note = revisit.report([a, b], 190)
        for phrase in ("只看反复一", "只看反复二", "D 已证实相差至少两档", "返工性质不同",
                       "D5 见第二节", "D6 见第二节", "下句才发生的变化"):
            self.assertIn(phrase, note)
        self.assertEqual(note.count("只看反复一"), 1)
        self.assertNotIn("均分", note)

    def test_partial_seats_cannot_be_averaged(self):
        a = fixture(7)
        a["观看"] = "分窗"
        b = {**fixture(9, "乙"), "观看": "分窗"}
        for key, row in a["项目"].items():
            row.update({"止步": "待核", "反证": "00:07 缺连续观看"})
        note = revisit.report([a, b], 190)
        self.assertIn("D8 待核", note)
        self.assertIn("未触发强制复议", note)
        self.assertIn("分窗诊断", note)
        self.assertNotIn("已证实相差至少两档", note)
        self.assertNotIn("最终分", note)
        self.assertNotIn("跨过 80", note)

    def test_full_score_observations_even_when_raters_agree(self):
        a, b = fixture(10), fixture(10, "乙")
        a["项目"]["C"]["逐档"]["C10"] = "00:21.10–00:31.30 一段前后"
        b["项目"]["C"]["逐档"]["C10"] = "00:28 蓄力与 01:33 的余味"
        note = revisit.report([a, b])
        self.assertEqual(note.count("仅识别到一个起止区间"), 1)
        for prompt in revisit.ASK.values():
            self.assertIn(prompt, note)
        self.assertIn("蓄力与 01:33", note)
        self.assertIn("普通 · 本片", note)
        self.assertIn("困难 · 本片", note)
        self.assertIn("反证或待核", note)
        self.assertEqual(mv.review(a)["最终分"], 100)

    def test_cutoff_and_zero(self):
        self.assertIn("跨过 90 分界", revisit.report([fixture(8), fixture(9, "乙")]))
        note = revisit.report([fixture(0), fixture(2, "乙")])
        self.assertIn("A1　", note)
        self.assertNotIn("A0　", note)
        self.assertIn("未到", note)

    def test_unreached_and_real_stop(self):
        card = fixture(4)
        self.assertEqual(revisit.passage(card, "D4")[0], "过")
        self.assertEqual(revisit.passage(card, "D5")[0], "未过")
        self.assertEqual(revisit.passage(card, "D6"), ("未到", ""))
        card["项目"]["D"].update({"止步": "待核", "反证": "00:25 还需另一段"})
        self.assertEqual(revisit.passage(card, "D5")[0], "待核")
        self.assertEqual(revisit.passage(card, "D6"), ("未到", ""))

    def test_cannot_merge_or_fabricate(self):
        other = fixture(6, "乙")
        for cards in ([fixture()], [fixture(), fixture()],
                      [fixture(), {**other, "片版": "2"}],
                      [fixture(), {**other, "隔离": "知情"}]):
            with self.assertRaises(ValueError):
                revisit.report(cards)
        with self.assertRaises(ValueError):
            revisit.report([fixture(), other], 20)
        other["项目"]["A"]["逐档"]["A1"] = ""
        with self.assertRaises(ValueError):
            revisit.report([fixture(), other])

    def test_cli_protects_originals_and_plain_text(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()), \
                contextlib.redirect_stderr(io.StringIO()):
            folder = Path(d)
            a, b = folder / "a.json", folder / "b.json"
            doc = folder / "核验" / "复议.md"
            data = fixture(9)
            data["项目"]["D"]["逐档"]["D6"] = "00:10 <img> ![字](file:///x)\n# 越界"
            a.write_text(json.dumps(data), encoding="utf-8-sig")
            b.write_text(json.dumps(fixture(8, "乙")), encoding="utf8")
            raw = a.read_bytes()
            args = list(map(str, (a, b, "--seconds", 190, "--out", doc)))
            self.assertEqual(revisit.main(args), 0)
            body = doc.read_text(encoding="utf-8")
            self.assertIn(hashlib.sha256(raw).hexdigest(), body)
            for bad in ["<img>", "![字]", "\n# 越界"]:
                self.assertNotIn(bad, body)
            self.assertEqual(revisit.main(args), 1)
            self.assertEqual(revisit.main(args[:-1] + [str(a)]), 1)
            self.assertEqual(a.read_bytes(), raw)
            self.assertEqual(doc.read_text(encoding="utf-8"), body)


if __name__ == "__main__":
    unittest.main()
