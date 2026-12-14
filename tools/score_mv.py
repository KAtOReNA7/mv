"""核对 AI 插画 MV 2.0 评审卡。只计算记录的判断，不代看片。Python 3.9+。"""
import argparse
import json
import re
import sys
from decimal import Decimal
from pathlib import Path
from statistics import mean

VERSION = "2.0"
KEYS = "ABCDEFGHIJ"
GUIDE = Path(__file__).resolve().parents[1] / "评审" / "成片盲评.md"
TIME = re.compile(r"(?<![\d:])([0-9]+):([0-5][0-9](?:\.[0-9]+)?)(?![\d:])")


def instants(value):
    return {Decimal(m) * 60 + Decimal(s) for m, s in TIME.findall(value)}


def need(ok, why):
    if not ok:
        raise ValueError(why)


def written(value, name, times=0):
    need(isinstance(value, str) and "〔" not in value and "待核" not in value
         and value.strip() not in ("", "-", "同上", "…", "TODO") and TIME.sub("", value).strip(),
         name + " 缺少记录")
    need(len(instants(value)) >= times, name + " 缺少可回看时码")
    return value


def rules():
    """从评委实际拿到的文件读取档位，避免脚本另藏一套量表。"""
    text = GUIDE.read_text(encoding="utf-8-sig")
    need("试行版 " + VERSION in text, "核算工具和规范版本不同")
    levels = re.findall(r"^\| ([A-J](?:10|[0-9])) \| ([^|\n]+) \| ([^|\n]+) \|$", text, re.M)
    need([r[0] for r in levels] == [k + str(n) for k in KEYS for n in range(11)],
         "规范应按顺序保留 110 档")
    return {code: (what, counter) for code, what, counter in levels}


def blank():
    fields = {name: "" for name in ("片码", "片版", "评委", "隔离", "观看", "放映", "覆盖说明",
                                      "最小尺寸", "首看记录", "参照池", "返工", "返工理由")}
    items = {}
    for key in KEYS:
        items[key] = {"逐档": {key + str(i): "" for i in range(1, 11)},
                      "止步": "待核", "反证": "", "参照": {}}
    return {"量表": VERSION, **fields, "项目": items}


def calculate(points, repair):
    need(isinstance(points, dict) and set(points) == set(KEYS)
         and all(type(x) is int and 0 <= x <= 10 for x in points.values()), "需要十项整数分")
    need(repair in ("无", "局部", "结构"), "返工判断待核")
    low = min(points.values())
    raw = sum(points.values())
    why = []
    if repair == "结构":
        why.append("需结构返工")
    if low < 5:
        why.append("存在未完成核心任务的项目")
    if why:
        cap = 79
    elif low < 8:
        cap = 89
        why.append("存在未通过压力检查的项目")
    else:
        cap = 100
    return {"分项": points, "原始合计": raw, "最低项": [k for k in KEYS if points[k] == low],
            "上限": cap, "依据": why, "受限差额": max(0, raw - cap), "最终分": min(raw, cap)}


def check_reference(key, row):
    compare = row.get("参照")
    need(isinstance(compare, dict), key + " 缺少参照")
    written(compare.get("作品"), key + " 参照作品")
    for part in ("普通", "困难"):
        evidence = compare.get(part)
        need(isinstance(evidence, dict), key + " 缺少参照对照 " + part)
        for side in ("本片", "参照片"):
            written(evidence.get(side), key + part + side, 1)
        written(evidence.get("判断"), key + part + " 差距")
    for side in ("本片", "参照片"):
        need(instants(compare["普通"][side]) != instants(compare["困难"][side]),
             key + side + " 不能照抄普通段作困难段")


def mark(key, row, scale):
    need(isinstance(row, dict), key + " 缺评审行")
    stop = row.get("止步")
    need(stop != "待核", key + " 仍待核")
    need(stop in [key + str(i) for i in range(1, 11)] + ["满档"], key + " 止步须填首个未通过编号或满档")
    score = 10 if stop == "满档" else int(stop[1:]) - 1
    trail = row.get("逐档")
    need(isinstance(trail, dict) and set(trail) == {key + str(i) for i in range(1, 11)},
         key + " 须保留十个逐档字段")
    for i in range(1, 11):
        index = key + str(i)
        if i <= score:
            written(trail[index], index, 1)
        else:
            need(trail[index] == "", index + " 为止步档或后续档，不能跳级或同时通过")
    written(row.get("反证"), key + " 首个失效点或最强反证", 1)
    # 8 分也代表评委已经检验并否定了第 9 档，不能把没看参照当成 8。
    if score >= 8:
        check_reference(key, row)
    if score == 10:
        written(trail[key + "10"], key + "10 还需另一处独立佐证", 2)
    return score, "已达满档，保留反证" if score == 10 else stop + " " + scale[stop][0]


