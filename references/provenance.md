# 出处与迁移记录

## 1. 这个技能从哪来

| 时间 | 事件 | 位置 |
|---|---|---|
| 2026-10-26 | 在 WorkBuddy 工作区创建专家包 `skill-asset-appraiser` v1.0.0（AI Skill 资产评估师） | `C:\Work\15-成果备份-20261201\05-WorkBuddy工作区\2026-10-26-11-53-43\skill-asset-appraiser\` |
| 2026-10-28 | 平台驳回；定位到两处缺陷：工作流强制反问、脚本 `--help` 返回 1 | 同上 `.workbuddy\memory\2026-10-28.md` |
| 2026-10-29 | 整改为 v1.1.0：删除强制反问、脚本四态、`find` 定位、降级模式、换头像；沙箱实测通过 | 同上 |
| 2026-12-07 | 迁入 `C:\Skill` 并重写为 v2.0.0（DSH 技能形态 + 工程化） | `C:\Skill\skill-asset-appraiser\` |
| 2026-12-07 | 发布到 GitHub（公开仓库，含 CI） | <https://github.com/nic-yuan/skill-asset-appraiser> |

方法论出处：《Skill 分析评估框架 v1.0》（2026-06-07），原始文件在
`C:\Work\30-技术资产\Skill研发方法论\Skill分析评估框架.md`（238 行，八维 + 权重 + 决策线 + 报告模板）。
该文件还被其他技能引用，**不移动、不改写**；本技能把其中的锚点整理进 `references/rubric.md`，并注明来源。

## 2. 迁移原则

1. **备份快照不动**：`15-成果备份-20261201` 是历史快照，原包留在原处，仅复制，不删除、不改写。删掉快照里的东西等于破坏备份。
2. **单一真源**：`C:\Skill\skill-asset-appraiser\` 是唯一真源。`C:\Work\.dsh\skills\skill-asset-appraiser` 是指向它的 junction，不存第二份。
3. **相关材料归位**：原包的专家外壳（`agents/`、`.codebuddy-plugin/`、`avatars/`）整体放进 `workbuddy-expert/`，保持其内部相对路径不变（`plugin.json` 用相对路径引用 agent 与 skills），因此该子目录可原样打包上传 WorkBuddy。
4. **Work 树不复制第二份技能代码**：避免「改了 A 忘了 B」。Work 侧只保留索引与出处信息。

## 3. 与旧版的关系

| 版本 | 形态 | 状态 |
|---|---|---|
| v1.0.0 | WorkBuddy 专家包 | 历史，见备份快照 |
| v1.1.0 | WorkBuddy 专家包（整改版） | 保留在 `workbuddy-expert/`，可在平台继续上架 |
| v2.0.0 | DSH 技能 + 专家包双形态 | 当前真源 |

v2.0.0 的 `SKILL.md` 与 `workbuddy-expert/skills/skill-appraisal/SKILL.md` 内容不同步是**有意为之**：
前者面向 DSH 的渐进披露（引用 `references/`），后者是 WorkBuddy 平台上架用的自包含版本。
两者的权重、决策线、证据规则一致，由 `tests/test_docs_consistency.py` 与 `--selftest` 双重校验。

## 4. 相关但未搬入的材料

| 材料 | 位置 | 为什么不搬 |
|---|---|---|
| 《Skill 分析评估框架 v1.0》 | `C:\Work\30-技术资产\Skill研发方法论\` | 被多个技能/文档引用，搬走会造成断链 |
| 历史评估样例（Understand-Anything 深度评估等） | `C:\Work\30-技术资产\Coze技能管理\技能评估\` | 属评估产出而非技能本体；格式为旧模板，仅作参考 |
| SkillOpt 标准版评估报告 | `C:\Work\30-技术资产\Coze技能管理\` | 同上，是报告样例不是技能组件 |
| WorkBuddy 工作区记忆（驳回诊断） | `15-成果备份-20261201\...\.workbuddy\memory\` | 属平台运营记录，已在第 1 节摘要 |

## 5. 复现与校验

```powershell
# 1) 脚本自检（3 个正常例 + 4 个错误例）
python C:\Skill\skill-asset-appraiser\scripts\score_asset.py --selftest

# 2) 单元测试 + 文档一致性
python -m unittest discover -s C:\Skill\skill-asset-appraiser\tests -v

# 3) 技能可发现性
powershell -NoProfile -ExecutionPolicy Bypass -File C:\Work\_dev\dsh-dev\scripts\check-skills.ps1
```
