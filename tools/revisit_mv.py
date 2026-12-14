
"""从同批封存卡生成本地复议单，只摘录证据，不改判、不出分。Python 3.9+。"""
import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

if __package__:
    from . import score_mv as score
else:
    import score_mv as score


# 对已经写下的满档理由追问。它们不改变试行量表中的任何档位或权重。
ASK = {
    "A": "若一首叠唱、另一首独唱，画面自身多让人听出了什么？",
    "B": "同一声的预期、到位与余韵怎样改变？多切几镜能解释全部差异吗？",
    "C": "延长情节带来的余味和释放的力度各有何依据？哪一刻确实改变了期待？",
    "D": "再次看见线索时，新读法在本句里就发生了吗？首看和找到细节的时刻分别在哪？",
    "E": "拿掉复看才认出的线索，第一遍仍读到了什么？第二层具体加深了哪种感受？",
    "F": "去掉文字或情境说明后，两层状态还能在主体上读到吗？第二处如何佐证？",
    "G": "两片各自最难替代的视觉选择是什么？换掉后具体会损失什么？",
    "H": "最小尺寸下，读完必要信息后，是否赶上动作结果？两片观看条件相同吗？",
    "I": "定姿和运动都可能表现重量。去掉动作数量的差别，哪两处让人更感到阻力？",
    "J": "视点或注意力转移如何改变对同一对象的理解？换成普通切换后损失什么？",
}


def safe(text):
    # 评语属于不受信任的文本。保留可读的汉字和时码，阻止链接、HTML、表格与换行注入。
    score.need(isinstance(text, str), "评语必须为文本")
    plain = " ".join(text.split())
    return re.sub(r"[^0-9a-zA-Z\u0080-\U0010ffff ,.:/-]", lambda m: "&#%d;" % ord(m[0]), plain)


def passage(card, code):
    row = card["项目"][code[0]]
    if row["逐档"][code]:
        return "过", row["逐档"][code]
    if row["止步"] == code:
        return "未过", row["反证"]
    n = int(code[1:])
    if row["止步"] == "待核" and (n == 1 or row["逐档"][code[0] + str(n - 1)]):
        return "待核", row["反证"]
    return "未到", ""


def one_span(evidence):
    """两个时码仅为同一区间的起止时，给人工核实提示。"""
    hits = list(score.TIME.finditer(evidence))
    return (len(hits) == 2 and
            evidence[hits[0].end():hits[1].start()].strip() in
            {"-", "–", "—", "~", "至", "到", "→", "～", "－"})


