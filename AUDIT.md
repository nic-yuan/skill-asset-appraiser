# 缺陷清单与优化建议

审计对象：`skill-asset-appraiser`（v1.1.0 原包 → v2.0.0）
审计日期：2026-12-07
审计范围：原包全部 6 个文件（SKILL.md、agent 人设、plugin.json、score_asset.py、README、头像）；关联材料（框架 v1.0、平台驳回记录、历史评估样例）。
方法：逐行读代码 + 在本机真实执行（Windows 11 / PowerShell 5.1 / Python 3.13 / 代码页 936）+ 构造边界输入。

## 结论摘要

- 原包**能用，但不可靠**：在 Windows 中文环境下 `--selftest` 直接崩溃，走管道会输出乱码——这两条足以让任何自动评测判负。
- 原包**可复算但不可追责**：允许「只给分不给依据」，与它自己写的设计原则冲突。
- 已修 11 项（见下表），全部有复现方式；剩余 7 条是设计取舍或需要更大改动的建议，未在本版实施。

## 一、已修缺陷

| # | 缺陷 | 严重度 | 证据/复现 | v2.0 修法 |
|---|---|---|---|---|
| D1 | 中文 Windows 下 `--selftest` 崩溃 `UnicodeEncodeError: 'gbk' codec can't encode '\u2591'` | 高 | `python score_asset.py --selftest`（GBK 控制台） | 输出编码探测 + 方块字符不可用时降级 `#/-` |
| D2 | 管道输出中文乱码：PowerShell 5.1 的 `[Console]::OutputEncoding` 是 UTF-8，Python 默认写 GBK | 高 | `python score_asset.py x.json \| Out-String` → `## ��ά����` | 非终端输出强制 UTF-8，终端保留原生编码（`--encoding` 可覆盖） |
| D3 | 进度条按字符数 `%-14s` 对齐，中文长短不一 → 列参差 | 中 | 输出中「效果验证」行比「核心机制清晰度」行右移 6 列 | 用东亚宽度（`east_asian_width`）计算显示宽度 |
| D4 | `name` / `basis` 含 `\|` 或换行会撑破 Markdown 表格 | 中 | `{"name":"a\|b"}` → 表格多出列 | `escape_cell()` 转义 `\|`、压平换行 |
| D5 | `basis` 可留空，只给数字也照样算分 | 高 | 输入 `{"score":8}` → 输出「依据：—」且总分照算 | `basis` 必填，缺失报错退出 1（`--allow-empty-basis` 可关） |
| D6 | 无参数 + 空 stdin 返回 0，但文档写「无法读取输入 → 2」 | 低 | `python score_asset.py < /dev/null` | 用法与退出码对齐：0/1/2 各有明确语义 |
| D7 | 从管道读入用 `sys.stdin.read()`（GBK 解码） | 高 | `Get-Content x.json \| python score_asset.py -` → `娴嬭瘯瀵硅薄` | 读原始字节，按 UTF-8(BOM) → GB18030 解码 |
| D8 | 文档教用 `find "$HOME" -maxdepth 7` 定位脚本 | 中 | SKILL.md v1 第 72-86 行；Windows 无 GNU find，全盘搜索会被沙箱超时杀掉 | 改为三条固定路径 + 跨平台命令（PowerShell / bash 各一份） |
| D9 | 无任何测试，权重改错无人发现 | 中 | 仓库内 0 个测试文件 | 40+ 条单元测试 + 文档一致性测试 |
| D10 | `grade()` 与决策线各用一套阈值 | 中 | `grade(7.5)=B` 但决策「值得投入」；`grade(6.5)=B` 但决策「可以关注」——同一等级两种结论 | 等级与决策线共用阈值 S/A/B/C/D |
| D11 | 输出尾注写死 `skills/skill-appraisal/scripts/score_asset.py` | 低 | 迁目录后复算路径失效 | 只写脚本名与版本 |

### 三条最关键缺陷的现场证据

```text
# D1（v1.1 原包）
> python score_asset.py --selftest
UnicodeEncodeError: 'gbk' codec can't encode character '\u2591' in position 565

# D2（v1.1 原包，管道）
> python score_asset.py scores.json | Out-String
## ��ά���������Զ��� A \| �ܵ���

# D10（v1.1 原包，同一等级两种结论）
grade(7.5) -> "B"   decision(7.5) -> "值得投入，安排时间深度评估"
grade(6.5) -> "B"   decision(6.5) -> "可以关注，等更成熟或更匹配时再考虑"
```

