# Group 2 · FYP 新对话入口

在这个项目里可以直接说目标，也可以说“继续”。助手先读[项目约定](AGENTS.md)和[当前交接](handoff.md)，从任意项目子目录执行下面的本机检查。

```sh
python3 -B "$(git rev-parse --show-toplevel)/scripts/check_handoff.py"
```

[交接](handoff.md)给出目标、入口、可试版本、唯一下一步和工作树位置。[产品入口](product.md)指向当前要求，[工作流](workflow.md)说明如何接续并结束任务，[验收标准](quality-gates.md)说明该拿什么结果作证。

已有聊天首次切换时也读磁盘上的新规则。旧提示、历史结论和服务配置不恢复操作权限。日常资料目录的旧软件副本不作为 Alice 当前开发基线。
