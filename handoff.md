# Group 2 · Current handoff

## 12 月 26 日 · 当前版本

[日常 Alice](http://127.0.0.1:8831/?page=assistant&conversation=open) 和原 iPhone 17 Pro 模拟器已安装 `d07183a5`。Mac 已启用 WebRTC，保留 GPT-Live 1.2、A3 v9、GPT‑6.2 Sol 和「自然」。[草稿 #218](https://github.com/tantalum666/FYP/pull/218) 在 [#217](https://github.com/tantalum666/FYP/pull/217) 的 `cefa91ba` 上继续，主线仍为 `bb76ed24`。这次是自审和本地发布，未合并。上个运行版 `9c6a56e1` 与资料快照均保留。[连接、待机与跟进验收](output/qa/2026-12-26-alice-webrtc/verification.md)。

服务原来的工作树资料目录失效。使用 12 月 13 日最近可核验的完整快照恢复日常服务，保留了当时 54 条任务、214 条消息及 45 条购买和查询记录，含 2 笔 Shopify 测试付款。其后到恢复前是否有未备份的新资料未知。

## 日常使用和证据

- **购物**。已接通自有 Shopify 开发店及官方测试网关。先说「帮我比较一下寄香港的 128GB U 盘」「选第一款」「那就模拟付款」。核对商家、规格和小计后创建测试草稿，展开「测试网关怎么填？」再到 Shopify 测试页付款。若报价过期，通过购买记录核验原单再继续。已核实两次失败后恢复成功和首次付款成功两条路径。[验收](output/qa/2026-12-13-shopify-development-store/verification.md)。旧 WooCommerce 配置保留给原单与独立的旅行结算。
- **旅行**。在同一对话说「订个广州的 W 酒店」，再给入住和退房日期、人数和国籍，并说「只走演练，不要真实下单」。可用「选第一个」核价。此前 Chrome 测试完成一笔广州四季酒店和一笔香港至羽田机票的沙盒付款，均核对了供应商和原测试支付回执。没有真实扣款或实际预订。普通实时报价仍需生产权限。原代理收款临时沙盒的记录期限已过，当前只验证到测试确认，不代表结算仍可用。
- **语音和画面**。在[日历与助理](http://127.0.0.1:8831/?page=assistant&settings=reminders)选「快速接话和实时画面」或「普通语音」。叫名在本机完成，开麦提示出现后即可说话。通话中打开摄像头，预览后再点「分享实时画面」。长停顿可在通话前选择「开启本次云端待机」，它持续传音并计费，任何人声都可能恢复对话，最长十分钟。延长待机或分享画面的通话要在屏幕确认软件修改。保留[原音色与接话验收](output/qa/2026-12-26-live12/verification.md)。实体手机和现场收音尚未验证。
- **持续跟进**。对港币商品搜索可说「两件合起来低于两百港币才通知我，先别买」。核对规格、数量、小计和期限后开启。关闭页面后保持桌面运行和原登录有效，回来可问「之前留意的价格有进展吗」。测试订房可关注所选房型。提醒只读查价，继续下单和付款都需另行确认。
- **供应商**。上次核对时 Alice Journeys 的 Nuitée 业务资料已经提交。开通向导到第 4/5 步，未添加真实支付卡。Hotels 和 Flights 生产权限仍需分别确认。Codex 已配置只读 MCP，能查询沙盒报价。[证据和验收结果](output/qa/2026-12-12-connect-shopify-live/verification.md) · [此前的商户、订单和历史回放](output/qa/2026-12-12-commerce-continuity/verification.md)。

## 其他设备与已有工作

实体 Pi 最后留档版本为 `949d76df`，离线包已核验，设备未连通。此前交付包括[同一对话与语音](output/qa/2026-12-01-one-conversation/verification.md)、[日常测试购买](output/qa/2026-12-03-classroom-commerce/verification.md)、[姿态监测](output/qa/2026-11-30-li-posture-monitor/verification.md)及[桌面定位](output/qa/2026-11-30-aruco-wide-progress/verification.md)。更多材料见[历史交接](https://github.com/tantalum666/FYP/blob/3ba2b72a2c529eba624b5ec887dd3aef9719bd99/handoff.md)和[工作日志](work-log.md)。

## 下一步

在原设备恢复连接后，先核实 Pi 身份、基线和权限，再部署并实测叫名。重点记录高延迟环境下说完首句到首个有效回复的时间。
