#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 技能资产八维加权评估 —— score_asset.py v2.0.0

方法论真源：../references/rubric.md（八维 0-10 分档锚点 + 固定权重 + 决策参考线）。
综合分只由本脚本计算，保证可复算；本文件是权重的唯一真源，文档表格由测试校验一致。

用法:
    python score_asset.py scores.json              单对象：输出 Markdown 评估表
    python score_asset.py a.json b.json            多对象：输出横向对比表
    cat scores.json | python score_asset.py -      从标准输入读入
    python score_asset.py scores.json --json       机器可读输出（便于批量/二次计算）
    python score_asset.py scores.json --out r.md   结果写入文件（UTF-8）
    python score_asset.py --weights                打印权重表
    python score_asset.py --selftest               内置自检（无需任何输入）
    python score_asset.py --version | --help

输入格式:
    {
      "name": "被评估对象",
      "source": "https://...",              # 可选：来源
      "evaluated_at": "2026-12-07",         # 可选：评估日期
      "perspective": "独立开发者",           # 可选：评估视角（校准「对我的用处」）
      "dimensions": {
        "effectiveness": {"score": 8, "basis": "有对照实验，提升 30%", "evidence": "verified"},
        "utility":       {"score": 7, "basis": "..."},
        ...
      }
    }

    evidence 可选，取值 verified / self_claimed / insufficient
    （也接受：可核验 / 自述未验证 / 信息不足）。省略时不做证据校验。

退出码: 0 成功 / 1 输入数据有误 / 2 用法或 IO 错误
"""

import argparse
import json
import sys
import unicodedata

VERSION = "2.0.0"
SCHEMA_VERSION = "2.0"

# ---------------------------------------------------------------- 常量（唯一真源）

# (键名, 中文名, 权重, 判定问题)
DIMENSIONS = (
    ("effectiveness", "效果验证", 0.25, "有没有真实、可复现的效果数据，而不是宣传口径"),
    ("utility", "对我的用处", 0.25, "对使用者当前场景有没有用，而不是「听起来有用」"),
    ("credibility", "作者权威性", 0.10, "谁做的，有无过往成果或机构/同行背书"),
    ("clarity", "核心机制清晰度", 0.10, "原理能不能说清、能不能复现"),
    ("safety", "安全性", 0.10, "权限索取是否过度，有无恶意或不可控行为风险"),
    ("feasibility", "可落地性", 0.10, "实施成本、依赖、学习门槛"),
    ("ecosystem", "生态潜力", 0.05, "社区活跃度与长期维护预期"),
    ("insight", "设计启发", 0.05, "有没有值得迁移的设计思想"),
)
KEYS = tuple(d[0] for d in DIMENSIONS)
LABELS = {d[0]: d[1] for d in DIMENSIONS}
WEIGHTS = {d[0]: d[2] for d in DIMENSIONS}
QUESTIONS = {d[0]: d[3] for d in DIMENSIONS}

CN_KEYS = {
    "效果验证": "effectiveness", "效果": "effectiveness",
    "对我的用处": "utility", "用处": "utility", "对我": "utility",
    "作者权威性": "credibility", "权威性": "credibility", "作者": "credibility",
    "核心机制清晰度": "clarity", "机制清晰度": "clarity", "清晰度": "clarity",
    "安全性": "safety", "安全": "safety",
    "可落地性": "feasibility", "落地性": "feasibility", "可落地": "feasibility",
    "生态潜力": "ecosystem", "生态": "ecosystem",
    "设计启发": "insight", "启发": "insight",
}

# 决策参考线（源自框架 v1.0，权重与阈值改动必须同步 rubric.md 并跑测试）
DECISION_LINES = (
    (8.5, "强烈推荐，立即开始研究 / 使用", "S"),
    (7.0, "值得投入，安排时间深度评估", "A"),
    (5.5, "可以关注，等更成熟或更匹配时再考虑", "B"),
    (4.0, "一般，时间充裕时再看", "C"),
    (0.0, "不值得花时间", "D"),
)

EVIDENCE_LABELS = {
    "verified": "可核验",
    "self_claimed": "自述未验证",
    "insufficient": "信息不足",
}
EVIDENCE_ALIASES = {
    "verified": "verified", "可核验": "verified", "已核验": "verified",
    "self_claimed": "self_claimed", "自述未验证": "self_claimed",
    "自述": "self_claimed", "未验证": "self_claimed",
    "insufficient": "insufficient", "信息不足": "insufficient", "不足": "insufficient",
}
# 证据等级与分数的硬性一致规则（依据 rubric.md「证据纪律」）
INSUFFICIENT_MAX = 4.0          # 信息不足：不得高于 4 分
SELF_CLAIMED_EFFECT_MAX = 6.0   # 效果验证仅有自述：不得高于 6 分

USAGE = """AI 技能资产八维加权评估 —— score_asset.py v%s

