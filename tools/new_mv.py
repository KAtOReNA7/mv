"""按曲名和实际乐段复制一套静止画 MV 模板。只使用 Python 标准库。"""

import argparse
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "新题模板"
SCENE = Path("题面/曲名-MV/分镜_A_段名.md")


def clean_label(value):
    value = value.strip()
    if not value or any(ord(c) < 32 for c in value):
        raise argparse.ArgumentTypeError("曲名和段名请使用单行非空文字")
    return value


def filename(label):
    """保留原文作标题，文件名避开特殊符号、路径字符和设备名。"""
    part = re.sub(r"[^\w-]+", "-", label)[:64].strip("-") or "MV"
    if re.fullmatch(r"CON|PRN|AUX|NUL|COM\d|LPT\d", part, re.I):
        part = "_" + part
    return part


def label_text(label):
    return re.sub(r"([\\\x60*_\[\]<>|&~])", r"\\\1", label)


def section_id(index):
    key = ""
    while index:
        index, digit = divmod(index - 1, 26)
        key = chr(65 + digit) + key
    return key


def expand_rows(text, sections):
    lines = []
    for row in text.splitlines():
        if row.startswith("| A |"):
            lines.extend(row.replace("| A |", f"| {key}　{label_text(name)} |", 1)
                         for key, name in sections)
        elif row.startswith("| [A　段名]"):
            for key, label in sections:
                lines.append(row.replace("分镜_A_段名.md", f"分镜_{key}_{filename(label)}.md")
                             .replace("〔A1 至…〕", f"〔{key}1 至…〕")
                             .replace("[A　段名]", f"[{key}　{label_text(label)}]"))
        else:
            lines.append(row)
    return "\n".join(lines) + "\n"


def create_project(title, names):
    slug = filename(title)
    dest = ROOT / "项目" / slug
    sections = [(section_id(i), s) for i, s in enumerate(names or ["段名"], start=1)]
    files = {}
    for source in SOURCE.rglob("*.md"):
        path = source.relative_to(SOURCE)
        body = source.read_text(encoding="utf-8").replace("曲名-MV", slug + "-MV")
        if path == SCENE:
            for key, label in sections:
                scene = body.replace("### A1　", f"### {key}1　", 1)
                heading = f"· {key} · {label_text(label)}　〔本段动作〕"
                scene = scene.replace("· A · 〔段名与本段动作〕", heading, 1)
                files[Path("题面") / (slug + "-MV") / f"分镜_{key}_{filename(label)}.md"] = scene
            continue
        if path.name == "曲名-MV.md":
            body = "\n".join(s for s in body.splitlines() if not s.startswith("> 出题人编辑提示"))
            if names:
                body = body.replace("〔段数〕", str(len(sections)))
        body = expand_rows(body, sections)
        body = body.replace("〔题号 · 曲名〕", "〔题号〕 · " + label_text(title))
        body = body.replace("《〔曲名〕》", f"《{label_text(title)}》")
        files[Path(path.as_posix().replace("曲名-MV", slug + "-MV"))] = body

    if len(files) != 5 + len(sections):
        raise ValueError("未找到完整模板，请使用仓库中的原始“新题模板”目录")
    dest.mkdir(parents=True, exist_ok=False)
    for path, content in files.items():
        target = dest / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(content)
    (dest / "审核" / "预演").mkdir(exist_ok=True)
    return dest / "题面" / (slug + "-MV.md")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("title", type=clean_label, metavar="曲名")
    parser.add_argument("sections", type=clean_label, nargs="*", metavar="段名",
                        help="按实际播放顺序逐次写乐段，包括每遍主歌与副歌。省略时保留一份待定分镜。")
    args = parser.parse_args()
    try:
        entry = create_project(args.title, args.sections)
    except FileExistsError as exc:
        parser.error(f"文件或项目已存在，未覆盖。请打开原项目或换一个版本名。{exc.filename}")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(f"已建立模板，请打开 {entry}")
    print("按实际播放顺序拆段，同旋律再现时在音乐事件表指向首次出现的段号。")
    print("当前在第 1 阶段。题面审核冻结前禁止生成美术、试片和动作。")
    print("把本地音源放在同级的 素材/音乐 目录并核对校时证据。详见《先出题后解题.md》。")
    print(f'完成音乐审核后签收  python tools/gate.py "{entry.parents[1]}" 1')


if __name__ == "__main__":
    main()
