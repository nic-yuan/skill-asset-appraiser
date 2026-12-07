#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""AI 技能资产八维加权评估。

方法论来源：《Skill 分析评估框架 v1.0》
八维加权，综合分由脚本计算，保证可复算。

用法:
    python score_asset.py scores.json
    cat scores.json | python score_asset.py -

输入格式:
{
  "name": "被评估对象名称",
  "dimensions": {
    "effectiveness": {"score": 8, "basis": "有对照实验，提升 30%"},
    "utility":      {"score": 7, "basis": "..."},
    "credibility":  {"score": 6, "basis": "..."},
    "clarity":      {"score": 8, "basis": "..."},
    "safety":       {"score": 7, "basis": "..."},
    "feasibility":  {"score": 6, "basis": "..."},
    "ecosystem":    {"score": 5, "basis": "..."},
    "insight":      {"score": 8, "basis": "..."}
  }
}

维度键名也可用中文: 效果验证 / 对我的用处 / 作者权威性 / 核心机制清晰度 /
安全性 / 可落地性 / 生态潜力 / 设计启发
"""

import json
import sys

WEIGHTS = {
    "effectiveness": 0.25,   # 效果验证
    "utility": 0.25,         # 对我的用处
    "credibility": 0.10,     # 作者权威性
    "clarity": 0.10,         # 核心机制清晰度
    "safety": 0.10,          # 安全性
    "feasibility": 0.10,     # 可落地性
    "ecosystem": 0.05,       # 生态潜力
    "insight": 0.05,         # 设计启发
}

LABELS = {
    "effectiveness": "效果验证",
    "utility": "对我的用处",
    "credibility": "作者权威性",
    "clarity": "核心机制清晰度",
    "safety": "安全性",
    "feasibility": "可落地性",
    "ecosystem": "生态潜力",
    "insight": "设计启发",
}

CN_KEYS = {
    "效果验证": "effectiveness",
    "对我的用处": "utility",
    "用处": "utility",
    "作者权威性": "credibility",
    "权威性": "credibility",
    "核心机制清晰度": "clarity",
    "机制清晰度": "clarity",
    "安全性": "safety",
    "可落地性": "feasibility",
    "落地性": "feasibility",
    "生态潜力": "ecosystem",
    "生态": "ecosystem",
    "设计启发": "insight",
    "启发": "insight",
}

# 决策参考线（源自框架 v1.0）
DECISION_LINES = [
    (8.5, "强烈推荐，立即开始研究 / 使用"),
    (7.0, "值得投入，安排时间深度评估"),
    (5.5, "可以关注，等更成熟或更匹配时再考虑"),
    (4.0, "一般，时间充裕时再看"),
    (0.0, "不值得花时间"),
]


def normalize(key):
    key = key.strip()
    if key in WEIGHTS:
        return key
    return CN_KEYS.get(key)


def decision(total):
    for threshold, text in DECISION_LINES:
        if total >= threshold:
            return text
    return DECISION_LINES[-1][1]


def grade(total):
    if total >= 9.0:
        return "S"
    if total >= 8.0:
        return "A"
    if total >= 6.5:
        return "B"
    if total >= 5.0:
        return "C"
    return "D"


def bar(score, width=10):
    filled = int(round(score / 10 * width))
    return "█" * filled + "░" * (width - filled)


def evaluate(data):
    dims_raw = data.get("dimensions")
    if not dims_raw:
        sys.stderr.write("错误：缺少 dimensions 字段\n")
        return None, 1

    scores = {}
    for raw_key, val in dims_raw.items():
        key = normalize(raw_key)
        if key is None:
            sys.stderr.write("错误：无法识别的维度 %s\n" % raw_key)
            return None, 1
        if isinstance(val, dict):
            s, basis = val.get("score"), val.get("basis", "")
        else:
            s, basis = val, ""
        try:
            s = float(s)
        except (TypeError, ValueError):
            sys.stderr.write("错误：维度 %s 的分数不是数字\n" % raw_key)
            return None, 1
        if not (0 <= s <= 10):
            sys.stderr.write("错误：维度 %s 的分数 %s 超出 0-10 范围\n" % (raw_key, s))
            return None, 1
        scores[key] = (s, basis)

    missing = [k for k in WEIGHTS if k not in scores]
    if missing:
        sys.stderr.write("错误：缺少维度 %s\n" % "、".join(LABELS[m] for m in missing))
        return None, 1

    total = sum(scores[k][0] * WEIGHTS[k] for k in WEIGHTS)
    name = data.get("name", "未命名对象")

    out = []
    out.append("## 八维评估：%s\n" % name)
    out.append("| 维度 | 得分 | 权重 | 加权贡献 | 评分依据 |")
    out.append("|---|---|---|---|---|")
    for k in WEIGHTS:
        s, basis = scores[k]
        out.append("| %s | %.1f / 10 | %d%% | %.2f | %s |" % (
            LABELS[k], s, round(WEIGHTS[k] * 100), s * WEIGHTS[k], basis or "—"))
    out.append("")
    out.append("- **加权综合分：%.2f / 10**（等级 %s）" % (total, grade(total)))
    out.append("- **决策建议：%s**" % decision(total))

    ranked = sorted(scores.items(), key=lambda kv: kv[1][0])
    strongest = ranked[-1]
    weakest = ranked[0]
    out.append("- **最强项**：%s %.1f　｜　**最弱项**：%s %.1f" % (
        LABELS[strongest[0]], strongest[1][0], LABELS[weakest[0]], weakest[1][0]))
    out.append("")
    out.append("### 维度分布\n")
    out.append("```")
    for k in WEIGHTS:
        s, _ = scores[k]
        out.append("%-14s %s %.1f" % (LABELS[k], bar(s), s))
    out.append("```")
    out.append("")
    out.append("> 综合分由 skills/skill-appraisal/scripts/score_asset.py "
               "按固定权重计算，可复算。")

    return "\n".join(out), 0


USAGE = """AI 技能资产八维加权评估 —— score_asset.py

