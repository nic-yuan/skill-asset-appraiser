# AI 技能资产评估顾问（skill-asset-appraiser）

回答一个决策问题：**这个 Skill / Agent / 工具值不值得我花时间**。八维加权打分，综合分由脚本计算、任何人可复算，输出采纳或放弃的结论、最弱项影响和下一步行动。

不是「这个工具好棒」的介绍文，是「装不装、学不学、投不投」的判断书。

GitHub：<https://github.com/nic-yuan/skill-asset-appraiser>

[![ci](https://github.com/nic-yuan/skill-asset-appraiser/actions/workflows/ci.yml/badge.svg)](https://github.com/nic-yuan/skill-asset-appraiser/actions/workflows/ci.yml)

```text
八维 = 效果验证 25% + 对我的用处 25% + 权威性 10% + 机制清晰度 10%
      + 安全性 10% + 可落地性 10% + 生态潜力 5% + 设计启发 5%
```

| 综合分 | 结论 | 等级 |
|---|---|---|
| ≥ 8.5 | 强烈推荐，立即开始研究 / 使用 | S |
| ≥ 7.0 | 值得投入，安排时间深度评估 | A |
| ≥ 5.5 | 可以关注，等更成熟或更匹配时再考虑 | B |
| ≥ 4.0 | 一般，时间充裕时再看 | C |
| < 4.0 | 不值得花时间 | D |

## 位置与状态

| 角色 | 路径 |
|---|---|
| 真源（归档区） | `C:\Skill\skill-asset-appraiser\` |
| 生效区（dsh 扫描，rank 100） | `C:\Work\.dsh\skills\skill-asset-appraiser`（junction → 真源） |
| 历史快照 | `C:\Work\15-成果备份-20261201\05-WorkBuddy工作区\2026-10-26-11-53-43\skill-asset-appraiser\`（v1.1.0，未改动） |

## 快速开始

```powershell
# 自检环境（3 个正常例 + 4 个错误例）
python scripts\score_asset.py --selftest

# 用样例跑一份报告
python scripts\score_asset.py examples\sample-scores.json

# 机器可读（便于存档、批量汇总）
python scripts\score_asset.py examples\sample-scores.json --json --out result.json

# 两个对象横向对比
python scripts\score_asset.py a.json b.json
```

输入格式（`evidence` 可省：`verified` / `self_claimed` / `insufficient`）：

```json
{
  "name": "被评估对象",
  "source": "https://...",
  "evaluated_at": "2026-12-07",
  "perspective": "独立开发者",
  "dimensions": {
    "effectiveness": {"score": 8, "basis": "有对照实验，提升 30%", "evidence": "verified"},
    "utility": {"score": 7, "basis": "匹配现有工作流"},
    "credibility": {"score": 6, "basis": "有公开项目"},
    "clarity": {"score": 8, "basis": "文档完整可复现"},
    "safety": {"score": 7, "basis": "权限最小"},
    "feasibility": {"score": 6, "basis": "需装 1 个依赖"},
    "ecosystem": {"score": 5, "basis": "3 个月无提交"},
    "insight": {"score": 7, "basis": "验证门控可迁移"}
  }
}
```

## 结构

```text
skill-asset-appraiser/
├── SKILL.md                     # 技能入口：何时用、工作流、硬性约束、文件地图
├── README.md                    # 本文件
├── CHANGELOG.md                 # 版本与缺陷修复记录
├── AUDIT.md                     # 缺陷清单与优化建议（含复现方式）
├── LICENSE
├── references/
│   ├── rubric.md                # 八维 0-10 分档锚点、证据纪律、校准例
│   ├── report-template.md       # 报告固定骨架
│   └── provenance.md            # 出处、迁移记录、与旧版关系
├── scripts/
│   └── score_asset.py           # 加权计算 + 渲染 + 自检（权重唯一真源）
├── examples/
│   ├── sample-scores.json
│   └── example-report.md        # 教学样例（虚构对象）
├── tests/
│   ├── test_score_asset.py      # 单元 + CLI 行为
│   └── test_docs_consistency.py # 权重/阈值/版本不许漂移
└── workbuddy-expert/            # 原 WorkBuddy 专家包（可照原样打包上架）
```

## 设计原则

1. **可复算**：综合分只由脚本按固定权重算出；文档里的权重表由测试比对脚本常量，改一处必须改两处，否则测试失败。
2. **可追责**：每个维度必须附依据（`basis`），空依据直接报错；证据等级标 `verified / self_claimed / insufficient`，信息不足必须 ≤4 分。
3. **场景绑定**：占 25% 的「对我的用处」脱离使用者场景就是无效评估；没给视角时按默认视角先出结论，再邀请校准。
4. **结论要硬**：该说「不值得花时间」就说，但扣分理由必须写全；不承诺收益，不做安全背书。
5. **不因脚本失败而停摆**：脚本不可用时按 `Σ(维度分×权重)` 手工加权，并在报告头标注降级模式。

## 校验

```powershell
python scripts\score_asset.py --selftest
python -m unittest discover -s tests -v
```

## 与 WorkBuddy 专家包的关系

`workbuddy-expert/` 是 2026-10 的专家包（`plugin.json` + agent 人设 + 头像 + 自包含 SKILL.md），内部相对路径保持不变，可继续打包上传 WorkBuddy 平台。
DSH 版（本目录根）与它的权重、阈值、证据规则一致，由测试与 `--selftest` 双重校验。

## 许可

MIT，见 [LICENSE](LICENSE)。
