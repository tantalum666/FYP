# Group 2 · Current handoff

## 12 月 13 日 · 当前版本

[日常 Alice](http://127.0.0.1:8831/?page=assistant&conversation=open) 在 Mac 上运行 `404f746b`，已保留上版 `f79e688f` 和切换前快照。已核对登录、服务版本、12 个网页引用资源和 43 条原有订单及搜索记录。GitHub `main` 为 `bb76ed24`。开发来自 [#216](https://github.com/tantalum666/FYP/pull/216) 的 `codex/alice-commerce-continuity-20261212`。上游依次是 [#213](https://github.com/tantalum666/FYP/pull/213)、[#214](https://github.com/tantalum666/FYP/pull/214) 和 [#215](https://github.com/tantalum666/FYP/pull/215)。四项均自审，尚无独立组员签认，未合并。

## 日常使用和证据

- **购物**。可分轮说「买 T 恤」「白色 XL，两件」「两百港币以内，哪个评价好」「再找几款」。Shopify 实货能查、能翻页、能比较。商品照片已在两种窗口宽度实测。当前列表可以随时说「那就模拟付款」，之后不再提供原卖家的结账入口。开发店尚未启用，切换会显示未接入。详见[最新验收](output/qa/2026-12-13-shopify-development-store/verification.md)。旧商户只用于原记录与已有机票代理结算。
- **旅行**。在同一对话说「订个广州的 W 酒店」，再给入住和退房日期、人数和国籍，并说「只走演练，不要真实下单」。可用「选第一个」核价。真实 Chrome 测试完成一笔广州四季酒店和一笔香港至羽田机票的沙盒付款，均核对了供应商和原测试支付回执。没有真实扣款或实际预订。普通实时报价仍需生产权限。代理收款的临时 Stripe 沙盒按原记录有效至 12 月 19 日。
- **语音**。GPT‑6.2 Sol 处理文字及工具委派，GPT‑Live 1.1 使用 A3 v9。日常服务三轮本地录音重放均命中四声。用合成声音实测两次后台叫名，一次口算，一次查白色 XL T 恤、比较评分及价格，切回后保留对话。仍需留意英文近音、实际房间噪声、设备休眠和上游连接时间。
- **供应商**。Alice Journeys 的 Nuitée 业务资料已经提交。开通向导到第 4/5 步，未添加真实支付卡。Hotels 和 Flights 生产权限仍需分别确认。Codex 已配置只读 MCP，能查询沙盒报价。[证据和验收结果](output/qa/2026-12-12-connect-shopify-live/verification.md) · [此前的商户、订单和历史回放](output/qa/2026-12-12-commerce-continuity/verification.md)。

## 其他设备与已有工作

本轮只更新日常 Mac Web。原生 iPhone 模拟器和原 Pi 沿用各自上一次设备记录。此前交付包括[同一对话与语音](output/qa/2026-12-01-one-conversation/verification.md)、[日常测试购买](output/qa/2026-12-03-classroom-commerce/verification.md)、[姿态监测](output/qa/2026-11-30-li-posture-monitor/verification.md)及[桌面定位](output/qa/2026-11-30-aruco-wide-progress/verification.md)。更多材料见[历史交接](https://github.com/tantalum666/FYP/blob/3ba2b72a2c529eba624b5ec887dd3aef9719bd99/handoff.md)和[工作日志](work-log.md)。

## 下一步

已接手 Chrome 并填写组织资料。等待用户确认 [Shopify 合作伙伴计划协议](https://www.shopify.com/partners/terms)，再继续创建自有开发店、安装应用、启用 Test payment gateway 和核验首笔测试订单。[开发店接入说明](desk-companion/docs/shopify-catalog.md)。
