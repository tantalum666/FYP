"""Read the FYP handoff. No writes, network requests or service credentials."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ("状态", "目标", "入口", "成功", "反例", "候选", "可试版本", "暂停", "结束条件")
HEADINGS = ("本轮验收", "交付边界", "唯一下一步")
COLUMNS = ("编号", "通过条件", "状态", "验证对象", "证据或缺口")
STATES = ("通过", "沿用", "待验", "重开", "受阻", "暂停")
SHARED = (
    "AGENTS.md",
    "START_HERE_NEXT_CHAT.md",
    "workflow.md",
    "quality-gates.md",
    "scripts/check_handoff.py",
    "scripts/test_check_handoff.py",
)
ITEM = r"[A-Z][A-Z0-9-]*[0-9]"


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def filled(value: str) -> bool:
    return value.strip().lower() not in {"", "-", "—", "?", "？", "todo", "tbd", "待填", "无"}


def evidence(root: Path, item: str, cell: str) -> None:
    """Check local references, never follow links to private files outside the tree."""
    refs = re.findall(r"\[[^]\n]+\]\(([^)\n]+)\)", cell)
    require(bool(refs), f"{item} 需要本目录可定位的证据链接")
    for ref in refs:
        path = unquote(ref.strip("<>").split("#", 1)[0])
        require(
            bool(path) and not Path(path).is_absolute() and ":" not in path,
            f"{item} 请用相对路径链接本地证据摘要",
        )
        target = (root / path).resolve()
        require(
            target.is_relative_to(root)
            and target != root / "handoff.md"
            and target.is_file()
            and target.stat().st_size > 0,
            f"{item} 证据文件不存在、为空或超出目录",
        )
    require(
        filled(re.sub(r"\[[^]]+\]\([^)]+\)", "", cell)),
        f"{item} 除链接外还需写明观察结果或沿用依据",
    )


def cells(line: str) -> tuple[str, ...]:
    parts = tuple(part.strip() for part in line.split("|"))
    require(
        len(parts) == len(COLUMNS) + 2 and not parts[0] and not parts[-1],
        "验收表每行须以竖线起止，含五列，不允许夹入其他段落",
    )
    return parts[1:-1]


@dataclass(frozen=True)
class Handoff:
    fields: dict[str, str]
    rows: dict[str, tuple[str, ...]]
    action: str
    digest: str

    @property
    def scope(self) -> str:
        # Stable across reordering, new observations and changes to the candidate.
        goals = [self.fields[k] for k in ("目标", "入口", "成功", "反例", "结束条件")]
        criteria = sorted((key, row[1]) for key, row in self.rows.items())
        return hashlib.sha256(json.dumps([goals, criteria]).encode()).hexdigest()

    def summary(self) -> str:
        counts = Counter(row[2] for row in self.rows.values())
        done = counts["通过"] + counts["沿用"]
        total = len(self.rows)
        possible = total - counts["受阻"] - counts["暂停"]

        def ratio(n: int) -> str:
            if not n:
                return "无可执行项"
            return f"{done}/{n}（{100 * done / n:.1f}%）"

        progress = "整体 " + ratio(total)
        if possible != total:
            progress += "，可执行范围 " + ratio(possible)
        return "\n".join(
            (
                f"{self.fields['状态']} · {self.fields['目标']}",
                "入口 " + self.fields["入口"],
                "候选 " + self.fields["候选"],
                "可试版本 " + self.fields["可试版本"],
                progress + " · " + "，".join(f"{k} {counts[k]}" for k in STATES),
                "唯一下一步 " + self.action,
                "范围指纹 " + self.scope,
                "交接指纹 " + self.digest,
            )
        )


def read(root: Path, expected: str | None = None) -> Handoff:
    root = root.resolve()  # macOS temporary roots may be reached through a symlink.
    raw = (root / "handoff.md").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if expected is not None:
        require(expected == digest, "交接已变化，请重读并合并其他窗口的增量")
    doc = raw.decode("utf-8").replace("\r\n", "\n")
    headings = re.findall(r"^##[ \t]+(.+?)\s*$", doc, re.MULTILINE)
    require(tuple(headings) == HEADINGS, "请按次序保留本轮验收、交付边界和唯一下一步各一节")
    top, table, boundary, last = re.split(r"^##[ \t]+.+$", doc, flags=re.MULTILINE)
    require(filled(boundary), "请说明交付边界")
    entries = re.findall(r"^- \*\*(.+?)\*\*[ \t]+(.*)$", top, re.MULTILINE)
    fields = {k: v.strip() for k, v in entries}
    require(
        len(entries) == len(FIELDS)
        and fields.keys() == set(FIELDS)
        and not re.search(r"^- \*\*(" + "|".join(FIELDS) + r")\*\*", boundary, re.MULTILINE),
        "交接字段缺失或重复，请对照 workflow.md",
    )
    for k, v in fields.items():
        require(filled(v) or (k == "暂停" and v == "无"), f"缺少{k}")

    lines = table.strip().splitlines()
    require(
        len(lines) >= 3
        and cells(lines[0]) == COLUMNS
        and all(re.fullmatch(r":?-{3,}:?", s) for s in cells(lines[1])),
        "验收表头不符或没有验收项",
    )
    rows = {}
    for line in lines[2:]:
        row = cells(line)
        item, _, state, _, note = row
        require(all(map(filled, row)), f"{item} 缺少条件、状态、验证对象或证据说明")
        require(bool(re.fullmatch(ITEM, item)), f"编号无效 {item}")
        require(item not in rows, f"编号重复 {item}")
        require(state in STATES, f"{item} 未知状态 {state}")
        if state in ("通过", "沿用"):
            evidence(root, item, note)
            if state == "沿用":
                require("仍适用" in note, f"{item} 说明旧证据为何仍适用")
        rows[item] = row

    paused = [] if fields["暂停"] == "无" else fields["暂停"].split()
    require(
        sorted(paused) == sorted(k for k, r in rows.items() if r[2] == "暂停"),
        "暂停编号与表中暂停项不一致",
    )
    todo = {k for k, r in rows.items() if r[2] in ("待验", "重开")}
    waiting = any(r[2] in ("受阻", "暂停") for r in rows.values())
    state = "进行中" if todo else "等待中" if waiting else "已结项"
    require(fields["状态"] == state, f"根据验收表，当前状态应为{state}")

    action = last.strip()
    require(
        len(action.splitlines()) == 1
        and not re.search(rf"执行[ \t]+{ITEM}(?![A-Z0-9-])", action[2:])
        and re.findall(r"^(?:执行|等待)[ \t]+.+$", doc, re.MULTILINE) == [action],
        "只允许一个下一步，独占一行",
    )
    if todo:
        match = re.fullmatch(rf"执行 ({ITEM}) (.+)", action)
        require(
            bool(match and match[1] in todo and filled(match[2])),
            "执行动作只能指向一个待验或重开编号，并说明具体动作",
        )
    else:
        require(action.startswith("等待 ") and filled(action[3:]), "等待中或已结项时只写等待条件")
    return Handoff(fields, rows, action, digest)


def compare(current: Handoff, root: Path, peer: Path) -> None:
    require(peer != root, "对照目录须为另一工作树")
    other = read(peer)
    # Local delivery notes can include device or school paths. Do not copy them.
    require(
        (current.fields, current.rows, current.action) == (other.fields, other.rows, other.action),
        "两处目标、验收表或下一步不同",
    )
    for name in SHARED:
        require(
            (root / name).read_bytes() == (peer / name).read_bytes(),
            f"两处共用规则或检查器不一致 {name}",
        )


def main() -> int:
    parser = argparse.ArgumentParser(description="从本脚本所在的 FYP 工作树核对交接")
    parser.add_argument("--expect", help="写回前核对上次读取的交接指纹")
    parser.add_argument("--scope", help="同一任务更新后与开工时的范围指纹核对")
    parser.add_argument("--peer", type=Path, help="收尾时核对另一工作树的活动任务及共用规则")
    args = parser.parse_args()
    try:
        current = read(ROOT, args.expect)
        if args.scope is not None:
            require(current.scope == args.scope, "验收范围已变化，请核对原目标、编号与通过条件")
        if args.peer:
            compare(current, ROOT, args.peer.resolve())
            print("两处活动任务与共用规则一致")
        print(current.summary())
    except (ValueError, OSError, RuntimeError) as error:
        print(f"交接未通过 · {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
