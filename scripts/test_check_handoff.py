"""Exercise the same read-only entry point used by a new FYP conversation."""

from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import check_handoff as check

SAMPLE = """# Group 2 · FYP 当前交接

- **状态** 进行中
- **目标** 一份报价只能确认一次。
- **入口** 设备页选房，手机接手。
- **成功** 原页失效，只有一条结果。
- **反例** 两台都能确认。
- **候选** 分支 A，隔离运行
- **可试版本** 本地模拟
- **暂停** H1
- **结束条件** 同一单号，只有一条结果。

## 本轮验收

| 编号 | 通过条件 | 状态 | 验证对象 | 证据或缺口 |
| --- | --- | --- | --- | --- |
| A1 | 一次写入 | 通过 | 软件 A | 一条回执 [记录](results.md) |
| A2 | 原页失效 | 沿用 | 软件 B | 确认服务与输入未变，仍适用 [回放](results.md) |
| A3 | 恢复原单 | 待验 | 手机网页 | 需断网重开 |
| D1 | 换网重连 | 受阻 | 实体手机 | 设备离线，待恢复 |
| H1 | 真人唤醒 | 暂停 | Pi | 用户暂缓收音 |

## 交付边界

本轮仅核验指定环境。

## 唯一下一步

执行 A3 恢复网络并查原单。
"""