用法:
    python score_asset.py scores.json      从文件读入
    cat scores.json | python score_asset.py -   从标准输入读入
    python score_asset.py --selftest       用内置样例自检（无需任何输入）
    python score_asset.py --help           显示本帮助

输入 JSON 格式:
{
  "name": "被评估对象",
  "dimensions": {
    "effectiveness": {"score": 8, "basis": "有对照实验"},
    "utility":      {"score": 7, "basis": "..."},
    "credibility":  {"score": 6, "basis": "..."},
    "clarity":      {"score": 8, "basis": "..."},
    "safety":       {"score": 7, "basis": "..."},
    "feasibility":  {"score": 6, "basis": "..."},
    "ecosystem":    {"score": 5, "basis": "..."},
    "insight":      {"score": 8, "basis": "..."}
  }
}

维度键名支持中文：效果验证 / 对我的用处 / 作者权威性 / 核心机制清晰度 /
安全性 / 可落地性 / 生态潜力 / 设计启发。每维 0-10 分。

退出码: 0 成功 / 1 输入数据有误 / 2 无法读取输入
"""

SELFTEST_SAMPLE = {
    "name": "自检样例（示例技能）",
    "dimensions": {
        "effectiveness": {"score": 8, "basis": "有对照实验数据"},
        "utility": {"score": 7, "basis": "与当前场景相关"},
        "credibility": {"score": 6, "basis": "作者有公开成果"},
        "clarity": {"score": 8, "basis": "机制有文档可复现"},
        "safety": {"score": 7, "basis": "权限索取最小化"},
        "feasibility": {"score": 6, "basis": "依赖较少"},
        "ecosystem": {"score": 5, "basis": "社区一般"},
        "insight": {"score": 8, "basis": "有可迁移设计思想"},
    },
}


def selftest():
    """离线自检：用内置样例跑完整流程，无需外部输入。"""
    print("### 自检模式：使用内置样例，不代表任何真实评估结论\n")
    text, code = evaluate(SELFTEST_SAMPLE)
    if text:
        print(text)
    print("\n### 自检%s（退出码 %d）" % ("通过" if code == 0 else "失败", code))
    return code


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)

    if argv and argv[0] in ("-h", "--help", "help", "-?", "?"):
        print(USAGE)
        return 0

    if argv and argv[0] in ("--selftest", "--self-test", "selftest"):
        return selftest()

    if not argv:
        if sys.stdin.isatty():
            # 无参数且无交互：打印用法后正常退出，绝不挂起等待输入
            print(USAGE)
            return 0
        raw = sys.stdin.read()
        if not raw.strip():
            # 无参数且标准输入为空：按用法错误处理，打印用法后正常退出
            print(USAGE)
            return 0
        try:
            data = json.loads(raw)
        except ValueError as e:
            sys.stderr.write("输入错误：标准输入不是合法 JSON（%s）\n" % e)
            print(USAGE)
            return 2
    elif argv[0] == "-":
        raw = sys.stdin.read()
        if not raw.strip():
            print(USAGE)
            return 0
        try:
            data = json.loads(raw)
        except ValueError as e:
            sys.stderr.write("输入错误：标准输入不是合法 JSON（%s）\n" % e)
            return 2
    else:
        try:
            with open(argv[0], "r", encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            sys.stderr.write("输入错误：找不到文件 %s\n" % argv[0])
            print(USAGE)
            return 2
        except ValueError as e:
            sys.stderr.write("输入错误：%s 不是合法 JSON（%s）\n" % (argv[0], e))
            return 2

    text, code = evaluate(data)
    if text:
        print(text)
    return code


if __name__ == "__main__":
    sys.exit(main())