def report(cards, seconds=None):
    score.need(isinstance(cards, list) and len(cards) >= 2, "复议需要至少两份独立卡")
    comparison = score.compare_traces(cards, seconds)
    triggers = list(comparison["须复议"])
    if not comparison["待核"]:
        triggers.extend(item for item in score.combine(cards)["须复议"] if item.startswith("跨过 "))
    intro = cards[0]
    lines = [
        "# 封卷后复议单",
        "",
        "仅供组织者。含个人原话，保存在本机。时码按各自片版读取，原件优先。",
        "",
        " · ".join(safe(intro[k]) for k in ("片码", "片版", "观看", "最小尺寸", "参照池")),
        "",
        "## 一　先定复议范围",
        "",
    ]
    if triggers:
        lines.append("本轮需复议的事项有 " + "、".join(triggers) + "。")
    else:
        lines.append("现有可判部分未触发强制复议。")
    if comparison["待核"]:
        lines.append("存在待核，不能给出合并分数或据此排除跨分界的可能。")
    if intro["观看"] == "分窗":
        lines.append("分窗诊断记录观看时的疑问。连续节奏、整曲疲劳、即时读字与运动流畅性均须另查实际观看条件。")
    lines += ["", "### 返工与缺证", ""]
    for card in cards:
        judge = card["评委"]
        missing = comparison["待核"].get(judge, [])
        lines.append(f"- **{safe(judge)}**　返工判断为{card['返工']}。"
                     + safe(card.get("返工理由") or "返工理由待补。"))
        for item in missing:
            if item != "返工":
                reason = safe(card["项目"][item[0]]["反证"])
                lines.append("  - " + ("" if reason.startswith(item + " 待核") else item + " 待核　") + reason)
    lines += [
        "",
        "## 二　评委选的是同一个难点吗",
        "",
        "先回到各自封存的首看。把所有人提出的最相似片段都列入复看。"
        "以声音划定起音与退出，先看同长的句内窗口，再带上下一句。"
        "若只在后一个窗口回神，记清变化属于哪一句。未到该档不补答。",
        "",
    ]
    scale = score.rules()
    def record(code):
        lines.extend([f"### {code}　{scale[code][0]}", ""])
        for card in cards:
            status, text = passage(card, code)
            lines.append(f"- **{safe(card['评委'])}**　{status}　" + safe(text))
        lines.append("")
    returns = ("D5", "D6", "D7", "D8")
    for code in returns:
        record(code)
    lines += ["**复议注记**　候选段与选择理由／本句内重新注意的时刻／下句才发生的变化／留下的分歧",
              "", "## 三　核对已证实的两档以上差异", ""]
    different = [x[0] for x in comparison["须复议"] if x[0] in score.KEYS]
    if not different:
        lines.extend(["暂未证实存在两档以上差异。", ""])
    for key in different:
        # 同看第一个意见相反的档及前一档。不能把两个不同的下界相减。
        rows = comparison["分项并列"][key].values()
        low = min(r["已定档"] for r in rows if "已定档" in r)
        for n in [low, low + 1]:
            if not n:
                continue
            code = key + str(n)
            if code in returns:
                lines.extend([code + " 见第二节。", ""])
            else:
                record(code)
        lines.extend([f"**{key} 复议注记**　事实更正及依据／最强反例／仍有分歧及理由", ""])
    lines += ["## 四　回查同类比较，满档也查", "",
              "先看参照片的难处与本片是否同类，再核两片的普通、困难时码和实际放映记录。"
              "片子本来就有的声音、故事长度或制作量差异，不能单独证明画面更有效。"
              "满档额外回查另一处独立事件。原判相同也要分别验证。", ""]
    for key in score.KEYS:
        relevant = [c for c in cards if passage(c, key+"9")[0] in ("过", "未过")]
        if not relevant:
            continue
        lines.extend([f"### {key}　{ASK[key]}", ""])
        for card in relevant:
            row = card["项目"][key]
            cmp = row["参照"]
            lines.extend([f"**{safe(card['评委'])}**　" + safe(cmp["作品"]), ""])
            for mode in ("普通", "困难"):
                part = cmp[mode]
                lines.extend([f"- {mode} · 本片　" + safe(part["本片"]),
                              "  - 参照片　" + safe(part["参照片"]),
                              "  - 原判断　" + safe(part["判断"])])
            if row["止步"] == "满档":
                evidence = row["逐档"][key+"10"]
                lines.append(f"- {key}10　" + safe(evidence))
                if one_span(evidence):
                    lines.append("  - 仅识别到一个起止区间。核实两个时刻是否真的能独立举证。")
            lines.extend(["- 反证或待核　" + safe(row["反证"]), ""])
        lines.extend(["**核对注记**　可比的观看任务／首遍察觉与复看发现／排除其他解释的依据／尚缺的观察", ""])
    lines.extend(["## 五　另附结论", "",
                  "保留各自原卡。事实更正写出片版、时码和帧号。"
                  "体验分歧并列，缺证保留待核。改判另存新卡，写明原因、复核人和重新验收方式。",
                  "", "本单不改分，不替代原始发卷与独立首看。"])
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cards", nargs="+", type=Path)
    parser.add_argument("--seconds", type=float, help="本片秒数，与 trace 一致")
    parser.add_argument("--out", required=True, type=Path, help="新的本机 Markdown 文件，不覆盖旧稿")
    args = parser.parse_args(argv)
    try:
        raw = [p.read_bytes() for p in args.cards]
        cards = [json.loads(x.decode("utf-8-sig"), object_pairs_hook=score.distinct) for x in raw]
        summary = report(cards, args.seconds)
        digests = [f"- {safe(c['评委'])}　{hashlib.sha256(x).hexdigest()}" for c, x in zip(cards, raw)]
        summary += "\n### 原卡 SHA-256\n\n" + "\n".join(digests) + "\n"
        args.out.parent.mkdir(exist_ok=True, parents=True)
        with args.out.open("x", encoding="utf-8") as f:
            f.write(summary)
        print("本机复议单已生成", args.out)
        return 0
    except (OSError, TypeError, KeyError, ValueError) as exc:
        print("未生成复议单。", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
