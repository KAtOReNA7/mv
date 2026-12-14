"""把校准目录的乐段证据和本机片源做成离线回看页。Python 3.9+，无需网络。"""

import argparse
import hashlib
import json
import re
from pathlib import Path

if __package__:
    from . import calibrate_mv as cm
else:
    import calibrate_mv as cm

ROOT = cm.DEFAULT.parent
LABELS = ("普通", "困难", "回归", "反例", "复核")
STAMPS = re.compile(r"(?<!\d)(\d{2}:[0-5]\d(?:\.\d+)?)(?:–(\d{2}:[0-5]\d(?:\.\d+)?))?")


def seconds(value):
    m, s = value.split(":")
    return round(60 * int(m) + float(s), 3)


def chapters(text, limit):
    rows = []
    for start, end in STAMPS.findall(text):
        a, b = seconds(start), seconds(end) if end else None
        cm.require(0 <= a < limit and (b is None or a < b <= limit), "时码超出影片或区间倒置 " + start)
        rows.append([a, b, start + ("–" + end if end else "")])
    return rows


def parse_notes(plan, source):
    cm.plan_ok(plan)
    notes = {}
    for chunk in re.split(r"^## ", source, flags=re.M)[1:]:
        title, body = chunk.split("\n", 1)
        key, name = title.strip().split("　", 1)
        cm.require(key in plan["films"] and key not in notes, title + " 片码缺失或重复")
        spec = plan["films"][key]
        cm.require(name == spec["name"], f"{key} 标题和片版不符")
        m = re.search(r"^\[.+?\]\((.+?)\)　·　(.+)$", body, re.M)
        cm.require(m and spec["source"] == m[1], f"{key} 来源不符")
        grades = [s.strip() for s in m[2].split("/")]
        cm.require(all(re.fullmatch(r"[A-J](?:[1-9]|10)", x) for x in grades), f"{key} 无效档号")
        headline = re.search(r"^\*\*(.+)\*\*$", body, re.M)
        cm.require(headline, f"{key} 缺观察")
        items = re.findall(r"^- \*\*(.+?)\*\*　(.+)$", body, re.M)
        cm.require([label for label, _ in items] == list(LABELS), f"{key} 栏位不完整")
        fields = []
        for label, line in items:
            clips = chapters(line, spec["duration"])
            cm.require(len(clips) >= {"复核": 0, "回归": 2}.get(label, 1), f"{key} 缺 {label} 时码")
            if label in LABELS[:2]:
                cm.require(clips[0][1] is not None, f"{key} {label} 必须保留起止")
            if label == "回归":
                cm.require(len({a for a, _, _ in clips}) > 1, f"{key} 回归起点重复")
            fields.append({"label": label, "text": line, "clips": clips})
        cm.require(fields[0]["clips"][0][0] != fields[1]["clips"][0][0], f"{key} 窗口起点相同")
        notes[key] = dict(code=key, name=name, group=spec["group"], duration=spec["duration"],
                          grades=grades, headline=headline[1], fields=fields)
    cm.require(set(notes) == set(plan["films"]), "片目不齐")
    return notes


def parse_pairs(notes, source):
    links = []
    for line in source.splitlines():
        if not re.match(r"^\| [A-J]\d", line):
            continue
        label, left, right, *stamps = [x.strip() for x in line[1:-1].split("|")]
        cm.require(left in notes and right in notes and left != right and len(stamps) == 4, "对照片码或列数不对")
        clips = []
        for code, text in zip((left, right, left, right), stamps):
            cm.require(STAMPS.fullmatch(text) and "–" in text, "每个对照片段须写起止")
            clips.append([code, *chapters(text, notes[code]["duration"])[0]])
        cm.require(all(clips[i][1] != clips[i+2][1] for i in (0, 1)), "同一片普通和困难用同一起点")
        cm.require(label not in [pair["label"] for pair in links], "比较问题重复")
        links.append({"label": label, "clips": clips})
    cm.require(bool(links), "缺跨片对照")
    return links


def checksum(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(part)
    return h.hexdigest()


def build(folder, plan, source, template, dest="index.html"):
    notes = parse_notes(plan, source)
    links = parse_pairs(notes, (ROOT / "同类对照.md").read_text(encoding="utf-8-sig"))
    folder = Path(folder).resolve()
    cm.require(Path(dest).name == dest and dest.lower().endswith(".html"), "输出只填 html 文件名")
    cm.require(template.count("/*__WORKS__*/") == 1, "页面模板入口异常")
    path = folder / dest
    if path.exists():
        raise FileExistsError(f"{path.name} 已存在，请另取文件名")
    for code, item in notes.items():
        media = folder / "MV" / (code + ".mp4")
        item["match"] = "缺片"
        if media.is_file():
            item["match"] = "已核" if checksum(media) == plan["films"][code]["sha256"] else "版本不同"
    rows = json.dumps({"films": list(notes.values()), "links": links}, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = template.replace("/*__WORKS__*/", rows)
    folder.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(html)
    return {code: item["match"] for code, item in notes.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, help="本机目录，影片可放在其 MV 子目录，按片码命名")
    parser.add_argument("--name", default="index.html", help="HTML 文件名，默认 index.html，不覆盖")
    args = parser.parse_args()
    try:
        status = build(args.folder, cm.read(cm.DEFAULT), (ROOT / "乐段证据.md").read_text(encoding="utf-8-sig"),
                       Path(__file__).with_name("replay_mv.html").read_text(encoding="utf-8-sig"), args.name)
        for label in ("已核", "缺片", "版本不同"):
            picks = [k for k, v in status.items() if v == label]
            if picks:
                print(label, len(picks), " ".join(picks))
        print("仅供封卷后回看。可在页面中手动选择本机文件。", (args.folder / args.name).resolve())
    except (OSError, ValueError, KeyError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
