# Skill 资产评估师（skill-asset-appraiser）

用《Skill 分析评估框架 v1.0》的八维加权模型，评估 AI 技能、Agent 与工具值不值得投入时间，输出可复算的综合分、明确的采纳或放弃建议，以及下一步行动。

## 包结构

```
skill-asset-appraiser/
├── .codebuddy-plugin/
│   └── plugin.json              专家配置与市场展示信息
├── avatars/
│   └── expert.png               512×512 头像（评分仪表盘）
├── agents/
│   └── skill-asset-appraiser.md 角色人设、八维模型、工作流与硬性约束
├── skills/
│   └── skill-appraisal/         内嵌技能
│       ├── SKILL.md
│       └── scripts/score_asset.py
└── README.md
```

## 八维模型（权重固定）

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

综合分 = Σ(维度分 × 权重)，由 `skills/skill-appraisal/scripts/score_asset.py` 计算，不允许手工相加。

## 决策参考线

| 综合分 | 建议 |
|---|---|
| ≥ 8.5 | 强烈推荐，立即开始研究 / 使用 |
| 7.0 – 8.4 | 值得投入，安排时间深度评估 |
| 5.5 – 6.9 | 可以关注，等更成熟或更匹配时再考虑 |
| 4.0 – 5.4 | 一般，时间充裕时再看 |
| < 4.0 | 不值得花时间 |

## 三条设计原则

1. **可复算**：综合分由脚本按固定权重算出，用户能自己验算
2. **可追责**：每个维度的分数必须附一句依据，不允许只给数字
3. **区分「有用」与「对我有用」**：「对我的用处」占 25%，脱离用户场景的评估是失职

## 分类

`categoryId: 04-DataAI`（数据智能）

## 自检

包内脚本支持离线自检，无需任何输入即可验证运行环境是否正常：

```bash
PY=$(command -v python3 || command -v python)
"$PY" skills/skill-appraisal/scripts/score_asset.py --selftest
```

退出码 0 表示脚本可用。脚本同时支持 `--help` 查看用法。