用法:
  python score_asset.py scores.json            单对象评估（Markdown）
  python score_asset.py a.json b.json          多对象横向对比
  cat scores.json | python score_asset.py -    从标准输入读入
  python score_asset.py scores.json --json     机器可读 JSON
  python score_asset.py scores.json --out r.md 写入文件（UTF-8）
  python score_asset.py --weights              打印权重表
  python score_asset.py --selftest             离线自检
  python score_asset.py --help | --version

输入 JSON:
{
  "name": "被评估对象",
  "source": "https://...",
  "evaluated_at": "2026-12-07",
  "perspective": "独立开发者",
  "dimensions": {
    "effectiveness": {"score": 8, "basis": "有对照实验", "evidence": "verified"},
    "utility":       {"score": 7, "basis": "..."},
    "credibility":   {"score": 6, "basis": "..."},
    "clarity":       {"score": 8, "basis": "..."},
    "safety":        {"score": 7, "basis": "..."},
    "feasibility":   {"score": 6, "basis": "..."},
    "ecosystem":     {"score": 5, "basis": "..."},
    "insight":       {"score": 8, "basis": "..."}
  }
}

维度键名支持中文：效果验证 / 对我的用处 / 作者权威性 / 核心机制清晰度 /
安全性 / 可落地性 / 生态潜力 / 设计启发。每维 0-10 分。
evidence 可选：verified / self_claimed / insufficient。

