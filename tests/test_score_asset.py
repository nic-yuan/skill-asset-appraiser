# -*- coding: utf-8 -*-
"""score_asset.py 的单元测试与 CLI 行为测试。

运行：
    python -m unittest discover -s C:\\Skill\\skill-asset-appraiser\\tests -v
"""

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "score_asset.py"


def load_module():
    spec = importlib.util.spec_from_file_location("score_asset_mod", str(SCRIPT))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


saa = load_module()


def dims(score=7.0, basis="依据", evidence=None):
    out = {}
    for key in saa.KEYS:
        item = {"score": score, "basis": basis}
        if evidence:
            item["evidence"] = evidence
        out[key] = item
    return out


def run_cli(*args, stdin_bytes=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT)] + list(args),
        input=stdin_bytes,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        cwd=str(ROOT),
        timeout=60,
    )


class TestWeights(unittest.TestCase):
    def test_weights_sum_to_one(self):
        self.assertAlmostEqual(sum(saa.WEIGHTS.values()), 1.0, places=9)

    def test_all_dimensions_declared(self):
        self.assertEqual(len(saa.KEYS), 8)
        self.assertEqual(set(saa.LABELS), set(saa.KEYS))
        self.assertEqual(set(saa.WEIGHTS), set(saa.KEYS))


class TestScoring(unittest.TestCase):
    def test_known_total(self):
        data = {"name": "样例", "dimensions": {
            "effectiveness": {"score": 8, "basis": "b"},
            "utility": {"score": 7, "basis": "b"},
            "credibility": {"score": 6, "basis": "b"},
            "clarity": {"score": 8, "basis": "b"},
            "safety": {"score": 7, "basis": "b"},
            "feasibility": {"score": 6, "basis": "b"},
            "ecosystem": {"score": 5, "basis": "b"},
            "insight": {"score": 8, "basis": "b"},
        }}
        result = saa.make_result(data)
        self.assertAlmostEqual(result["total"], 7.10, places=6)

    def test_contributions_match_weights(self):
        result = saa.make_result({"name": "x", "dimensions": dims(6.0)})
        for key in saa.KEYS:
            self.assertAlmostEqual(
                result["dimensions"][key]["contribution"],
                6.0 * saa.WEIGHTS[key], places=6)
        self.assertAlmostEqual(result["total"], 6.0, places=6)

    def test_decision_boundaries(self):
        for threshold, text, grade in saa.DECISION_LINES:
            exact = saa.make_result({"name": "x", "dimensions": dims(threshold)})
            self.assertEqual(exact["decision"], text, "阈值 %.1f 决策不符" % threshold)
            self.assertEqual(exact["grade"], grade, "阈值 %.1f 等级不符" % threshold)
            below = round(threshold - 0.01, 6)
            if below >= 0:
                lower = saa.make_result({"name": "x", "dimensions": dims(below)})
                if threshold > 0:
                    self.assertNotEqual(lower["decision"], text,
                                        "低于阈值仍命中同一结论：%.2f" % below)

    def test_grade_aligned_with_decision(self):
        for total in (0.0, 3.9, 4.0, 5.4, 5.5, 6.9, 7.0, 8.4, 8.5, 9.7, 10.0):
            self.assertEqual(saa.grade_of(total), saa.grade_of(saa.total_of(dims(total))))

    def test_strongest_and_weakest(self):
        data = {"name": "x", "dimensions": dims(5.0)}
        data["dimensions"]["insight"] = {"score": 10, "basis": "b"}
        data["dimensions"]["ecosystem"] = {"score": 1, "basis": "b"}
        result = saa.make_result(data)
        self.assertEqual(result["strongest"]["key"], "insight")
        self.assertEqual(result["weakest"]["key"], "ecosystem")
        self.assertEqual(result["weakest"]["score"], 1.0)