class TestHandoff(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "work"
        self.root.mkdir()
        self.file = self.root / "handoff.md"
        self.file.write_text(SAMPLE, encoding="utf-8")
        (self.root / "results.md").write_text("A1 一条，A2 拒绝", encoding="utf-8")

    def parse(self, text):
        self.file.write_text(text, encoding="utf-8")
        return check.read(self.root)

    def reject(self, old, new, reason):
        self.assertIn(old, SAMPLE)
        try:
            with self.assertRaisesRegex(ValueError, reason):
                self.parse(SAMPLE.replace(old, new))
        finally:
            self.file.write_text(SAMPLE, encoding="utf-8")

    def test_progress_separates_reuse_and_blocked_items(self):
        summary = check.read(self.root).summary()
        self.assertIn("整体 2/5（40.0%）", summary)
        self.assertIn("可执行范围 2/3（66.7%）", summary)
        self.assertIn("通过 1，沿用 1，待验 1，重开 0，受阻 1，暂停 1", summary)

    def test_reopen_removes_credit_until_rechecked(self):
        failed = SAMPLE.replace("通过 | 软件 A", "重开 | 软件 A").replace("一条回执", "两条回执")
        self.assertIn("整体 1/5", self.parse(failed).summary())
        self.assertIn("整体 2/5", self.parse(SAMPLE).summary())

    def test_no_premature_close(self):
        self.reject("进行中", "已结项", "应为进行中")
        self.reject("进行中", "等待中", "应为进行中")

    def test_reopen_a_previously_closed_task(self):
        closed = self.single_row("A1", "已结项")
        self.assertIn("整体 1/1", self.parse(closed).summary())
        with self.assertRaisesRegex(ValueError, "应为进行中"):
            self.parse(closed.replace("通过 |", "重开 |"))
        with self.assertRaisesRegex(ValueError, "等待条件"):
            self.parse(closed.replace("等待 新目标", "执行 A1 重新确认"))

    def single_row(self, item, state):
        rows = [
            line
            for line in SAMPLE.splitlines()
            if not line.startswith(("| A", "| D", "| H")) or line.startswith("| " + item)
        ]
        doc = "\n".join(rows).replace("进行中", state)
        if item != "H1":
            doc = doc.replace("**暂停** H1", "**暂停** 无")
        return doc.replace("执行 A3 恢复网络并查原单。", "等待 新目标")

    def test_no_artificial_full_score_when_nothing_is_executable(self):
        for item in ("H1", "D1"):
            with self.subTest(item=item):
                doc = self.single_row(item, "等待中")
                summary = self.parse(doc).summary()
                self.assertIn("无可执行项", summary)
                self.assertNotIn("100%", summary)
                self.assertNotIn("100.0%", summary)
                with self.assertRaisesRegex(ValueError, "应为等待中"):
                    self.parse(doc.replace("等待中", "已结项"))

    def test_cannot_resume_paused_blocked_verified_or_unknown_step(self):
        for item in ("H1", "D1", "A1", "A2", "Z9"):
            with self.subTest(item=item):
                self.reject("执行 A3", "执行 " + item, "只能指向")
        self.reject("执行 A3", "等待 A3", "只能指向")

    def test_multiple_actions_on_one_line(self):
        self.reject("执行 A3", "执行 A3 复测，再执行 H1", "只允许一个")

    def test_alias_for_root_and_real_tree_have_the_same_evidence(self):
        alias = self.root.parent / "alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.assertEqual(check.read(alias), check.read(self.root))

    def test_waiting_can_have_verified_rows(self):
        doc = SAMPLE.replace("待验", "受阻").replace("进行中", "等待中")
        doc = doc.replace("执行 A3 恢复网络并查原单。", "等待 网络和设备恢复。")
        summary = self.parse(doc).summary()
        self.assertIn("整体 2/5", summary)
        self.assertIn("可执行范围 2/2", summary)
        self.assertIn("等待中", summary)

    def test_pause_list_must_match(self):
        self.reject("**暂停** H1", "**暂停** 无", "暂停编号")
        self.reject("**暂停** H1", "**暂停** H1 H1", "暂停编号")

    def test_one_unambiguous_action(self):
        self.reject("## 唯一下一步", "## 唯一下一步\n\n## 唯一下一步", "唯一下一步")
        self.reject("执行 A3", "执行 A3 第一次\n执行 A3", "只允许一个")
        self.reject("本轮仅核验指定环境。", "执行 H1 旧动作", "只允许一个")

    def test_bad_or_missing_fields(self):
        self.reject("- **成功**", "- **反例**", "字段缺失或重复")
        self.reject("隔离运行", "隔离运行\n- **状态** 已结项", "字段缺失或重复")
        self.reject("一份报价只能确认一次。", "待填", "缺少目标")
        self.reject("两台都能确认。", "无", "缺少反例")
        self.reject("本轮仅核验指定环境。", "- **状态** 已结项", "字段缺失或重复")
        self.reject("| A2 |", "| A1 |", "编号重复")
        self.reject("| 软件 A |", "|  |", "验证对象")
        self.reject("| 待验 |", "| 已完成 |", "未知状态")
        self.reject("| 待验 |", "| 待验 | 多出一格 |", "五列")

    def test_no_missing_or_unexplained_evidence(self):
        self.reject("一条回执 [记录](results.md)", "一条回执", "证据链接")
        self.reject("一条回执 [记录](results.md)", "[记录](results.md)", "观察结果")
        self.reject("，仍适用", "", "仍适用")
        self.reject("results.md", "missing.md", "证据文件")
        self.reject("results.md", "handoff.md", "证据文件")
        self.reject("results.md", "https://example.org", "相对路径")
        (self.root / "results.md").write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "为空"):
            check.read(self.root)

    def test_references_stay_within_checkout(self):
        outside = self.root.parent / "private.md"
        outside.write_text("not evidence", encoding="utf-8")
        self.reject("results.md", "%2e%2e/private.md", "超出目录")
        (self.root / "outside.md").symlink_to(outside)
        self.reject("results.md", "outside.md", "超出目录")

    def test_same_scope_allows_new_evidence_but_not_moving_the_goal(self):
        original = check.read(self.root)
        failed = SAMPLE.replace("通过 | 软件 A", "重开 | 软件 C").replace("一条回执", "两条回执")
        self.assertEqual(original.scope, self.parse(failed).scope)
        self.assertNotEqual(original.scope, self.parse(SAMPLE.replace("一次写入", "能打开")).scope)
        self.assertNotEqual(
            original.scope, self.parse(SAMPLE.replace("两台都能确认", "未登录")).scope
        )

    def test_other_writer_is_detected_even_if_counts_are_equal(self):
        first = check.read(self.root)
        self.assertEqual(check.read(self.root, first.digest), first)
        self.parse(SAMPLE.replace("设备离线", "需要新设备"))
        with self.assertRaisesRegex(ValueError, "交接已变化"):
            check.read(self.root, first.digest)

    def test_peer_accepts_local_notes_but_detects_goal_or_rule_drift(self):
        for name in check.SHARED:
            target = self.root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("shared", encoding="utf-8")
        peer = shutil.copytree(self.root, self.root.parent / "peer")
        self.parse(SAMPLE.replace("本轮仅核验指定环境。", "本地保留学校副本。"))
        check.compare(check.read(self.root), self.root, peer)
        (peer / "AGENTS.md").write_text("stale", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "共用规则"):
            check.compare(check.read(self.root), self.root, peer)
        (peer / "handoff.md").write_text(SAMPLE.replace("手机接手", "手工重填"), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "两处目标"):
            check.compare(check.read(self.root), self.root, peer)

    def test_real_cli_from_nested_directory(self):
        nested = self.root / "desk-companion" / "frontend"
        nested.mkdir(parents=True)
        (nested / "handoff.md").write_text("stale", encoding="utf-8")
        scripts = self.root / "scripts"
        scripts.mkdir()
        script = shutil.copy(check.__file__, scripts)
        args = [sys.executable, "-B", script]
        good = subprocess.run(args, cwd=nested, capture_output=True, text=True, check=False)
        self.assertEqual(good.returncode, 0, good.stderr)
        self.assertIn("执行 A3", good.stdout)
        bad = subprocess.run(
            args + ["--expect", "stale"], cwd=nested, capture_output=True, text=True, check=False
        )
        self.assertNotEqual(bad.returncode, 0)
        self.assertIn("交接已变化", bad.stderr)
        self.assertEqual(self.file.read_text(encoding="utf-8"), SAMPLE)

    def test_cli_does_not_credit_a_smaller_denominator(self):
        scripts = self.root / "scripts"
        scripts.mkdir()
        script = shutil.copy(check.__file__, scripts)
        scope = check.read(self.root).scope
        args = [sys.executable, "-B", script, "--scope", scope]
        subprocess.run(args, capture_output=True, check=True)
        self.parse(self.single_row("A1", "已结项"))
        result = subprocess.run(args, capture_output=True, text=True, check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("验收范围已变化", result.stderr)
        self.assertNotIn("100", result.stdout)

    def test_workflow_example_can_be_used_directly(self):
        doc = (check.ROOT / "workflow.md").read_text(encoding="utf-8")
        example = doc.split("```md\n", 1)[1].split("```", 1)[0]
        self.assertIn("整体 0/2", self.parse(example).summary())


if __name__ == "__main__":
    unittest.main()