def trace(card, duration=None):
    """只读封卷卡，定位证据中断处，不把待核当作未过。"""
    scale = rules()
    need(isinstance(card, dict) and card.get("量表") == VERSION, "量表应为 " + VERSION)
    need(card.get("观看") in ("连续原速", "分窗") and card.get("放映") == "完整通过",
         "放映或覆盖不全，无法核对整片分项")
    need(card.get("隔离") in ("知情", "独立"), "缺少隔离说明")
    for field in ("评委", "片码", "片版", "参照池", "首看记录", "最小尺寸"):
        written(card.get(field), field)
    written(card.get("覆盖说明"), "覆盖说明", 2)
    need(card.get("返工") in ("待核", "无", "结构", "局部"), "返工类别无效")
    if card["返工"] != "待核":
        written(card.get("返工理由"), "返工理由", 2 if card["返工"] == "结构" else 1)
    need(isinstance(card.get("项目"), dict) and set(card["项目"]) == set(KEYS), "缺分项或额外分项")
    if duration is not None:
        need(type(duration) in (int, float) and 0 < duration < float("inf"), "时长须为正秒数")
        end = Decimal(str(duration)) + Decimal("0.5")
        for field in ("覆盖说明", "返工理由"):
            need(all(t <= end for t in instants(card.get(field, ""))), field + " 时间超出片长")
    rows, pending = {}, []
    for key in KEYS:
        row = card["项目"][key]
        need(isinstance(row, dict), key + " 格式错误")
        if row.get("止步") != "待核":
            n, step = mark(key, row, scale)
            rows[key] = {"已定档": n, "止步": step}
        else:
            trail = row.get("逐档")
            need(isinstance(trail, dict) and set(trail) == {key + str(i) for i in range(1, 11)},
                 key + " 须保留十个逐档字段")
            n = 0
            for i in range(1, 11):
                code = key + str(i)
                if trail[code] == "":
                    continue
                need(i == n + 1, code + " 不能跨过待核档")
                written(trail[code], code, 1)
                n = i
            need(n < 10, key + " 全部通过应标满档或清空未确认档")
            # 仅通过前八档而第九档无法判断时，不要求虚构商业对照。
            if n == 9:
                check_reference(key, row)
            reason = row.get("反证")
            need(isinstance(reason, str) and instants(reason)
                 and TIME.sub("", reason).replace("待核", "").strip(), key + " 缺具体待核时刻与原因")
            code = key + str(n + 1)
            rows[key] = {"连续通过至": key + str(n) if n else None, "待核": code,
                         "条件": scale[code][0], "核对处": reason}
            pending.append(code)
        if duration is not None:
            values = [row["反证"], *row["逐档"].values()]
            compare = row.get("参照")
            if isinstance(compare, dict):
                for part in ("普通", "困难"):
                    if isinstance(compare.get(part), dict):
                        values.append(compare[part].get("本片", ""))
            need(all(t <= end for v in values for t in instants(v)), key + " 本片时间超出片长")
    if card["返工"] == "待核":
        pending.append("返工")
    return {"片码": card["片码"], "评委": card["评委"], "观看": card["观看"],
            "分项核对": rows, "待核": pending,
            "说明": "仅列证据进度，不合计。缺证不按失败计。分窗不能认证连续放映成熟度。"}


def review(card, scale=None):
    if scale is None:
        scale = rules()
    need(isinstance(card, dict) and card.get("量表") == VERSION, "量表应为 " + VERSION)
    for name in ("片码", "片版", "评委", "首看记录", "最小尺寸", "参照池"):
        written(card.get(name), name)
    need(card.get("观看") in ("连续原速", "分窗"), "仅局部或观看条件待核，不能总评")
    need(card.get("隔离") in ("独立", "知情"), "需声明信息隔离情况")
    need(card.get("放映") == "完整通过", "放映或覆盖待复核，不能总评")
    written(card.get("覆盖说明"), "起止、实际声画感知及限制", 2)
    written(card.get("返工理由"), "返工判断及反证", 2 if card.get("返工") == "结构" else 1)
    items = card.get("项目")
    need(isinstance(items, dict) and set(items) == set(KEYS), "评分项目不全或有额外项目")
    points, next_steps, gaps = {}, {}, []
    for key in KEYS:
        try:
            points[key], next_steps[key] = mark(key, items[key], scale)
        except ValueError as error:
            gaps.append(str(error))
    need(not gaps, "。".join(gaps))
    mode = card["隔离"] + ("分窗诊断" if card["观看"] == "分窗" else "连续原速")
    result = calculate(points, card.get("返工"))
    notices = []
    if card["观看"] == "分窗":
        notices.append("仅分窗诊断，不单独认定连续放映成熟度")
    if card["返工"] == "结构" and min(points.values()) >= 8:
        notices.append("各项已过压力检查却需要结构返工，请核对分档和理由")
    if min(points.values()) < 5 and card["返工"] == "无":
        notices.append("有核心任务未完成却填无需修改，请复核")
    return {"量表": VERSION, "片码": card["片码"], "片版": card["片版"], "评委": card["评委"],
            "方式": mode, "返工": card["返工"], **result, "提示": notices, "下一档": next_steps}