class TestInputValidation(unittest.TestCase):
    def test_chinese_keys(self):
        data = {"name": "x", "dimensions": {
            "效果验证": {"score": 8, "basis": "b"},
            "对我的用处": {"score": 8, "basis": "b"},
            "作者权威性": {"score": 8, "basis": "b"},
            "核心机制清晰度": {"score": 8, "basis": "b"},
            "安全性": {"score": 8, "basis": "b"},
            "可落地性": {"score": 8, "basis": "b"},
            "生态潜力": {"score": 8, "basis": "b"},
            "设计启发": {"score": 8, "basis": "b"},
        }}
        self.assertAlmostEqual(saa.make_result(data)["total"], 8.0)

    def test_unknown_dimension_raises(self):
        data = {"name": "x", "dimensions": dims(5.0)}
        data["dimensions"]["性能"] = {"score": 5, "basis": "b"}
        with self.assertRaises(saa.InputError):
            saa.make_result(data)

    def test_missing_dimension_raises(self):
        data = {"name": "x", "dimensions": {"effectiveness": {"score": 8, "basis": "b"}}}
        with self.assertRaises(saa.InputError) as ctx:
            saa.make_result(data)
        self.assertIn("缺少维度", str(ctx.exception))

    def test_out_of_range_raises(self):
        for bad in (11, -0.5):
            data = {"name": "x", "dimensions": dims(5.0)}
            data["dimensions"]["safety"] = {"score": bad, "basis": "b"}
            with self.assertRaises(saa.InputError):
                saa.make_result(data)

    def test_non_numeric_raises(self):
        data = {"name": "x", "dimensions": dims(5.0)}
        data["dimensions"]["safety"] = {"score": "高", "basis": "b"}
        with self.assertRaises(saa.InputError):
            saa.make_result(data)

    def test_nan_raises(self):
        data = {"name": "x", "dimensions": dims(5.0)}
        data["dimensions"]["safety"] = {"score": float("nan"), "basis": "b"}
        with self.assertRaises(saa.InputError):
            saa.make_result(data)

    def test_empty_basis_raises(self):
        data = {"name": "x", "dimensions": dims(5.0)}
        data["dimensions"]["utility"] = {"score": 5, "basis": "  "}
        with self.assertRaises(saa.InputError):
            saa.make_result(data)
        result = saa.make_result(data, allow_empty_basis=True)
        self.assertAlmostEqual(result["total"], 5.0)

    def test_duplicate_dimension_raises(self):
        data = {"name": "x", "dimensions": dims(5.0)}
        data["dimensions"]["效果验证"] = {"score": 5, "basis": "b"}
        with self.assertRaises(saa.InputError):
            saa.make_result(data)

    def test_insufficient_evidence_cap(self):
        ok = {"name": "x", "dimensions": dims(4.0, evidence="insufficient")}
        self.assertAlmostEqual(saa.make_result(ok)["total"], 4.0)
        bad = {"name": "x", "dimensions": dims(4.5, evidence="insufficient")}
        with self.assertRaises(saa.InputError):
            saa.make_result(bad)

    def test_self_claimed_warning(self):
        data = {"name": "x", "dimensions": dims(5.0)}
        data["dimensions"]["effectiveness"] = {"score": 7, "basis": "b", "evidence": "self_claimed"}
        self.assertTrue(saa.make_result(data)["warnings"])
        data["dimensions"]["effectiveness"] = {"score": 6, "basis": "b", "evidence": "self_claimed"}
        self.assertFalse(saa.make_result(data)["warnings"])

    def test_evidence_alias(self):
        data = {"name": "x", "dimensions": dims(4.0, evidence="信息不足")}
        self.assertAlmostEqual(saa.make_result(data)["total"], 4.0)
        bad = {"name": "x", "dimensions": dims(5.0, evidence="不确定")}
        with self.assertRaises(saa.InputError):
            saa.make_result(bad)


class TestRendering(unittest.TestCase):
    def test_escape_cell(self):
        self.assertEqual(saa.escape_cell("a|b"), "a\\|b")
        self.assertEqual(saa.escape_cell("a\nb"), "a b")
        self.assertEqual(saa.escape_cell(""), "—")
        self.assertEqual(saa.escape_cell(None), "—")

    def test_display_width(self):
        self.assertEqual(saa.display_width("效果验证"), 8)
        self.assertEqual(saa.display_width("abc"), 3)
        self.assertEqual(saa.display_width("效果ab"), 6)

    def test_markdown_escapes_pipe_in_basis(self):
        data = {"name": "a|b", "dimensions": dims(5.0, basis="x|y")}
        text = saa.render_markdown(saa.make_result(data))
        self.assertIn("a\\|b", text)
        self.assertIn("x\\|y", text)
        for line in text.splitlines():
            if line.startswith("| ") and line.endswith(" |"):
                cells = line.replace("\\|", "\0").split("|")
                self.assertEqual(len(cells), 8, "表格列数不对：%s" % line)

    def test_bars_aligned(self):
        result = saa.make_result({"name": "x", "dimensions": dims(6.0)})
        text = saa.render_markdown(result)
        block = text.split("### 维度分布")[1].split("```")[1].strip().splitlines()
        prefixes = [line[:line.index("█") if "█" in line else line.index("#")]
                    for line in block]
        widths = {saa.display_width(p) for p in prefixes}
        self.assertEqual(len(widths), 1, "进度条前缀宽度不一致：%s" % widths)

    def test_markdown_has_core_sections(self):
        text = saa.render_markdown(saa.make_result({"name": "x", "dimensions": dims(7.0)}))
        for token in ("加权综合分", "决策建议", "最强项", "最弱项", "维度分布", "可复算"):
            self.assertIn(token, text)

    def test_compare_output(self):
        a = saa.make_result({"name": "A", "dimensions": dims(8.0)})
        b = saa.make_result({"name": "B", "dimensions": dims(6.0)})
        text = saa.render_compare([a, b])
        self.assertIn("横向对比", text)
        self.assertIn("领先", text)
        self.assertNotIn("评分噪声", text)

    def test_compare_noise_warning(self):
        a = saa.make_result({"name": "A", "dimensions": dims(7.0)})
        b = saa.make_result({"name": "B", "dimensions": dims(6.9)})
        self.assertIn("评分噪声", saa.render_compare([a, b]))

    def test_json_payload_shape(self):
        result = saa.make_result({"name": "x", "dimensions": dims(7.0)})
        payload = json.loads(json.dumps(result, ensure_ascii=False))
        for key in ("schema_version", "name", "dimensions", "total", "grade",
                    "decision", "strongest", "weakest", "generator"):
            self.assertIn(key, payload)
        self.assertEqual(len(payload["dimensions"]), 8)