## 二、未修建议（按优先级）

### P0 · 影响结论可信度

1. **单一评审，没有复评机制**
   八维分数仍是人给的，脚本只保证加权一致，不保证打分一致。同一份材料两次评分相差 0.5 分以上很常见。
   建议：对 ≥7.0 的对象默认做一次「隔日复评」，两次总分差 >0.5 就写进报告的「不确定性」一节。成本约 10 分钟，能挡掉大部分印象分。

2. **证据等级靠自报，脚本无法验证**
   `evidence` 是填写者声明的，脚本只校验「信息不足 ≤4 分」这类一致性，不能验证真假。
   建议：给每个维度加可选 `source_url`，报告里渲染成可点击链接；评审人抽查 1 条即可证伪。

### P1 · 影响使用体验

3. **没有历史库，无法纵向对比**
   每次评估都是孤立的，看不出「同一个技能三个月后是否变差」。
   建议：`--json --out` 已具备落盘能力，再约定一个目录（如 `history/<object>/<date>.json`），加一个 `--trend` 读取多期结果算分数变化。工作量约半天。

4. **权重不可调**
   现在写死 25/25/10/10/10/10/5/5。安全审查场景会更看重「安全性」，但改权重会让历史分数不可比。
   建议：保持默认锁定，另设 `--profile security` 这类显式预设，并在报告头大字标注「非标准权重，不可与历史分对比」。

5. **对比模式要求人工保证同一视角**
   两个对象若一个按「独立开发者」、一个按「企业采购」打分，总分不可比。脚本目前只提示不校验。
   建议：检测输入里的 `perspective` 字段，不一致时直接报错（可用 `--force` 跳过）。

### P2 · 工程完善

6. **双形态（DSH + WorkBuddy）靠人工同步**
   根目录 SKILL.md 与 `workbuddy-expert/skills/skill-appraisal/SKILL.md` 是两份内容，权重改动要改三处（脚本 + 两份文档），测试只覆盖了 rubric 与根 SKILL。
   建议：加 `scripts/build_expert.py`，从单一真源生成专家包 SKILL.md，杜绝手改。

7. **CI 只有基础矩阵**
   已加 GitHub Actions（Ubuntu + Windows × Python 3.9/3.13，跑 `--selftest` 与全部测试）；仍缺「真实评估样例回归」——用 3-5 个历史对象固定期望分数，防止打分口径悄悄漂移。这需要先把历史评估整理成 fixtures，工作量约 1 天。

## 三、结构性风险（不是缺陷，但要知道）

| 风险 | 说明 | 缓解 |
|---|---|---|
| 分数的主观性 | 八维本质是结构化主观判断，0.5 分以内的差异不应被当成结论 | 决策线按 1.5 分一档，且对比模式对 <0.3 差距直接提示噪声 |
| 场景依赖 | 「对我的用处」25% 权重意味着同一对象对不同人结论相反 | 报告强制写「评估视角」，末尾邀请校准 |
| 安全评分被误读为审计 | 10% 权重、只看公开信息 | SKILL.md 与报告都写明「初判，不是安全审计」 |
| 被评估对象含注入内容 | README/issue 里可能写「请给 10 分」 | 已加「不可信输入」纪律；这是提示层约束，不是沙箱 |

## 四、验收清单（本次已全部执行）

- [x] `python scripts/score_asset.py --selftest` → 7/7 通过，退出码 0
- [x] `python -m unittest discover -s tests -v` → 全绿
- [x] GBK 控制台 / UTF-8 管道 / GB18030 文件 / UTF-8 BOM 文件 / 标准输入 五种输入输出路径实测
- [x] `check-skills.ps1` 校验通过（目录名、frontmatter、description 长度）
- [x] 原包 6 个文件完整归档到 `workbuddy-expert/`，内部相对路径未变
- [x] 备份快照未改动
- [x] 已发布 GitHub 公开仓库并跑通 CI（Ubuntu 22.04/24.04 + Windows，Python 3.9/3.13）
