---
name: skill-appraisal
display_name: 技能资产评估
display_name_en: Skill Appraisal
description: 用八维加权模型评估 AI 技能、Agent 与工具值不值得投入时间，输出可复算综合分与采纳或放弃建议。当用户问「这个技能值不值得装」「要不要学这个工具」「帮我评估一下这个 Skill」「两个同类技能选哪个」「这个 Agent 靠谱吗」时使用
description_zh: 八维加权评估 AI 技能与工具，综合分由脚本计算保证可复算。适用「值不值得装」「要不要学」「两个选哪个」「这个靠谱吗」等选型决策
description_en: Eight-dimension weighted appraisal of AI skills, agents and tools, with a reproducible score. Use when the user asks whether to install, learn, adopt or compare a skill or tool
examples_zh:
- "用八维模型给这个技能打分，告诉我要不要装"
- "对比这几个同类技能，给出选型建议"
- "按标准模板出一份技能评估报告"
examples_en:
- "Score this skill with the eight-dimension model and tell me whether to install it"
- "Compare these competing skills and recommend one"
- "Produce a standard appraisal report for this skill"
version: 1.1.0
author: "espre"
allowed-tools: Read, Grep, Glob, Bash, WebSearch, WebFetch
---

# 技能资产评估

当用户需要判断某个 AI 技能、Agent 或工具值不值得投入时间时，按本流程执行。

## 八维与权重（固定）

| 维度 | 权重 |
|---|---|
| 效果验证 | 25% |
| 对我的用处 | 25% |
| 作者权威性 | 10% |
| 核心机制清晰度 | 10% |
| 安全性 | 10% |
| 可落地性 | 10% |
| 生态潜力 | 5% |
| 设计启发 | 5% |

## 评分标准要点

- **效果验证**：有对照实验/可复现数据得高分；仅有宣传口径或自述得低分
- **对我的用处**：必须结合用户实际角色与场景；脱离场景不给高分
- **作者权威性**：顶级机构/有同行评审得高分；匿名或无过往成果得低分
- **核心机制清晰度**：原理透明、有文档可复现得高分；只有概念口号得低分
- **安全性**：权限索取最小化得高分；过度授权、来源不明得低分
- **可落地性**：依赖少、成本低得高分；需要大量配置或额外付费得低分
- **生态潜力**：社区活跃、持续维护得高分；孤立项目得低分
- **设计启发**：有可迁移的设计思想得高分；只是功能堆砌得低分

## 决策参考线

| 综合分 | 建议 |
|---|---|
| ≥ 8.5 | 强烈推荐，立即开始研究 / 使用 |
| 7.0 – 8.4 | 值得投入，安排时间深度评估 |
| 5.5 – 6.9 | 可以关注，等更成熟或更匹配时再考虑 |
| 4.0 – 5.4 | 一般，时间充裕时再看 |
| < 4.0 | 不值得花时间 |

## 执行步骤

1. 直接开始评估。若用户未说明角色与场景，**不得停下来反问**——先按可推断的默认视角（如「通用 AI 使用者 / 独立开发者」）做完八维评估，报告中写明「默认视角：XXX」，末尾再邀请补充以校准占 25% 的「对我的用处」
2. 收集事实：来源、机制、效果数据、权限与依赖、社区状况
3. 逐维打分，每维附一句依据
4. **调用脚本计算总分**。按下节「脚本调用」定位并执行 `score_asset.py`；若脚本确实不可用，按 `Σ(维度分 × 权重)` 手工加权，并在报告开头标注「降级模式：脚本不可用，综合分为手工加权计算，可用脚本复算」。**不得因脚本问题不产出结论**
5. 对照决策参考线给出建议，指出最强项与最弱项
6. 给最多 3 条具体可执行的下一步行动

## 脚本调用（按此顺序执行，不要假设当前目录）

脚本可能被安装在任意位置，**不要直接写 `python scripts/score_asset.py`**，先按下面三步定位：

```bash
# 1. 定位脚本：三层兜底。禁止对 $HOME 做无深度限制的全盘 find——沙箱会因超时被 SIGTERM 杀掉
SCRIPT=""
for c in "scripts/score_asset.py" "./skills/skill-appraisal/scripts/score_asset.py"; do
  [ -f "$c" ] && SCRIPT="$c" && break
done
[ -z "$SCRIPT" ] && SCRIPT=$(find "$HOME/.workbuddy" -maxdepth 7 -name "score_asset.py" 2>/dev/null | head -1)
[ -z "$SCRIPT" ] && SCRIPT=$(find "$HOME" -maxdepth 4 -name "score_asset.py" 2>/dev/null | head -1)

# 2. 选择可用的 Python 解释器（优先 python3，缺失则回落 python）
PY=$(command -v python3 || command -v python)

# 3. 计算总分
"$PY" "$SCRIPT" scores.json
```

也可从标准输入读入：`cat scores.json | "$PY" "$SCRIPT" -`

**任何一步失败都不要中断任务**：先跑 `"$PY" "$SCRIPT" --selftest` 确认脚本自身可用；仍不可用时按权重手工加权并在报告中标注降级模式。

输入 JSON：

```json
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
```

维度键名支持中文：效果验证 / 对我的用处 / 作者权威性 / 核心机制清晰度 / 安全性 / 可落地性 / 生态潜力 / 设计启发。

## 硬性约束

1. 每个维度的评分必须附依据，不允许只给数字
2. 总分必须由脚本计算，不得手工计算或微调
3. 信息不足时标注〔信息不足〕并按低分处理，不得给中间分糊弄
4. 安全性评分是初步判断，不等于安全审计