class TestCli(unittest.TestCase):
    def test_version(self):
        proc = run_cli("--version")
        self.assertEqual(proc.returncode, 0)
        self.assertIn(saa.VERSION, proc.stdout.decode("utf-8"))

    def test_help(self):
        proc = run_cli("--help")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("score_asset.py", proc.stdout.decode("utf-8"))

    def test_selftest(self):
        proc = run_cli("--selftest")
        self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
        self.assertIn("自检通过", proc.stdout.decode("utf-8"))

    def test_weights_table(self):
        proc = run_cli("--weights")
        self.assertEqual(proc.returncode, 0)
        out = proc.stdout.decode("utf-8")
        self.assertIn("25%", out)
        for label in saa.LABELS.values():
            self.assertIn(label, out)

    def test_no_args_prints_help(self):
        proc = subprocess.run([sys.executable, str(SCRIPT)], stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        self.assertEqual(proc.returncode, 0)

    def test_missing_file_exit_2(self):
        proc = run_cli(str(ROOT / "examples" / "_nope_.json"))
        self.assertEqual(proc.returncode, 2)

    def test_invalid_json_exit_1(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False,
                                         encoding="utf-8") as handle:
            handle.write("{not json")
            path = handle.name
        proc = run_cli(path)
        self.assertEqual(proc.returncode, 1)
        Path(path).unlink()

    def test_utf8_file_and_out(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "in.json"
            out = Path(tmp) / "out.md"
            src.write_text(json.dumps({"name": "中文对象", "dimensions": dims(7.0)},
                                      ensure_ascii=False), encoding="utf-8")
            proc = run_cli(str(src), "--out", str(out))
            self.assertEqual(proc.returncode, 0)
            self.assertIn("中文对象", out.read_text(encoding="utf-8"))

    def test_gbk_file_decoded(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "gbk.json"
            src.write_bytes(json.dumps({"name": "国标编码", "dimensions": dims(7.0)},
                                       ensure_ascii=False).encode("gb18030"))
            proc = run_cli(str(src))
            self.assertEqual(proc.returncode, 0, proc.stderr.decode("utf-8", "replace"))
            self.assertIn("国标编码", proc.stdout.decode("utf-8"))

    def test_stdin_bytes_utf8(self):
        payload = json.dumps({"name": "从管道来", "dimensions": dims(7.0)},
                             ensure_ascii=False).encode("utf-8")
        proc = run_cli("-", stdin_bytes=payload)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("从管道来", proc.stdout.decode("utf-8"))

    def test_compare_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = []
            for name, score in (("A", 8.0), ("B", 6.0)):
                path = Path(tmp) / ("%s.json" % name)
                path.write_text(json.dumps({"name": name, "dimensions": dims(score)},
                                           ensure_ascii=False), encoding="utf-8")
                paths.append(str(path))
            proc = run_cli(*paths)
            self.assertEqual(proc.returncode, 0)
            self.assertIn("横向对比", proc.stdout.decode("utf-8"))
            proc_json = run_cli(*paths, "--json")
            payload = json.loads(proc_json.stdout.decode("utf-8"))
            self.assertEqual(payload["winner"], "A")

    def test_example_scores_file(self):
        proc = run_cli(str(ROOT / "examples" / "sample-scores.json"))
        self.assertEqual(proc.returncode, 0)
        self.assertIn("6.70", proc.stdout.decode("utf-8"))


if __name__ == "__main__":
    unittest.main()
