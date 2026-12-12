# Group 2 · Current handoff

## 12 月 13 日 · 当前版本

[日常 Alice](http://127.0.0.1:8831/?page=assistant&conversation=open) 在 Mac 上运行 `a014560e`，已保留上版 `13bef722` 和切换前快照。原 43 条记录不变，现另有 2 笔经 Shopify 核实的官方测试订单。GitHub `main` 为 `bb76ed24`。开发来自 [#216](https://github.com/tantalum666/FYP/pull/216) 的 `codex/alice-commerce-continuity-20261212`。上游依次是 [#213](https://github.com/tantalum666/FYP/pull/213)、[#214](https://github.com/tantalum666/FYP/pull/214) 和 [#215](https://github.com/tantalum666/FYP/pull/215)。四项均自审，尚无独立组员签认，未合并。

## 日常使用和证据

- **购物**。已接通自有 Shopify 开发店及官方测试网关。先说「帮我比较一下寄香港的 128GB U 盘」「选第一款」「那就模拟付款」。核对商家、规格和小计后创建测试草稿，展开「测试网关怎么填？」再到 Shopify 测试页付款。若报价过期，通过购买记录核验原单再继续。已核实两次失败后恢复成功和首次付款成功两条路径。[验收](output/qa/2026-12-13-shopify-development-store/verification.md)。旧 WooCommerce 配置保留给原单与独立的旅行结算。
- **旅行**。在同一对话说「订个广州的 W 酒店」，再给入住和退房日期、人数和国籍，并说「只走演练，不要真实下单」。可用「选第一个」核价。真实 Chrome 测试完成一笔广州四季酒店和一笔香港至羽田机票的沙盒付款，均核对了供应商和原测试支付回执。没有真实扣款或实际预订。普通实时报价仍需生产权限。代理收款的临时 Stripe 沙盒按原记录有效至 12 月 19 日。
- **语音**。GPT‑6.2 Sol 处理文字及工具委派，GPT‑Live 1.1 使用 A3 v9。本版在日常服务回放原录音，4 次叫名全部命中。两轮隔离 Chrome 测试主动中断后台本地通道，均在新叫名后才接入云端，查货、选款、改测试付款保持同一报价。单次自动恢复后再次中断会停止。现场噪声、长时间休眠和上游响应时间仍需留意。
- **供应商**。Alice Journeys 的 Nuitée 业务资料已经提交。开通向导到第 4/5 步，未添加真实支付卡。Hotels 和 Flights 生产权限仍需分别确认。Codex 已配置只读 MCP，能查询沙盒报价。[证据和验收结果](output/qa/2026-12-12-connect-shopify-live/verification.md) · [此前的商户、订单和历史回放](output/qa/2026-12-12-commerce-continuity/verification.md)。

## 其他设备与已有工作

本轮只更新日常 Mac Web。原生 iPhone 模拟器和原 Pi 沿用各自上一次设备记录。此前交付包括[同一对话与语音](output/qa/2026-12-01-one-conversation/verification.md)、[日常测试购买](output/qa/2026-12-03-classroom-commerce/verification.md)、[姿态监测](output/qa/2026-11-30-li-posture-monitor/verification.md)及[桌面定位](output/qa/2026-11-30-aruco-wide-progress/verification.md)。更多材料见[历史交接](https://github.com/tantalum666/FYP/blob/3ba2b72a2c529eba624b5ec887dd3aef9719bd99/handoff.md)和[工作日志](work-log.md)。

## 下一步

实际使用限于自有开发店。若要接入外部商家，先落实数据保护协议和订单记录保留期，再核对 Shopify 的数据保护要求及审核资格。日常测试无需重新创建组织或应用。
