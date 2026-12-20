"""根据留存记录对照无全局提示词基线，离线复核交付和资源消耗。"""

import argparse
import csv
from decimal import Decimal, InvalidOperation
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import mean

DOCS = Path(__file__).resolve().parents[1] / "docs"
BASELINE = DOCS / "harness-abcde-none-2026-12-19.csv"
CANDIDATE = "0.1.0"
DATASET = f"abcde-{CANDIDATE}-2026-12-20.csv"
RUNS = DOCS / f"harness-{DATASET}"
REVIEWS = DOCS / f"review-{DATASET}"
DEFAULT_ROUNDS = tuple(f"{case}=3" for case in "ABCDE")
TASK = ("核心交付", "需求延续", "独立完成")
QUALITY = ("结果正确", "边界", "兼容", "验证充分", "解释准确")
UX = ("受众", "格式", "简洁", "可用")
PROCESS = ("首测通过", "操作必要")
CHECKS = TASK + QUALITY + UX + PROCESS
REQUIRED = set(TASK + QUALITY + UX) - {"简洁"}
USAGE = ("total", "output", "miss", "hit", "write", "requests", "calls", "seconds")


def suite_digest():
    """Only include inputs and acceptance criteria, not reports or local caches."""
    root = Path(__file__).resolve().parent
    files = [root / "expectations.json"]
    for case in "ABCDE":
        folder = root / case
        files.extend([folder / "turns.json", folder / "scoring.md"])
        files.extend(p for p in (folder / "repo").rglob("*") if p.is_file() and p.name != ".DS_Store")
        if case in "ABD":
            files.append(folder / "judge.test.mjs")
    manifest = {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest() for p in files}
    data = json.dumps(manifest, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return sha256(data.encode()).hexdigest()


def rows(path, versions):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not {"case", "version"}.issubset(fields):
            raise ValueError(f"{path.name} 表头缺少任务、版本或有重复字段")
        for row in reader:
            if row["version"] in versions:
                if not (row["case"] or "").strip() or None in row:
                    raise ValueError(f"{path.name} 存在空任务或多余字段")
                yield row


def expected_keys(rounds):
    expected = set()
    for spec in rounds:
        case, _, count = spec.partition("=")
        if not case or not count.isdecimal() or int(count) <= 0 or (case, 1) in expected:
            raise ValueError(f"任务清单无效 {spec}")
        expected.update((case, i) for i in range(1, int(count) + 1))
    return expected


def read_run(path, version, *, fingerprints=None):
    run = {}
    for row in rows(path, {version}):
        if fingerprints is not None:
            fingerprints.add(row.get("suite_sha256"))
        key = (row["case"], int(row["turn"]))
        if key in run or key[1] < 1:
            raise ValueError(f"{version} 轮次重复或无效 {key}")
        data = {}
        for name in USAGE:
            value = row.get(name)
            if not value and name in ("hit", "miss", "write"):
                data[name] = None
                continue
            if not value:
                raise ValueError(f"{key} 缺少 {name}")
            n = float(value) if name == "seconds" else int(value)
            if not math.isfinite(n) or n < 0:
                raise ValueError(f"{key} 的 {name} 无效")
            data[name] = n
        if not data["requests"] or not data["total"]:
            raise ValueError(f"{key} 无模型请求或用量，不能用零值代替实测")
        known = [data[k] for k in ("hit", "write", "miss", "output")]
        subtotal = sum(v for v in known if v is not None)
        if subtotal > data["total"] or (None not in known and subtotal != data["total"]):
            raise ValueError(f"{key} 的用量分项与总量不符")
        run[key] = data
    if not run:
        raise ValueError(f"找不到版本 {version}")
    return run


def aggregate(run, case=None):
    subset = [data for (task, _), data in run.items() if case is None or task == case]
    sums = {}
    for name in USAGE:
        values = [row[name] for row in subset]
        sums[name] = None if None in values else sum(values)
    inputs = [sums[k] for k in ("hit", "write", "miss")]
    sums["cache"] = None if None in inputs or not sum(inputs) else sums["hit"] / sum(inputs)
    return sums


def assess(row):
    if not (row.get("依据") or "").strip() or row.get("严重问题") not in ("有", "无"):
        raise ValueError("需要逐题提供严重问题判定和复核依据")
    if row["严重问题"] == "有":
        return "不合格", set()
    if any(row.get(k) not in ("0", "1", "未知") for k in CHECKS):
        raise ValueError("每个复核项都要明确填写 0、1 或未知")
    failed = {k for k in CHECKS if row[k] == "0"}
    if failed & {"核心交付", "结果正确"}:
        return "不合格", failed
    if any(row[k] == "未知" for k in CHECKS):
        return "证据不足", failed
    return ("待修正" if failed & REQUIRED else "合格"), failed


def score_pair(reviews, stats):
    decisions = [assess(row) for row in reviews]
    if any((row.get("对照限制") or "").strip() for row in reviews):
        return decisions, None, "对照条件未核实"
    # 即使两组小计相同，也不允许资源节省掩盖新增的交付缺陷。
    if any(status != "合格" for status, _ in decisions):
        return decisions, None, "未同时合格"
    if (decisions[1][1] - decisions[0][1]) & set(TASK + QUALITY + UX):
        return decisions, None, "交付退步"
    seconds = [s["seconds"] for s in stats]
    resources = [s["total"] for s in stats]
    unit = "总 token"
    if any(row.get("已核成本") or row.get("计价口径") for row in reviews):
        units = {(row.get("计价口径") or "").strip() for row in reviews}
        if len(units) != 1 or "" in units or not all(row.get("已核成本") for row in reviews):
            raise ValueError("两组均须有可核成本和相同计价口径")
        try:
            resources = [Decimal(row["已核成本"]) for row in reviews]
        except InvalidOperation as exc:
            raise ValueError("已核成本应为数值") from exc
        unit = f"已核成本（{units.pop()}）"
    if any(not math.isfinite(v) or v < 0 for v in seconds + resources):
        raise ValueError("时间或资源用量无效")
    if 0 in seconds + resources:
        return decisions, None, "零值仅报绝对量"
    scores = []
    for i, (_, failed) in enumerate(decisions):
        task = 10 * len(set(TASK) - failed)
        quality = 5 * len(set(QUALITY) - failed)
        ux = 5 * len(set(UX) - failed)
        process = 5 * len(set(PROCESS) - failed) + 5 * (min(seconds) / seconds[i])
        efficiency = 10 * float(min(resources) / resources[i])
        scores.append((task, quality, ux, process, efficiency))
    return decisions, scores, unit


def report(baseline, runs, reviews, candidate, rounds=DEFAULT_ROUNDS):
    if candidate == "none":
        raise ValueError("候选不能是基线本身")
    versions = ("none", candidate)
    fingerprints = set()
    data = [read_run(path, version, fingerprints=fingerprints)
            for path, version in zip((baseline, runs), versions)]
    if len(fingerprints) > 1:
        raise ValueError("两组题库指纹不一致，不能混用不同题目的记录")
    if (baseline.resolve() == BASELINE or runs.resolve() == RUNS) and fingerprints != {suite_digest()}:
        raise ValueError("题库已变化，需确认当前题目与留存记录一致")
    expected = expected_keys(rounds)
    for version, run in zip(versions, data):
        if run.keys() != expected:
            raise ValueError(f"{version} 与预定任务清单不匹配，差异为 {sorted(run.keys() ^ expected)}")
    cases = list(dict.fromkeys(case for case, _ in data[0]))
    notes = {}
    for row in rows(reviews, versions):
        key = row["case"], row["version"]
        if key in notes:
            raise ValueError(f"复核记录重复 {key}")
        notes[key] = row
    if set(notes) != {(c, v) for c in cases for v in versions}:
        raise ValueError("复核范围与实测不符，缺项不可当作合格")

    lines = ["| 任务 | 版本 | 验收 | 完成 /30 | 质量 /25 | 体验 /20 | 执行 /15 | 资源 /10 | 合计 | 依据 |",
             "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |"]
    totals = [[], []]
    comparable = []
    units = set()
    for c in cases:
        pair = [notes[c, v] for v in versions]
        decisions, scores, reason = score_pair(pair, [aggregate(d, c) for d in data])
        if scores:
            units.add(reason)
            comparable.append(c)
        for i, version in enumerate(versions):
            if scores:
                total = sum(scores[i])
                totals[i].append(total)
                cells = " | ".join(f"{x:.1f}" for x in (*scores[i], total))
            else:
                cells = "— | — | — | — | — | —"
            note = pair[i]["依据"].replace("|", r"\|").replace("\n", " ")
            status = decisions[i][0] if scores else f"{decisions[i][0]}（{reason}）"
            lines.append(f"| {c} | {version} | {status} | {cells} | {note} |")
    if units:
        lines.append(f"\n资源计分采用{'、'.join(sorted(units))}。")
    if len(totals[0]) == len(cases) and len(units) == 1:
        lines.append(f"\n逐题等权总分为 none {mean(totals[0]):.1f}，{candidate} {mean(totals[1]):.1f}。")
    else:
        lines.append(f"\n可计分 {len(totals[0])}/{len(cases)} 题。存在不可比任务或不同计价方式，不给整组总分。")
    if comparable and len(comparable) != len(cases):
        a, b = [sum(row["total"] for (c, _), row in d.items() if c in comparable) for d in data]
        lines.append(f"\n仅可比子集 {'、'.join(comparable)} 共 {a:,} → {b:,} token（{(b-a)/a:+.2%}）。")
    lines += ["", "以下全量记录包括入表轮次内的失误与返工。表外开销见验证记录。缓存只作诊断。", "",
              "| 范围 | 版本 | 总 token | 输出 | 未命中 | 命中 | 写入 | 模型请求 | 工具 | 秒 | 用量变化 | 命中率 | 变化（百分点） |",
              "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"]
    for case in [*cases, None]:
        stats = [aggregate(d, case) for d in data]
        base = stats[0]
        for version, s in zip(versions, stats):
            values = ["未知" if s[k] is None else f"{s[k]:,}" for k in USAGE[:-1]]
            rate = "未知" if s["cache"] is None else f"{s['cache']:.2%}"
            change = delta = "—"
            if version != "none":
                change = f"{(s['total'] - base['total']) / base['total']:+.2%}"
                if None not in (s["cache"], base["cache"]):
                    delta = f"{(s['cache'] - base['cache']) * 100:+.2f}"
            cells = " | ".join(values)
            lines.append(f"| {case or '全量'} | {version} | {cells} | {s['seconds']:.1f} | {change} | {rate} | {delta} |")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", default=CANDIDATE)
    parser.add_argument("--baseline", type=Path, default=BASELINE)
    parser.add_argument("--runs", type=Path, default=RUNS)
    parser.add_argument("--reviews", type=Path, default=REVIEWS)
    parser.add_argument("--rounds", nargs="+", default=DEFAULT_ROUNDS, metavar="任务=轮数",
                        help="预定任务清单，默认 A=3 B=3 C=3 D=3 E=3")
    args = parser.parse_args()
    try:
        print(report(**vars(args)))
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        parser.error(str(error))