def same_batch(cards):
    need(all(card["隔离"] == "独立" for card in cards), "知情评议单列")
    for key in ("片码", "片版", "观看", "参照池", "最小尺寸"):
        need(len({card[key] for card in cards}) == 1, key + " 不同，分开汇总")
    need(len({card["评委"].strip() for card in cards}) == len(cards), "评委代号重复")


def compare_traces(cards, duration=None):
    """并列缺证的卡，只对确定发生的分歧发出复议提示。"""
    need(isinstance(cards, list) and cards, "没有评分卡")
    traces = [trace(card, duration) for card in cards]
    if len(cards) == 1:
        return traces[0]
    same_batch(cards)
    findings, pending = {}, {}
    for card, report in zip(cards, traces):
        if report["待核"]:
            pending[card["评委"]] = report["待核"]
    disputes = []
    for key in KEYS:
        values = {}
        confirmed, failed = [], []
        for card, report in zip(cards, traces):
            row = report["分项核对"][key]
            if "已定档" in row:
                number = row["已定档"]
                values[card["评委"]] = {"已定档": number}
                failed.append(number)
            else:
                number = int(row["待核"][1:]) - 1
                values[card["评委"]] = {"连续通过至": row["连续通过至"], "待核": row["待核"]}
            confirmed.append(number)
        findings[key] = values
        # 未知只限定下界，不能因为两个下界不同就认定存在分差。
        if failed and max(confirmed) - min(failed) >= 2:
            disputes.append(key + " 已证实相差至少两档")
    repairs = {card["评委"]: card["返工"] for card in cards}
    if len(set(repairs.values()) - {"待核"}) > 1:
        disputes.append("返工性质不同")
    return {"片码": cards[0]["片码"], "观看": cards[0]["观看"], "返工": repairs,
            "分项并列": findings, "待核": pending, "须复议": disputes,
            "说明": "只比较已知证据，不算均分。补齐后用 check 另查 80 和 90 分界。"}


def combine(cards):
    need(isinstance(cards, list) and cards, "没有评分卡")
    scale = rules()
    reports = [review(card, scale) for card in cards]
    if len(cards) == 1:
        return reports[0]
    same_batch(cards)
    spread = {}
    for key in KEYS:
        values = [r["分项"][key] for r in reports]
        spread[key] = max(values) - min(values)
    disputes = [k + " 相差至少两档" for k, gap in spread.items() if gap >= 2]
    if len({c["返工"] for c in cards}) != 1:
        disputes.append("返工性质不同")
    scores = [r["最终分"] for r in reports]
    for cut in (80, 90):
        if min(scores) < cut <= max(scores):
            disputes.append("跨过 " + str(cut) + " 分界")
    output = {"独立结果": reports, "分项极差": spread, "须复议": disputes}
    if not disputes:
        output["均分"] = round(mean(scores), 1)
    return output


def distinct(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "JSON 键重复 " + key)
        result[key] = value
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("new", help="创建空白 JSON 卡，不覆盖原件").add_argument("path", type=Path)
    sub.add_parser("check", help="核算一份或汇总多份同批评分卡").add_argument("cards", nargs="+", type=Path)
    inspect = sub.add_parser("trace", help="按现有证据列出连续通过的档位和首个待核项，不出总分")
    inspect.add_argument("cards", type=Path, nargs="+")
    inspect.add_argument("--seconds", type=float, help="检查本片时码的上界，秒数允许半秒显示误差")
    sub.add_parser("show", help="查看某档条件和反例").add_argument("code")
    args = parser.parse_args(argv)
    try:
        if args.cmd == "new":
            args.path.parent.mkdir(parents=True, exist_ok=True)
            with args.path.open("x", encoding="utf-8") as stream:
                json.dump(blank(), stream, ensure_ascii=False, indent=2)
                stream.write("\n")
            print("已建立空白卡", args.path)
        elif args.cmd == "trace":
            cards = [json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=distinct)
                     for p in args.cards]
            print(json.dumps(compare_traces(cards, args.seconds), ensure_ascii=False, indent=2))
        elif args.cmd == "show":
            condition, counter = rules()[args.code.upper()]
            print(condition, counter, sep="\n")
        else:
            cards = [json.loads(p.read_text(encoding="utf-8-sig"), object_pairs_hook=distinct)
                     for p in args.cards]
            print(json.dumps(combine(cards), ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError) as error:
        print("未出分。", error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
