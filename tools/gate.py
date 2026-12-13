"""先出题，后解题。按阶段核验前置交付并保存签收时的文件摘要。"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
from urllib.parse import unquote

LABELS = ["", "音乐拆解", "导演构思", "美术设定", "分镜设计", "整包冻结"]
KEYS = ["", "音", "导", "美", "镜", "整"]
VISUAL = {".png", ".jpg", ".jpeg", ".avif", ".webp", ".svg", ".psd", ".gif",
          ".mov", ".avi", ".mp4", ".mkv", ".webm", ".exr", ".blend", ".heic", ".bmp",
          ".tif", ".tiff", ".apng", ".aep", ".m4v", ".psb", ".kra", ".clip"}
MISSING = re.compile(r"〔[^〕\n]*〕|＿{2,}|待(?:补证|复核|核实)|^T(?:ODO|BD)\b", re.M)


class Blocked(ValueError):
    pass


def need(ok, message):
    if not ok:
        raise Blocked(message)


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, indent=2) + "\n"


def contents(p):
    need(p.is_file(), f"缺少 {p}")
    return p.read_text(encoding="utf-8-sig")


def filled(s, name):
    need(s.strip() not in ("", "-", "—", "无", "同上", "待核", "未复测", "…") and
         not MISSING.search(s), f"{name} 仍有空白或待核项")
    return s


def rows(s):
    for line in s.splitlines():
        if line.startswith("|") and line.rstrip().endswith("|"):
            yield [c.strip() for c in re.split(r"(?<!\\)\|", line.strip()[1:-1])]


def heading(s, name):
    match = re.search(r"(?ms)^##[ \t　]+" + re.escape(name) + r"[ \t　]+[^\n]+\n(.*?)(?=^##\s|\Z)", s)
    need(match, f"缺少第 {name} 节，请保留模板标题编号")
    return match[1].strip()


def check_links(document, text, root):
    for url in re.findall(r"\]\(([^)\n]+)\)", text):
        if url.startswith(("https://", "http://", "#")):
            continue
        target = (document.parent / unquote(url.split("#")[0])).resolve()
        need(target.is_relative_to(root) and target.exists(), f"{document.name} 引用无效 {url}")


def digest_file(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for buf in iter(lambda: stream.read(1 << 20), b""):
            h.update(buf)
    return h.hexdigest()


class Gate:
    def __init__(self, project):
        self.root = Path(project).resolve()
        self.brief = self.root / "题面"
        self.audit = self.root / "审核"
        self.store = self.audit / "签收"
        entries = list(self.brief.glob("*-MV.md"))
        need(len(entries) == 1, "项目的题面目录内应有一份 曲名-MV.md")
        self.entry = entries[0]
        self.common = self.entry.with_suffix("")
        self.review = contents(self.audit / "审核记录.md")
        self.main = contents(self.entry)
        self.files = {}

    def file(self, p):
        need(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(self.root)
             and p.stat().st_size > 0, f"文件缺失、为空或位于项目外 {p}")
        if p not in self.files:
            self.files[p] = digest_file(p)
        return self.files[p]

    def evidence(self, stage):
        result = {}
        for i in range(1, 4):
            key = KEYS[stage] + str(i)
            matches = [row for row in rows(self.review) if row[0].split("　")[0].split(" ")[0] == key]
            need(len(matches) == 1 and len(matches[0]) == 6, f"保留唯一的六列审核行 {key}")
            row = matches[0]
            need(row[4] in ("达标", "高于"), f"{key} 结论为 {row[4] or '空'}，先补证或修订")
            for value in row[1:4]:
                filled(value, key + " 对照证据")
            result[key] = row
        return result

    def check_inputs(self):
        original = self.brief / "指定输入"
        inputs = [p for p in original.rglob("*") if p.is_file()]
        if inputs:
            note = filled(contents(original / "登记.md"), "委托指定输入登记")
            need(all(k in note for k in ("委托", "来源", "限制")), "列出原始委托、来源和限制")
            for p in inputs:
                if p.name != "登记.md":
                    need(p.relative_to(original).as_posix() in note, f"未登记指定原件 {p.name}")
        # 只在首次冻结前扫描项目里的提前试作。重审不销毁已经交付的旧版本。
        folders = [self.brief] if self.path(5).exists() else [self.root]
        for folder in folders:
            for p in folder.rglob("*"):
                if not p.is_file() or p.suffix.lower() not in VISUAL:
                    continue
                need(p.is_relative_to(original) or p.is_relative_to(self.audit / "预演"),
                     f"请隔离提前试作。已有委托指定原件须登记。发现 {p.name}")
        return inputs

    def review_tables(self, record):
        sections, count = self.scenes()
        for i, width in ((2, 7), (3, 6), (4, 7)):
            section = filled(heading(self.review, str(i)), f"审核记录第 {i} 节")
            data = list(rows(section))[2:]
            need(data, f"请填写审核记录第 {i} 节的数据行")
            for row in data:
                need(len(row) == width, f"审核记录第 {i} 节表格应有 {width} 列")
                for cell in row:
                    filled(cell, f"审核记录第 {i} 节")
            if i in (2, 3):
                found = set()
                for row in data:
                    key = re.match(r"^([A-Z]+)(?:\b|段|　|$)", row[0])
                    need(key and key[1] in sections, f"首列须以段号开头。请核对 {row[0]}")
                    found.add(key[1])
                need(found == set(sections), f"审核记录第 {i} 节未逐段覆盖")
            if i == 4:
                need(all("未复测" not in r[-1] and "未关闭" not in r[-1] for r in data),
                     "有退回项未复测或未关闭")
            record["记录" + str(i)] = fingerprint(section.encode("utf-8"))
        record["整包镜数"] = count

    def scenes(self):
        shots = sorted(self.common.glob("分镜_*.md"))
        need(shots, "缺少逐段分镜")
        listed = set(re.findall(r"(分镜_[^/\n)]+\.md)\)", self.main))
        need(listed == {p.name for p in shots}, "主文件的分镜索引与实际分镜文件不一致")
        checked = set()
        seen = set()
        for path in shots:
            key = path.stem.split("_")[1]
            need(re.fullmatch("[A-Z]+", key) and key not in seen, f"段号重复或不符合模板 {path.name}")
            seen.add(key)
            s = contents(path)
            for field in ("入场状态", "离场状态", "听觉转折", "段落定位"):
                values = re.findall(r"(?m)^- \*\*" + field + r"\*\*[ \t　]*(.*)$", s)
                need(len(values) == 1, f"{path.name} 缺少或重复 {field}")
                filled(values[0], path.name + " " + field)
            blocks = re.split(r"(?m)^###\s+([A-Z]+\d+)\s+", s)
            need(len(blocks) > 1, f"{path.name} 尚无按模板书写的镜头")
            for n, (sid, block) in enumerate(zip(blocks[1::2], blocks[2::2]), 1):
                need(sid == f"{key}{n}" and sid not in checked, f"核对镜号 {sid} 与顺序")
                checked.add(sid)
                for field in ("歌词", "排版", "画面元素", "人物立绘用法", "卡点与动机"):
                    m = re.findall(r"(?m)^- \*\*" + field + r"\*\*[ \t　]*(.*)$", block)
                    need(len(m) == 1, f"{sid} 缺少或重复 {field}")
                    filled(m[0], sid + " " + field)
        return sorted(seen), len(checked)

    def snapshot(self, stage, previous):
        record = {"规则": "2.1", "阶段": LABELS[stage], "前置签收": previous,
                  "审核": self.evidence(stage)}
        paths = []
        if stage == 1:
            folder = self.brief / "素材" / "音乐"
            text = filled(contents(folder / "音乐事件表.md"), "音乐事件表")
            need("乐段" in text and "事件" in text, "缺乐段或事件记录")
            paths = [p for p in folder.rglob("*") if p.is_file()]
            need(len(paths) >= 2, "需要音乐或校时证据附件")
            music = heading(self.main, "3").split("### 3.3")[0].strip()
            filled(music, "主文件 3.1 和 3.2 节")
            need("### 3.1" in music and "### 3.2" in music, "缺少主文件音乐材料或时间依据")
            record["音乐章"] = fingerprint(music.encode("utf-8"))
            check_links(self.entry, music, self.brief)
            paths.extend(self.check_inputs())
        elif stage == 2:
            text = filled(heading(self.main, "1"), "导演总览")
            need(all(k in text for k in ("全片构思", "必须保持", "由执行者设计")),
                 "补齐全片构思与创作边界")
            record["导演总览"] = fingerprint(text.encode("utf-8"))
        elif stage == 3:
            paths = [self.common / n for n in ("视觉与编排.md", "角色素材清单.md")]
            for p in paths:
                filled(contents(p), p.name)
            notes = re.findall(r"(?m)^素材核对[　 ]+(.+)$", self.review)
            need(len(notes) == 1 and re.match(
                r"^(冻结前未生成或采用新美术素材|提前试作已隔离并重新出题)[　 ，。、].+", notes[0]),
                "请如实记录冻结前素材核对和指定输入或隔离范围")
            record["素材核对"] = filled(notes[0], "素材核对")
        elif stage == 4:
            paths = [p for p in self.brief.rglob("*") if p.is_file()]
            for p in paths:
                if p.suffix.lower() == ".md":
                    s = filled(contents(p), p.name)
                    check_links(p, s, self.brief)
            for i in range(1, 8):
                filled(heading(self.main, str(i)), f"主文件第 {i} 节")
            record["段号"], record["镜数"] = self.scenes()
            previews = [p for p in (self.audit / "预演").rglob("*") if p.is_file()]
            need(any(p.suffix.lower() in (".mp4", ".webm", ".mkv", ".mov", ".html") for p in previews),
                 "缺少 审核/预演/ 下的全曲带声灰模预演")
            paths.extend(previews)
        else:
            self.review_tables(record)
            head = self.review.split("## 1")[0]
            filled(head, "审核记录抬头")
            need(re.search(r"方式[　 ]*(自审|独立复核)", head) and
                 re.search(r"结论[　 ]*通过", head), "注明自审或独立复核并填写整包结论")
            record["审核抬头"] = head.strip()
            paths.append(self.audit / "审核记录.md")
        record["文件"] = {p.relative_to(self.root).as_posix(): self.file(p) for p in paths}
        return record

    def path(self, index):
        return self.store / (f"阶段{index}.json" if index < 5 else "题面冻结.json")

    def advance(self, index, write=False):
        previous = ""
        for i in range(1, index + 1):
            p = self.path(i)
            if not p.exists() and (i < index or not write):
                raise Blocked(f"尚未签收 {i} {LABELS[i]}")
            current = self.snapshot(i, previous)
            if i == index and write:
                self.store.mkdir(exist_ok=True)
                if p.exists() and json.loads(contents(p))["快照"] == current:
                    print(f"{LABELS[i]} 未变化，沿用原记录")
                    break
                saved = {"时间": datetime.now(timezone.utc).isoformat(), "快照": current}
                if p.exists():
                    archive = self.store / "历史"
                    archive.mkdir(exist_ok=True)
                    (archive / (p.stem + "-" + digest_file(p) + ".json")).write_bytes(p.read_bytes())
                tmp = p.with_suffix(".tmp")
                tmp.write_text(canonical(saved), encoding="utf-8")
                tmp.replace(p)
                print("已签收 " + LABELS[i])
                break
            need(json.loads(contents(p))["快照"] == current,
                 f"{LABELS[i]} 的输入或审核已变化。从这里开始重审，再重签后续阶段。")
            previous = digest_file(p)
        if index == 5:
            print("题面已冻结，允许进入第 5 阶段。冻结摘要 " + digest_file(self.path(5)))
        elif write:
            print("仍在出题。不得生成美术或动作素材。")


def require_frozen(project):
    """在生成器调用模型前执行。若失败直接抛出异常，禁止继续。"""
    Gate(project).advance(5)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="项目路径，例如 项目/雨停之前")
    parser.add_argument("step", nargs="?", default="verify",
                        choices=("1", "2", "3", "4", "freeze", "verify", "run"))
    parser.add_argument("command", nargs=argparse.REMAINDER, help="run 后的本地程序与参数")
    args = parser.parse_args(argv)
    try:
        if args.step in ("verify", "run"):
            need(args.step == "run" or not args.command, "多余的命令参数")
            require_frozen(args.project)
            if args.step == "run":
                need(args.command, "请在 run 后写要启动的程序及参数")
                return subprocess.run(args.command, shell=False).returncode
        else:
            need(not args.command, "多余的命令参数")
            Gate(args.project).advance(5 if args.step == "freeze" else int(args.step), write=True)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print("禁止进入生产阶段。", error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