退出码: 0 成功 / 1 输入数据有误 / 2 用法或 IO 错误
""" % VERSION


class InputError(Exception):
    """输入数据不合法（退出码 1）。"""


# ---------------------------------------------------------------- 输出工具

def prepare_stdout(mode="auto"):
    """决定输出编码与进度条字符集，避免 Windows 控制台/管道乱码或崩溃。

    现象（2026-12-07 本机实测）：PowerShell 5.1 的 [Console]::OutputEncoding 是
    UTF-8，但 Python 的 stdout 编码是 GBK（代码页 936）。Python 写 GBK 字节、上层按
    UTF-8 解码 → 全表乱码；写 █/░ 则直接 UnicodeEncodeError。

    策略：
      auto（默认）：非终端（管道、被 Agent 捕获）→ UTF-8；真终端 → 用原生编码。
      utf-8 / native：显式强制。
    编码实在编不出方块字符时，进度条降级为 #/-（返回 False）。
    """
    if mode not in ("auto", "utf-8", "native"):
        raise ValueError("未知编码模式 %r" % mode)
    use_utf8 = mode == "utf-8" or (mode == "auto" and not sys.stdout.isatty())
    if use_utf8:
        still_ok = True
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (AttributeError, ValueError, OSError):
                still_ok = False
        if still_ok:
            return True

    enc = getattr(sys.stdout, "encoding", None) or "ascii"
    try:
        "效果验证".encode(enc)
    except (LookupError, UnicodeEncodeError):
        for stream in (sys.stdout, sys.stderr):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (AttributeError, ValueError, OSError):
                return False
        enc = "utf-8"
    try:
        "█░".encode(enc)
        return True
    except (LookupError, UnicodeEncodeError):
        return False


def display_width(text):
    """按东亚宽度计算显示宽度，保证中文表格对齐。"""
    width = 0
    for ch in text:
        width += 2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1
    return width


def pad(text, width):
    return text + " " * max(0, width - display_width(text))


def escape_cell(text):
    """转义 Markdown 表格里会破坏结构的字符。"""
    if text is None:
        return "—"
    text = str(text).replace("\r\n", " ").replace("\n", " ").replace("\r", " ")
    text = text.replace("|", "\\|")
    text = text.strip()
    return text or "—"


def bar(score, width=10, unicode_ok=True):
    filled = int(round(score / 10.0 * width))
    filled = max(0, min(width, filled))
    on, off = ("█", "░") if unicode_ok else ("#", "-")
    return on * filled + off * (width - filled)


# ---------------------------------------------------------------- 校验与计算

def normalize_key(key):
    key = str(key).strip()
    if key in WEIGHTS:
        return key
    lowered = key.lower()
    if lowered in WEIGHTS:
        return lowered
    return CN_KEYS.get(key)


def normalize_evidence(value):
    if value is None:
        return None
    raw = str(value).strip()
    if not raw:
        return None
    key = EVIDENCE_ALIASES.get(raw) or EVIDENCE_ALIASES.get(raw.lower())
    if key is None:
        raise InputError(
            "无法识别的证据等级 %r；可用值：verified / self_claimed / insufficient"
            "（或 可核验 / 自述未验证 / 信息不足）" % raw)
    return key


def parse_dimensions(dims_raw, allow_empty_basis=False):
    if not isinstance(dims_raw, dict) or not dims_raw:
        raise InputError("缺少 dimensions 字段（对象），且不能为空")

    scores, warnings = {}, []
    for raw_key, val in dims_raw.items():
        key = normalize_key(raw_key)
        if key is None:
            raise InputError("无法识别的维度 %r；可用键名见 --weights" % raw_key)
        if isinstance(val, dict):
            raw_score = val.get("score")
            basis = val.get("basis", "")
            evidence = normalize_evidence(val.get("evidence"))
        else:
            raw_score, basis, evidence = val, "", None
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            raise InputError("维度 %s 的分数 %r 不是数字" % (LABELS[key], raw_score))
        if not (0 <= score <= 10):  # NaN 也会落到这里
            raise InputError("维度 %s 的分数 %s 超出 0-10 范围" % (LABELS[key], score))
        if not allow_empty_basis and not str(basis).strip():
            raise InputError(
                "维度 %s 缺少 basis 评分依据；没有依据的分数不可复算。"
                "确需留空请加 --allow-empty-basis" % LABELS[key])
        if evidence == "insufficient" and score > INSUFFICIENT_MAX:
            raise InputError(
                "维度 %s 标为「信息不足」却给了 %.1f 分；信息不足按 ≤%.0f 分处理"
                "（rubric.md 证据纪律）" % (LABELS[key], score, INSUFFICIENT_MAX))
        if evidence == "self_claimed" and key == "effectiveness" and score > SELF_CLAIMED_EFFECT_MAX:
            warnings.append(
                "效果验证仅有作者自述却给了 %.1f 分（建议 ≤%.0f）" % (score, SELF_CLAIMED_EFFECT_MAX))
        if key in scores:
            raise InputError("维度 %s 重复出现（中文键与英文键指向同一维度）" % LABELS[key])
        scores[key] = {"score": score, "basis": str(basis).strip(), "evidence": evidence}

    missing = [k for k in KEYS if k not in scores]
    if missing:
        raise InputError("缺少维度：%s" % "、".join(LABELS[m] for m in missing))
    return scores, warnings


def total_of(scores):
    return round(sum(scores[k]["score"] * WEIGHTS[k] for k in KEYS), 6)


def decision_of(total):
    for threshold, text, _grade in DECISION_LINES:
        if total >= threshold:
            return text
    return DECISION_LINES[-1][1]


def grade_of(total):
    for threshold, _text, grade in DECISION_LINES:
        if total >= threshold:
            return grade
    return DECISION_LINES[-1][2]


def make_result(data, allow_empty_basis=False):
    if not isinstance(data, dict):
        raise InputError("输入 JSON 顶层必须是对象")
    scores, warnings = parse_dimensions(data.get("dimensions"), allow_empty_basis)
    total = total_of(scores)
    ranked = sorted(KEYS, key=lambda k: (scores[k]["score"], -WEIGHTS[k]))
    weakest = ranked[0]
    strongest = ranked[-1]
    return {
        "schema_version": SCHEMA_VERSION,
        "name": str(data.get("name") or "未命名对象"),
        "source": data.get("source"),
        "evaluated_at": data.get("evaluated_at"),
        "perspective": data.get("perspective"),
        "dimensions": {
            k: {
                "label": LABELS[k],
                "score": scores[k]["score"],
                "weight": WEIGHTS[k],
                "contribution": round(scores[k]["score"] * WEIGHTS[k], 6),
                "basis": scores[k]["basis"],
                "evidence": scores[k]["evidence"],
            }
            for k in KEYS
        },
        "total": round(total, 2),
        "grade": grade_of(total),
        "decision": decision_of(total),
        "strongest": {"key": strongest, "label": LABELS[strongest], "score": scores[strongest]["score"]},
        "weakest": {"key": weakest, "label": LABELS[weakest], "score": scores[weakest]["score"]},
        "warnings": warnings,
        "generator": "score_asset.py %s" % VERSION,
    }


# ---------------------------------------------------------------- 渲染

def render_markdown(result, unicode_ok=True):
    name = escape_cell(result["name"])
    lines = ["## 八维评估：%s" % name, ""]
    meta = []
    if result.get("source"):
        meta.append("- 来源：%s" % escape_cell(result["source"]))
    if result.get("evaluated_at"):
        meta.append("- 评估日期：%s" % escape_cell(result["evaluated_at"]))
    if result.get("perspective"):
        meta.append("- 评估视角：%s" % escape_cell(result["perspective"]))
    if meta:
        lines.extend(meta + [""])

    lines.append("| 维度 | 得分 | 权重 | 加权贡献 | 证据等级 | 评分依据 |")
    lines.append("|---|---|---|---|---|---|")
    for k in KEYS:
        d = result["dimensions"][k]
        evidence = EVIDENCE_LABELS.get(d["evidence"], "未标注") if d["evidence"] else "未标注"
        lines.append("| %s | %.1f / 10 | %d%% | %.2f | %s | %s |" % (
            d["label"], d["score"], round(d["weight"] * 100), d["contribution"],
            evidence, escape_cell(d["basis"])))
    lines.append("")
    lines.append("- **加权综合分：%.2f / 10**（等级 %s）" % (result["total"], result["grade"]))
    lines.append("- **决策建议：%s**" % result["decision"])
    lines.append("- **最强项**：%s %.1f　｜　**最弱项**：%s %.1f" % (
        result["strongest"]["label"], result["strongest"]["score"],
        result["weakest"]["label"], result["weakest"]["score"]))
    lines.append("")
    lines.append("### 维度分布")
    lines.append("")
    lines.append("```")
    for k in KEYS:
        d = result["dimensions"][k]
        lines.append("%s %s %.1f" % (
            pad(d["label"], 16), bar(d["score"], unicode_ok=unicode_ok), d["score"]))
    lines.append("```")
    lines.append("")
    for warn in result["warnings"]:
        lines.append("> ⚠️ %s" % warn)
    if result["warnings"]:
        lines.append("")
    lines.append("> 综合分由 score_asset.py %s 按固定权重计算，可复算："
                 "`python score_asset.py <输入文件>`" % VERSION)
    return "\n".join(lines)


def render_compare(results, unicode_ok=True):
    names = [escape_cell(r["name"]) for r in results]
    lines = ["## 横向对比：%s" % " vs ".join(names), ""]
    header = "| 维度 | " + " | ".join(names) + " |"
    lines.append(header)
    lines.append("|---|" + "---|" * len(names))
    for k in KEYS:
        row = [result["dimensions"][k]["label"] for result in results[:1]][0]
        cells = ["%.1f" % r["dimensions"][k]["score"] for r in results]
        lines.append("| %s | %s |" % (row, " | ".join(cells)))
    lines.append("| **加权综合分** | %s |" % " | ".join("**%.2f**" % r["total"] for r in results))
    lines.append("| 决策建议 | %s |" % " | ".join(escape_cell(r["decision"]) for r in results))
    lines.append("")
    best = max(results, key=lambda r: r["total"])
    worst = min(results, key=lambda r: r["total"])
    gap = best["total"] - worst["total"]
    lines.append("- **领先**：%s（%.2f），领先 %s %.2f 分" % (
        best["name"], best["total"], worst["name"], gap))
    if gap < 0.3:
        lines.append("- ⚠️ 差距 %.2f < 0.3，落在评分噪声内：不要仅凭总分选型，"
                     "改看最弱项是否会直接卡住你的场景" % gap)
    lines.append("")
    for r in results:
        lines.append("- %s：最弱项 %s %.1f" % (
            r["name"], r["weakest"]["label"], r["weakest"]["score"]))
    lines.append("")
    lines.append("> 对比由 score_asset.py %s 计算；各对象必须使用同一评估视角，否则「对我的用处」不可比。" % VERSION)
    return "\n".join(lines)


def weights_markdown():
    lines = ["## 八维权重（脚本为唯一真源）", "",
             "| 维度 | 键名 | 权重 | 判定问题 |", "|---|---|---|---|"]
    for k, label, weight, question in DIMENSIONS:
        lines.append("| %s | `%s` | %d%% | %s |" % (label, k, round(weight * 100), question))
    lines.append("")
    lines.append("| 综合分 | 建议 | 等级 |")
    lines.append("|---|---|---|")
    for threshold, text, grade in DECISION_LINES:
        lines.append("| ≥ %.1f | %s | %s |" % (threshold, text, grade))
    return "\n".join(lines)


# ---------------------------------------------------------------- 输入

def load_json(raw, origin):
    try:
        return json.loads(raw)
    except ValueError as exc:
        raise InputError("%s 不是合法 JSON（%s）" % (origin, exc))


def decode_bytes(raw):
    """按 UTF-8(BOM) → GB18030 顺序解码。

    PowerShell 5.1 管道给子进程的字节是 UTF-8，而 Python 的 stdin 编码却是
    cp936；直接读 sys.stdin.read() 会把中文变乱码。这里统一读原始字节再解码。
    """
    for encoding in ("utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def read_stdin_text():
    if hasattr(sys.stdin, "buffer"):
        return decode_bytes(sys.stdin.buffer.read())
    return sys.stdin.read()


def read_inputs(paths):
    """返回 [(origin, data)]。paths 为 ['-'] 时读 stdin。"""
    if paths == ["-"]:
        raw = read_stdin_text()
        if not raw.strip():
            raise InputError("标准输入为空")
        return [("标准输入", load_json(raw, "标准输入"))]

    out = []
    for path in paths:
        try:
            with open(path, "rb") as handle:
                raw_bytes = handle.read()
        except FileNotFoundError:
            raise IOError("找不到文件 %s" % path)
        except OSError as exc:
            raise IOError("读取 %s 失败：%s" % (path, exc))
        out.append((path, load_json(decode_bytes(raw_bytes), path)))
    return out


# ---------------------------------------------------------------- 自检

SELFTEST_CASES = (
    (
        "标准样例应得 7.10 / 值得投入 / A",
        {"name": "自检样例", "dimensions": {
            "effectiveness": {"score": 8, "basis": "有对照实验数据"},
            "utility": {"score": 7, "basis": "与当前场景相关"},
            "credibility": {"score": 6, "basis": "作者有公开成果"},
            "clarity": {"score": 8, "basis": "机制有文档可复现"},
            "safety": {"score": 7, "basis": "权限索取最小化"},
            "feasibility": {"score": 6, "basis": "依赖较少"},
            "ecosystem": {"score": 5, "basis": "社区一般"},
            "insight": {"score": 8, "basis": "有可迁移设计思想"},
        }},
        7.10, "A",
    ),
    (
        "全 8.5 应命中「强烈推荐」边界",
        {"name": "边界样例", "dimensions": {
            k: {"score": 8.5, "basis": "边界"} for k in KEYS}},
        8.5, "S",
    ),
    (
        "中文键名应被识别",
        {"name": "中文键样例", "dimensions": {
            "效果验证": {"score": 5, "basis": "少量案例"},
            "对我的用处": {"score": 5, "basis": "一般"},
            "作者权威性": {"score": 5, "basis": "个人"},
            "核心机制清晰度": {"score": 5, "basis": "可读"},
            "安全性": {"score": 5, "basis": "无风险记录"},
            "可落地性": {"score": 5, "basis": "需配置"},
            "生态潜力": {"score": 5, "basis": "小"},
            "设计启发": {"score": 5, "basis": "一般"},
        }},
        5.0, "C",
    ),
)

SELFTEST_ERRORS = (
    ("缺维度应报错", {"name": "x", "dimensions": {"effectiveness": {"score": 8, "basis": "b"}}}),
    ("越界应报错", {"name": "x", "dimensions": {
        k: {"score": 11, "basis": "b"} for k in KEYS}}),
    ("缺依据应报错", {"name": "x", "dimensions": {
        k: {"score": 5} for k in KEYS}}),
    ("信息不足却给 7 分应报错", {"name": "x", "dimensions": dict(
        (k, {"score": 7 if k == "effectiveness" else 5, "basis": "b",
             "evidence": "insufficient"}) for k in KEYS)}),
)


def selftest():
    prepare_stdout()
    failures = 0
    print("### 自检模式：使用内置样例，不代表任何真实评估结论\n")
    for label, data, expect_total, expect_grade in SELFTEST_CASES:
        try:
            result = make_result(data)
        except InputError as exc:
            print("FAIL  %s（意外报错：%s）" % (label, exc))
            failures += 1
            continue
        ok = abs(result["total"] - expect_total) < 1e-9 and result["grade"] == expect_grade
        print("%s  %s -> %.2f / %s / %s" % (
            "PASS" if ok else "FAIL", label, result["total"], result["grade"], result["decision"]))
        failures += 0 if ok else 1

    for label, data in SELFTEST_ERRORS:
        try:
            make_result(data)
        except InputError:
            print("PASS  %s -> 已按预期报错" % label)
        else:
            print("FAIL  %s -> 未报错" % label)
            failures += 1

    text = render_markdown(make_result(SELFTEST_CASES[0][1]))
    for token in ("加权综合分", "最强项", "维度分布", "可复算"):
        if token not in text:
            print("FAIL  输出缺少「%s」" % token)
            failures += 1
    cmp_text = render_compare([make_result(d) for _, d, _, _ in SELFTEST_CASES])
    if "横向对比" not in cmp_text:
        print("FAIL  对比模式渲染失败")
        failures += 1

    print("\n### 自检%s（失败 %d 项，版本 %s）" % ("通过" if failures == 0 else "失败", failures, VERSION))
    return 0 if failures == 0 else 1


# ---------------------------------------------------------------- CLI

def build_parser():
    parser = argparse.ArgumentParser(
        prog="score_asset.py",
        description="AI 技能资产八维加权评估（综合分由本脚本计算，可复算）",
        epilog="示例: python score_asset.py scores.json --json",
        add_help=True,
    )
    parser.add_argument("inputs", nargs="*", metavar="JSON",
                        help="评估输入文件；多个文件=横向对比；- 表示标准输入")
    parser.add_argument("--json", action="store_true", help="输出 JSON（机器可读）")
    parser.add_argument("--out", metavar="FILE", help="结果写入文件（UTF-8）")
    parser.add_argument("--allow-empty-basis", action="store_true",
                        help="允许 basis 留空（默认禁止）")
    parser.add_argument("--weights", action="store_true", help="打印权重与决策线")
    parser.add_argument("--encoding", choices=("auto", "utf-8", "native"), default="auto",
                        help="输出编码：auto=管道用 UTF-8 / 终端用原生编码（默认）")
    parser.add_argument("--selftest", "--self-test", dest="selftest", action="store_true",
                        help="离线自检")
    parser.add_argument("--version", action="version", version="score_asset.py %s" % VERSION)
    return parser


def main(argv=None):
    prepare_stdout("auto")  # argparse 的 --help 在 parse_args 里就会打印，必须先行
    parser = build_parser()
    args = parser.parse_args(argv)
    unicode_ok = prepare_stdout(args.encoding)

    if args.selftest:
        return selftest()
    if args.weights:
        print(weights_markdown())
        return 0

    if not args.inputs:
        if sys.stdin.isatty():
            parser.print_help()
            return 0
        raw = read_stdin_text()
        if not raw.strip():
            parser.print_help()
            return 0
        try:
            data = load_json(raw, "标准输入")
            results = [make_result(data, args.allow_empty_basis)]
        except InputError as exc:
            sys.stderr.write("输入错误：%s\n" % exc)
            return 1
    else:
        if args.inputs.count("-") > 1 or ("-" in args.inputs and len(args.inputs) > 1):
            sys.stderr.write("用法错误：- 只能单独使用\n")
            return 2
        try:
            loaded = read_inputs(args.inputs)
            results = [make_result(data, args.allow_empty_basis) for _, data in loaded]
        except InputError as exc:
            sys.stderr.write("输入错误：%s\n" % exc)
            return 1
        except IOError as exc:
            sys.stderr.write("读取错误：%s\n" % exc)
            return 2

    if args.json:
        payload = results[0] if len(results) == 1 else {
            "schema_version": SCHEMA_VERSION,
            "objects": results,
            "winner": max(results, key=lambda r: r["total"])["name"],
            "generator": "score_asset.py %s" % VERSION,
        }
        output = json.dumps(payload, ensure_ascii=False, indent=2)
    elif len(results) == 1:
        output = render_markdown(results[0], unicode_ok=unicode_ok)
    else:
        output = render_compare(results, unicode_ok=unicode_ok)

    if args.out:
        try:
            with open(args.out, "w", encoding="utf-8") as handle:
                handle.write(output + "\n")
        except OSError as exc:
            sys.stderr.write("写入错误：%s\n" % exc)
            return 2
    sys.stdout.write(output + "\n")

    for result in results:
        for warn in result["warnings"]:
            sys.stderr.write("警告：%s\n" % warn)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
