# -*- coding: utf-8 -*-
"""文档一致性测试：SKILL.md / rubric.md / 模板 / CHANGELOG 与脚本常量不许漂移。

权重、决策线的唯一真源是 scripts/score_asset.py；文档表格写错时这里会失败。
"""

import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "score_asset.py"


def load_module():
    spec = importlib.util.spec_from_file_location("score_asset_doc", str(SCRIPT))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


saa = load_module()
SKILL = (ROOT / "SKILL.md").read_text(encoding="utf-8")
RUBRIC = (ROOT / "references" / "rubric.md").read_text(encoding="utf-8")
TEMPLATE = (ROOT / "references" / "report-template.md").read_text(encoding="utf-8")
CHANGELOG = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def frontmatter(text):
    lines = text.splitlines()
    assert lines[0].strip() == "---", "frontmatter 必须以 --- 开头"
    data = {}
    for line in lines[1:]:
        if line.strip() == "---":
            break
        match = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.*)$", line)
        if match:
            data[match.group(1)] = match.group(2).strip()
    return data


class TestFrontmatter(unittest.TestCase):
    def test_name_matches_directory(self):
        self.assertEqual(frontmatter(SKILL)["name"], ROOT.name)

    def test_description_length(self):
        description = frontmatter(SKILL)["description"]
        # 校验器：>200 警告、>500 报错；README 建议 60-150 字
        self.assertGreaterEqual(len(description), 40)
        self.assertLessEqual(len(description), 200)

    def test_version_matches_script(self):
        self.assertEqual(frontmatter(SKILL)["version"], saa.VERSION)

    def test_version_in_changelog(self):
        self.assertIn(saa.VERSION, CHANGELOG)


class TestRubricConsistency(unittest.TestCase):
    def test_weight_table_matches_script(self):
        rows = re.findall(r"^\| (.+?) \| `(.+?)` \| (\d+)% \| (.+?) \|$", RUBRIC, re.M)
        self.assertEqual(len(rows), 8, "rubric.md 权重表应有 8 行，实际 %d" % len(rows))
        parsed = {key: (label, int(pct), question) for label, key, pct, question in rows}
        for key, label, weight, question in saa.DIMENSIONS:
            self.assertIn(key, parsed, "rubric.md 缺少维度 %s" % key)
            self.assertEqual(parsed[key][0], label)
            self.assertEqual(parsed[key][1], round(weight * 100))
            self.assertEqual(parsed[key][2], question, "rubric.md 判定问题与脚本不一致：%s" % key)

    def test_decision_table_matches_script(self):
        rows = re.findall(r"^\| ≥ ([\d.]+) \| (.+?) \| ([SABCD]) \|$", RUBRIC, re.M)
        self.assertEqual(len(rows), 5, "rubric.md 决策表应有 5 行")
        parsed = [(float(t), text, grade) for t, text, grade in rows]
        expected = [(float(t), text, grade) for t, text, grade in saa.DECISION_LINES]
        self.assertEqual(parsed, expected)

    def test_skill_weight_table(self):
        found = {}
        for line in SKILL.splitlines():
            if not line.startswith("|") or "%" not in line:
                continue
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            for index in range(0, len(cells) - 1, 2):
                pct = cells[index + 1].rstrip("%")
                if pct.isdigit():
                    found[cells[index]] = int(pct)
        for key, label, weight, _ in saa.DIMENSIONS:
            self.assertEqual(found.get(label), round(weight * 100),
                             "SKILL.md 权重表与脚本不一致：%s" % label)


class TestTemplateSections(unittest.TestCase):
    def test_sections_present(self):
        for heading in ("基本信息", "核心内容摘要", "风险与权限", "分项评分",
                        "维度分布", "对我的价值", "下一步行动", "参考资料"):
            self.assertIn(heading, TEMPLATE)

    def test_references_exist(self):
        for rel in ("references/rubric.md", "references/report-template.md",
                    "references/provenance.md", "examples/example-report.md",
                    "scripts/score_asset.py", "tests/test_score_asset.py"):
            self.assertTrue((ROOT / rel).exists(), "缺少文件 %s" % rel)


class TestDocsMentionScriptCorrectly(unittest.TestCase):
    def test_no_full_disk_find(self):
        # 旧版用 find $HOME 定位脚本，Windows 上不可用且会被沙箱超时杀掉
        self.assertNotIn("find \"$HOME\"", SKILL)

    def test_no_forced_question(self):
        self.assertNotIn("必须先问清", SKILL)

    def test_exit_codes_documented(self):
        for code in ("0", "1", "2"):
            self.assertIn(code, SKILL)


if __name__ == "__main__":
    unittest.main()
