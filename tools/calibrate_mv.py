"""比较两份隔离的 MV 观察记录。Python 3.9+，不计算成片分。"""

import argparse
import hashlib
import json
import math
import re
import statistics
from collections import Counter
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "评审" / "校准" / "C26.json"
LABELS = {"通过": "+", "未过": "-", "待核": "?"}
TIME = re.compile(r"(?<!\d)(\d{1,3}):([0-5]\d(?:\.\d+)?)(?!\d)")
DIGEST = re.compile("[0-9a-f]{64}")
# 首轮清单已经冻结。对应关系出自同批的相邻档复验说明，不按片名推断。
PARTNERS = {"C26-X": {"A1": "M2", "M2": "A1", "S1": "N1", "N1": "S1"}}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"重复字段 {key}")
        result[key] = value
    return result


def read(path):
    data = json.loads(Path(path).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    require(isinstance(data, dict), f"{path} 须是 JSON 对象")
    return data


def canonical_hash(obj):
    text = json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def finite(n):
    return type(n) in (int, float) and math.isfinite(n)


def plan_ok(plan):
    require(plan["schema"] == 1 and plan["batch"] and plan["condition"] and plan["scale"], "缺批次或条件")
    require(DIGEST.fullmatch(plan["scale_sha256"]), "量表摘要无效")
    tests = plan["criteria"]
    require(isinstance(tests, list) and tests and len(set(tests)) == len(tests)
            and all(re.fullmatch("[A-J]([1-9]|10)", k) for k in tests), "检查项重复或不合法")
    require(isinstance(plan["films"], dict) and plan["films"], "缺片目")
    if plan["batch"] in PARTNERS:
        require(set(plan["films"]) == set(PARTNERS[plan["batch"]]), "同功能对照片目不完整")
    seen = set()
    for code, spec in plan["films"].items():
        require(re.fullmatch("[A-Z][A-Z0-9]{1,11}", code), f"片码不合法 {code}")
        require(spec["name"] and spec["source"] and spec["group"] in ("训练", "保留"), f"{code} 缺来源或分组")
        require(finite(spec["duration"]) and spec["duration"] > 0, f"{code} 时长不合法")
        sha = spec["sha256"]
        require(DIGEST.fullmatch(sha) and sha not in seen, f"{code} 版本摘要无效或重复收片")
        seen.add(sha)


def evidence(value, duration, field, minimum=1):
    require(isinstance(value, str) and value.strip(), f"{field} 缺证据")
    stamps = {int(m) * 60 + float(s) for m, s in TIME.findall(value)}
    require(len(stamps) >= minimum and max(stamps) <= duration + .5 and
            not re.search(r"\d+:[6-9]\d", value), f"{field} 时码缺失或越界")
    require(len(re.sub(r"[\W_\d]", "", TIME.sub("", value))) >= 3, f"{field} 只有时码")


def compare_evidence(record, code, plan):
    """普通、困难都要有两部片各自的时码，不能复用同一个起点。"""
    partner = PARTNERS.get(plan["batch"], {}).get(code)
    if partner is None:
        return
    item = record.get("comparison")
    require(isinstance(item, dict) and item.get("other") == partner, f"{code} 需与 {partner} 同组对照")
    for field, film in (("self", code), ("other", partner)):
        times = []
        for kind in ("regular", "hard"):
            line = item.get(kind)
            require(isinstance(line, dict) and isinstance(line.get("judgment"), str)
                    and line["judgment"].strip(), f"{code} 缺 {kind} 对照判断")
            value = line.get(field)
            evidence(value, plan["films"][film]["duration"], f"{code} 对照 {kind} / {film}")
            minute, second = TIME.search(value).groups()
            times.append(60 * int(minute) + float(second))
        require(times[0] != times[1], f"{code} 对照中 {film} 普通与困难起点相同")


def validate_record(record, code, plan):
    duration = plan["films"][code]["duration"]
    require(record["code"] == code, f"{code} 片码不符")
    for key in ("regular", "hard", "returns", "counter"):
        evidence(record[key], duration, f"{code} {key}", 2 if key == "returns" else 1)
    require(isinstance(record["limit"], str) and record["limit"].strip(), f"{code} 未写限制")
    peak = record["peak"]
    require(peak is None or (finite(peak) and 0 <= peak <= duration), f"{code} 主峰越界")
    require(set(record["checks"]) == set(plan["criteria"]), f"{code} 检查项与计划不符")
    compare_evidence(record, code, plan)
    for key, entry in record["checks"].items():
        require(entry["verdict"] in LABELS, f"{code} {key} 判定不合法")
        evidence(entry["evidence"], duration, f"{code} {key}")


def pack(plan, manifest, folder):
    """仅取成对判定和峰值绝对差。目录及评语不复制到输出。"""
    plan_ok(plan)
    digest = canonical_hash(plan)
    require(manifest["plan"] == digest, "片目、条件或量表版本不符")
    output = {"plan": digest, "parts": []}
    used = set()
    seen = set()
    for part in manifest["parts"]:
        left, right = [(folder / part[key]).resolve() for key in ("left", "right")]
        require(left != right and not {left, right} & seen, "同一目录不能算作不同评委会话")
        seen.update((left, right))
        block = {}
        for code in part["codes"]:
            require(code in plan["films"] and code not in used, f"计划外或重复片码 {code}")
            used.add(code)
            records, first = [], []
            for root in (left, right):
                note = (root / (code + "-first.md")).read_text(encoding="utf-8-sig").strip()
                require(note, f"{code} 缺首轮原件")
                if plan["batch"] in PARTNERS:
                    more = (root / (code + "-notes.md")).read_text(encoding="utf-8-sig").strip()
                    require(more and more != note, f"{code} 缺单独复看笔记")
                first.append(note)
                record = read(root / (code + ".json"))
                validate_record(record, code, plan)
                records.append(record)
            x, y = records
            require(first[0] != first[1] and x != y, f"{code} 两份首轮或复看完全相同，核查独立性")
            pairs = {k: "".join(LABELS[r["checks"][k]["verdict"]] for r in records)
                     for k in plan["criteria"]}
            peaks = x["peak"], y["peak"]
            block[code] = {"pairs": pairs, "peak_gap": None if None in peaks else round(abs(peaks[0] - peaks[1]), 5)}
        output["parts"].append(block)
    validate_pairs(plan, output)
    return output


def validate_pairs(plan, dataset):
    plan_ok(plan)
    require(set(dataset) == {"plan", "parts"} and isinstance(dataset["parts"], list),
            "公开记录只能包含计划摘要与分组数据")
    require(dataset["plan"] == canonical_hash(plan), "汇总与计划摘要不符")
    seen = set()
    for block in dataset["parts"]:
        require(isinstance(block, dict) and block, "空会话组")
        groups = set()
        for code, row in block.items():
            require(code in plan["films"] and code not in seen, f"错片或重复片码 {code}")
            seen.add(code)
            groups.add(plan["films"][code]["group"])
            require(set(row) == {"pairs", "peak_gap"}, f"{code} 公开数据中含多余字段")
            delta = row["peak_gap"]
            require(delta is None or (finite(delta) and 0 <= delta <= plan["films"][code]["duration"]),
                    f"{code} 峰值差无效")
            require(set(row["pairs"]) == set(plan["criteria"]) and
                    all(re.fullmatch(r"[+?-]{2}", pair) for pair in row["pairs"].values()),
                    f"{code} 判断缺失或不合法")
        require(len(groups) == 1, "训练和保留分组须分别封存")
    missing = set(plan["films"]) - seen
    require(not missing, f"缺片 {sorted(missing)}")


def div(a, b):
    return round(a / b, 6) if b else None


def agreement(pairs):
    c = Counter(pairs)
    require(all(re.fullmatch(r"[+?-]{2}", key) for key in c), "成对判断不合法")
    a, b, h, d = (c[k] for k in ("++", "+-", "-+", "--"))
    n, total = a + b + h + d, sum(c.values())
    expect_num = (a+b)*(a+h) + (h+d)*(b+d)
    return {
        "计划": total, "共同可判": n, "一方待核": total-n-c["??"], "双方待核": c["??"],
        "同过": a, "仅甲过": b, "仅乙过": h, "同未过": d,
        "覆盖率": div(n, total), "一致率": div(a+d, n),
        "通过一致": div(2*a, 2*a+b+h), "未过一致": div(2*d, 2*d+b+h),
        "kappa": div(n*(a+d)-expect_num, n*n-expect_num),
    }


def group_stats(rows, criteria):
    def flatten(skip=None):
        return (pair for code, row in rows.items() if code != skip for pair in row["pairs"].values())

    peaks = [r["peak_gap"] for r in rows.values() if r["peak_gap"] is not None]
    loo = [agreement(flatten(k))["一致率"] for k in rows]
    valid = [n for n in loo if n is not None]
    return {
        "部数": len(rows), "汇总": agreement(flatten()),
        "有双峰标记的部数": len(peaks), "缺峰值对的部数": len(rows)-len(peaks),
        "主峰绝对差中位秒": statistics.median(peaks) if peaks else None,
        "逐片剔除可算次数": len(valid),
        "逐片剔除一致率范围": [min(valid), max(valid)] if valid else None,
        "分条": {k: agreement(r["pairs"][k] for r in rows.values()) for k in criteria},
        "分片": {k: agreement(r["pairs"].values()) for k, r in rows.items()},
    }


def report(plan, dataset):
    validate_pairs(plan, dataset)
    result = {}
    for idx, block in enumerate(dataset["parts"], 1):
        group = plan["films"][next(iter(block))]["group"]
        result[f"{group}·会话组{idx}"] = group_stats(block, plan["criteria"])
    for group in ("训练", "保留"):
        rows = {k: v for block in dataset["parts"] for k, v in block.items()
                if plan["films"][k]["group"] == group}
        if rows:
            result[group] = group_stats(rows, plan["criteria"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, default=DEFAULT)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("digest")
    capture = sub.add_parser("pack")
    capture.add_argument("manifest", type=Path)
    capture.add_argument("output", type=Path)
    check = sub.add_parser("report")
    check.add_argument("dataset", type=Path)
    check.add_argument("--full", action="store_true")
    args = parser.parse_args()
    try:
        plan = read(args.plan)
        plan_ok(plan)
        if args.cmd == "digest":
            print(canonical_hash(plan))
        elif args.cmd == "pack":
            data = pack(plan, read(args.manifest), args.manifest.resolve().parent)
            with args.output.open("x", encoding="utf-8", newline="\n") as out:
                json.dump(data, out, ensure_ascii=False, indent=2, allow_nan=False)
                out.write("\n")
            print("已核对两份记录。公开前另查授权、实际看片和会话隔离。")
        else:
            stats = report(plan, read(args.dataset))
            if not args.full:
                stats = {k: {a: b for a, b in row.items() if a not in ("分条", "分片")}
                         for k, row in stats.items()}
            print(json.dumps(stats, ensure_ascii=False, indent=2, allow_nan=False))
    except (OSError, KeyError, ValueError, TypeError, AttributeError, OverflowError) as exc:
        parser.error(f"拒绝汇总，请核对输入。{exc}")


if __name__ == "__main__":
    main()
