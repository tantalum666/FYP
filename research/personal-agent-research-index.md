# Group 2｜个人 Agent 研究总入口与实现对照

**12 月 28 日 · Mac 关机后的使用**　本人从手机或 Pi 直连独立服务，已保存的旅行和原单可以读回。普通交易先走供应商，网页比较使用单独授权的托管浏览器，允许在当前设备打开原公开网址。此路径不依赖 Mac 或 Skydive。已观察 Shopify 测试付款、Nuitée 测试住宿确认和机票出票、原 Stripe 测试扣款。既有 11 月仅预授权的记录保留原含义。[跨设备操作](../desk-companion/docs/shared-desk.md) · [本次验证](../output/qa/2026-12-27-alice-everywhere/verification.md)。

**12 月 27 日 · 从目标到后续核对**　日常对话可以在同一条项目请求里安排准备时间、比较要采购的物品，保留勾选进度。已选旅行可另行批准日历、机酒价格复查和行前提醒。重复选择先作为偏好建议。复用现有日历、TaskService、记忆、商户核验与通知。长期研究中的真实付款、跨商家统一结算和自动联系他人仍有各自的授权与供应商要求。[使用说明](../desk-companion/docs/personal-plans.md) · [复测记录](../output/qa/2026-12-27-personal-agent/verification.md)。

**11 月 27 日机票代扣**　Booked AI 与 Mastercard 有真实扣款出票案例。Atlas 的第三方接口支持余额支付和出票回查，两个离线样例已验证。支付宝委托支付和 Etraveli 的生产代付各有签约条件。用户要求扣旅客本人银行卡，Nuitée 沙盒现已在 Alice 普通对话内完成测试卡预授权和电子客票签发。Stripe 最终扣款仍待核实。Atlas 的证据覆盖余额支付。[本次出票与支付回查](../output/qa/2026-11-27-nuitee-traveller-card/verification.md)。[供应商资格、扣款与验收范围](../output/qa/2026-11-27-delegated-travel-payments/verification.md#one-supplier-for-the-owners-card)。

**11 月 26 日旅行连接与付款授权**　携程问道、美团酒旅、飞猪和 Kiwi 提供旅行查询。Etraveli 的开发者 MCP 分级开放行李选择和当笔付款链接。LetsFG 个人助手的逐单官网确认、保存的付款方式和无真卡沙盒分别有据可查。[官方来源及接口实测](../output/qa/2026-11-26-travel-connectors/verification.md)。

**11 月 22 日跨任务选航班**　Alice 可按桌面日历筛选同路线、同预算的班次，分别按两地时区核对。确认前新添的日程能拦住提交，原条件还能用于查其他航班。[模拟器与供应方证据](../output/qa/2026-11-22-calendar-aware-fares/verification.md)。

**11 月 21 日订单跟进**　用户离开对话时，桌面端可继续核实已批准的购物或订票。结果回到原对话，改价仍等用户确认。首页只显示一行，旧订单和明细按需展开。[核验与模拟器对比](../output/qa/2026-11-21-quiet-order-followup/verification.md)。

**11 月 21 日购物及订票撤单**　Alice 的普通对话已核实测试纸巾单 #21 的 HK$12 全退和 LetsFG 航班预授权 HK$52 的释放。指定航班无票时会展示符合原条件的选择并等待重新核价。eBay 的市场买卖双方流程仍等原账号复核。[模拟器及商户回执](../output/qa/2026-11-21-commerce-aftercare/verification.md)。

**11 月 20 日 Link 长期测试额度**　FYP 的 180 天、每月 US$500 沙盒授权仍有效，单笔上限为 US$10。Link 接口给纸巾单返回的号码与官方 CLI 文档的完整测试示例逐位相同，两者都不通过 Luhn 校验。Stripe 回查同单没有扣款。本地刷新权限解析已修复。[独立定位与公开复现](../output/qa/2026-11-20-link-wallet-diagnosis/verification.md) · [原额度及商户回执](../output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md#approved-recurring-test-allowance)。

**11 月 20 日海外购物沙盒**　Amazon Pay 测试买家已验证。KitchenSmart 演示店回传 US$14.30 订单号。FYP 美国商户的另一笔 US$1.00 纸巾单通过 Amazon Pay 模拟扣款，73 秒后创建全额退款，实际回读状态为 `succeeded`，收据净额 US$0.00。11 月 21 日 eBay 登录及通知邮件确认拒绝激活，用户确认已提交原账号复核申请。[复核证据](../output/qa/2026-11-21-shopping-next-step/verification.md)。零售商在发货前接受买家撤单仍待实测。[订单与退款回执](../output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md)。

**11 月 19 日支付专题**　已核对 Grok Bot、OpenAI dot 和 Meta Muse 的钱包与购买批准流程，并用 FYP 的 Python 环境验证官方 Link SDK 的本地请求契约。Stripe 和 WooCommerce 的商户沙盒付款已验收。香港消费者钱包资格与供应商出票仍待验证。[钱包可行性与证据](../output/qa/2026-11-19-agent-wallet-feasibility/verification.md) · [Stripe 商户沙盒实付测试及购物、旅行测试平台](../output/qa/2026-11-19-test-checkouts/verification.md) · [WooCommerce 访客订单与开户要求](../output/qa/2026-11-19-woocommerce-guest/verification.md) · [Duffel 自助注册地区和 Pi 真机回执](../output/qa/2026-11-19-pi-release/verification.md) · [免注册航班沙盒成功预订、拒绝加价及新航官方入口](../output/qa/2026-11-19-flight-booking-sandbox/verification.md) · [Alice 普通对话的模拟器完整预订及加价再确认](../output/qa/2026-11-19-alice-flight-conversation/verification.md) · [WooCommerce 普通对话购物、运费变更和 Stripe 实扣回执](../output/qa/2026-11-19-alice-shopping-conversation/verification.md)

**11 月 18 日更新**　[Claude 常驻助理文章与 FYP 对照](2026-11-18-always-on-personal-agent.md)覆盖事件、定时、记忆、权限和通知。本分支已接通普通文字的官方 Sessions/Functions，并实现静音积压发现的合并投递。[本轮验收](../output/qa/2026-11-18-official-text-sessions/verification.md)。

**18 November current update:** Alice now performs contextual, cited read-only research on changed facts/tasks/calendar and bounded connected previews, including relevant changes without an assigned task. Fresh selected-mail follow requests use standing proactivity permission without another approval card; Off/stop controls remain. This supersedes the17November per-thread-only approval design. The new research path directly reuses strict OpenAI Responses; official Agents remains the browser mainline and the later source update above covers ordinary text. Real-model research/follow-stop and a real multi-page public-browser trial passed after lifecycle fixes. Mac Web, the native iPhone Simulator and the Pi kiosk now run `c607759e`. Background model research remains off on the two servers. [Deployment readback](../output/qa/2026-11-18-three-end-rollout/verification.md). [Current research](2026-11-18-proactive-assistance-and-official-reuse.md), [contract](../desk-companion/docs/proactive-research.md), [QA](../output/qa/2026-11-17-proactive-agent-merge/verification.md).

The dated updates below preserve earlier evidence. Their earlier “not implemented/not tested” statements are superseded only within the precise scope of this current update; real mailbox, merchant, payment, ticket and device acceptance remain separate.

**17 November selected-thread update:** [official reuse audit](2026-11-17-official-capability-audit.md) checks current Live/Responses, Agents, Automations and MCP against code. Keep the official harness; migrate the legacy text loop next. [Selected mail follow-up](../desk-companion/docs/mail-thread-followup.md) adds a deterministic metadata adapter, same-task updates and reviewed original-thread replies. Local provider/UI checks passed; no live mailbox subscription, new send, paid call or rollout occurred. Full-inbox ingestion remains open; the18November contextual research slice above supplies bounded suggestions, with sustained real-account acceptance still open.

**17 November official-mainline update:** new browser drafts/current admission now default to official execution, with same-task registered owner sign-in and bounded stream recovery. The existing job ledger remains authoritative; no generic local takeover framework was added. Free protocol and desktop/phone journeys passed; live merchant/account/transaction acceptance remains distinct. [Contract](../desk-companion/docs/managed-browser.md), [QA](../output/qa/2026-11-17-official-mainline/verification.md).


**17 November implementation update:** [conversation-to-browser admission](../desk-companion/docs/conversation-browser.md) now links text/voice requests, explicit owner cloud consent, the existing job queue and independently reopened results. The primary text catalog also exposes ten previously omitted software tools. Real Chromium/fictional shopping and flight flows plus a browser-result-to-task flow passed with scripted model decisions and no paid calls. Normal-runtime promotion, live voice/model acceptance, same-browser owner takeover and real transactions remain separate. [QA](../output/qa/2026-11-17-personal-agent-browser/verification.md).

**16 November2026 current implementation update:** [capability/runtime map](../desk-companion/docs/personal-agent-status.md) and [official execution-layer review](2026-11-16-official-agent-runtime.md) supersede the earlier runtime-behind-main audit. PR123 merged as7d7ab9fa; the complete baseline was deployed to Mac/native/Pi. Mac and Pi Gmail/Calendar consent passed actual reads; Microsoft registration remains open. One actual managed Agents browser session read/compared public prices and was deleted. The separate FYP integration has offline lifecycle/UI evidence, not new paid end-to-end acceptance. Unattended inbox tracking, authenticated takeover, payment and ticketing remain open.


11 November reviewed integration: the Work follow-ups, saved checklists/schedules, local conversation intents, memory reminders, purchase preferences, offline trip quotes, cited notes and held decisions are now combined with Alice #97. [Current review](../output/qa/2026-11-11-grok-review/verification.md). These extend the local foundations; real interactive merchant takeover, payment and ticketing remain unverified. The shipped headless browser cannot be handed to an owner. Current Gmail evidence is the 8 November FYP-native self-send below, superseding earlier “no native sender” statements. No new paid call or runtime rollout occurred in this review.

9 November current voice follow-up: A3 / Taiwan Light is now explicitly selected on Web, phone and Pi, with actual version9settings and cached sample readback. Original A remains available; A1 is rejected and A2 remained insufficiently young. This selection used no paid call; all audition scopes remain closed. [Current activation QA](../output/qa/2026-11-09-a3-default/verification.md) / [voice brief](../planning/2026-11-09/alice-sweet-taiwan-voice.md) / [reference-engine research](2026-11-09-custom-alice-voice.md). FYP Microsoft remains unconfigured.

8 November evening update: FYP now has its own browser-authorized Gmail connection. One reviewed self-email was sent by FYP's Gmail API sender and independently read back in SENT/INBOX with exact content, one attempt. Google Calendar is configured but not consented; Microsoft365/Teams/SharePoint adapters are implemented with local protocol tests while actual authorization is expressly deferred. The [app contract](../desk-companion/docs/connected-apps.md) distinguishes APIs from MCP previews and directory access from Office editing. No unattended mailbox monitor or merchant transaction was added. [QA](../output/qa/2026-11-08-caption-mail-voice/verification.md).

7 November live update: Pi/VPS/OpenAI now has31actual generation receipts. Controlled shopping/flight decisions, explicit browser continuation, calendar-tool followup and cancellation passed; real JD stopped at verification and Cathay failed to load. FYP drafted a harmless email, then Codex Gmail sent it and read it back; FYP has no native sender. Account takeover/payment/ticket work remains open. [Actual evidence](../output/qa/2026-11-07-live-agent-eval/verification.md).

**工程更新2026-11-10：**同一条对话里，下一次明确的「继续这项工作」只在该运行仍未结束时再离线推进一步。已结束、已取消、已失败或已过期的运行保持关闭，回复写明这一点，不新建作业或建议。状态提问仍只重读。`result.verified` 仍只在 `verified` 加 `byte_readback` 时为真。[契约](../desk-companion/docs/conversation-work.md)。真实邮箱/商店/日历账号与付款/出票仍未实现。

**工程更新2026-11-07：**同一条对话里，明确的「继续这项工作」会把已有离线 Work 推进一步并读回已核验文件。状态提问仍只重读，不推进。未核验、失败、中断、已结束或已取消都不会显示为新的成功。[契约](../desk-companion/docs/conversation-work.md)。真实邮箱/商店/日历账号与付款/出票仍未实现。

**工程更新2026-11-06：**用户选择先做通用浏览器，不固定商家。新增OpenAI原生computer调用、实际浏览器操作／截图、同一任务的显式状态接续和停止恢复；购物／订票复杂条件通过脚本规划＋真实浏览器验收，真实账户／支付／出票尚未接入。[本轮研究](2026-11-06-general-browser-and-openai.md)、[实现契约](../desk-companion/docs/computer-use.md)、[实际QA](../output/qa/2026-11-06-openai-agent-merge/verification.md)。普通文字／复核语音的Work改口保留；其报告文件核验不等于目标语义完成，PR93已修正误导文案和来源指令混淆。2026-11-07 起，同一条对话的状态提问会再次读出这一条已核验离线结果。明确的继续请求会把这一次运行离线推进一步。

总入口更新：2026-11-06。对象固定为 **Grok Bot、Meta Muse、OpenAI ChatGPT 的 Your dot**。下方历史研究保留各自日期，最新官方资料与实现差距见上方本轮研究。New Computer 的旧 Dot 只保留为历史背景。

用户要求的体验是：交代一次，助理能跟踪邮件和事务、提出建议，并通过真实应用推进购物／旅行等工作。研究和文档不能代替这些实际结果。本轮恢复资料并纠正路由，没有开启个人邮箱监控、购买或付费模型调用。

## 1. 之前的资料在哪里，为什么当前回答没有接上

资料存在；问题出在分支隔离、索引遗漏和交接只突出最近技术切片。上一轮回答没有恢复已有研究，不能归因于用户没讲清目标。

| 日期／研究 | 恢复位置 | 此次核对结果 |
|---|---|---|
| 11月6日：通用浏览器与OpenAI默认 | [研究更新](2026-11-06-general-browser-and-openai.md) | 原生computer协议、浏览器接续、实际页面证据与未完成交易／账号边界 |
| 10 月 3 日：Your dot 持续跟进 | [主动事务研究](2026-10-03-dot/proactive-task-tracking.md) | 已明确是 OpenAI Your dot，研究了责任、事件／时间触发、笔记与后台建议；原件一直在当前仓库 |
| 10 月 6 日：个人 Agent 与电脑操作 | [整体方案](../planning/2026-10-06/personal-agent-discussion-and-next-steps.md) | 已要求真实应用操作，不能用陪聊／提醒替代；已有声音、持久核心、执行器和结果核验的职责划分 |
| 10 月 12 日：三家机制及差距 | 下方六份恢复报告 | 留在未合并 [PR #5](https://github.com/tantalum666/FYP/pull/5)，当前分支原来没有这六个文件 |
| 10 月 14–15 日：产品拆解与托管模型架构 | [产品拆解](../docs/tooling-and-review/companion-product-teardown.md)、[架构讨论](../docs/tooling-and-review/companion-architecture.md) | 已有云电脑、连接器、记忆、调度与审批结论；把另一款 Dot 放进主体比较，且旧分支链接没有完整列出 Grok |
| 10 月 29 日：权限与交互 | [权限体验方案](../planning/2026-10-29/assistant-permission-ux.md) | 参考了 Muse／Dot，但当轮明确没有核验 Grok 的具体控制；这不能被当作完整三家复核 |
| 10 月 30 日：真实应用执行 | [执行 QA](../output/qa/2026-10-30-application-execution/verification.md) | Chromium／Calc／Writer 的受控脚本、版本与恢复已实跑；没有完成自主邮件／购物 Agent |

从 PR #5 的固定提交 `11dc2b84cebe6e8250b28ca4442fc91f0dfec676` 恢复了 **6 份、原始 1,304 行／205,227 字节**的项目研究。每份都有历史标记；指向旧代码的链接固定到原提交。10月30日该轮只恢复文档；10月31日已按当前核心完成[兼容代码整合](../desk-companion/docs/pr5-integration.md)并合并PR5，见[实际回执](../output/qa/2026-10-31-pr5-repair/publication.json)。原始 Git blob、SHA-256 和恢复变换见[清单](../output/qa/2026-10-30-agent-research-recovery/historical-inventory.json)。

- Muse：[机制与公开接口](2026-10-12-personal-agents/muse.md)／[能力差距](2026-10-12-personal-agents/muse-capability-gap.md)
- Dot：[机制与可复用原语](2026-10-12-personal-agents/dot.md)／[能力差距](2026-10-12-personal-agents/dot-capability-gap.md)
- Grok Bot：[机制与公开接口](2026-10-12-personal-agents/grok.md)／[能力差距](2026-10-12-personal-agents/grok-capability-gap.md)

这些旧差距报告已经警告过“测试很多、能写笔记、具备记忆”不能替代完整跨应用工作。后续实现获得了真实进展，但主交付门槛没有持续指向用户的完整生活事务，这是需要修正的衔接问题。

## 2. 三家究竟怎样实现用户看到的体验

下面区分 **官方公开机制／产品行为** 与 **FYP 工程建议**。本轮没有登录竞品做行为实验，没有测量其成功率，也没有取得其私有源代码或内部提示词。

### Grok Bot：持久电脑、工具连接与可复用流程

官方说明：同一账号的 Bots 共用一台持久云电脑及文件／浏览器会话，各有操作画面；现成连接器处理结构化业务，缺少接口时使用浏览器。工作可在客户端关闭后继续。它保留上下文，把经过验证的流程保存为 skill，再由 routine 在时间或事件到来时启动。[概览](https://docs.x.ai/grok-bot/overview)、[电脑与应用](https://docs.x.ai/grok-bot/computer-and-apps)、[Skills 与 routines](https://docs.x.ai/grok-bot/skills-routines-and-automations)

**邮件并非只有一种接法。** Gmail／Outlook 是用户自己的邮箱连接；Bot 自有地址是另一项功能。自有邮箱收到邮件后，要有对应 routine 才启动工作；后台来信产生的外发邮件默认停在草稿，需要 Send。不能把“已连接邮箱”说成“已经自动监控并发送”。[邮箱与触发行为](https://docs.x.ai/grok-bot/computer-and-apps#give-your-bots-an-email-address)

**付款路径也不同。** 官方 Vault 文档区分已保存银行卡的自动填入与 Link 单次支付：后者展示商家／商品／总价并要求批准。购买动作的 Auto Review、银行卡填入及银行验证是不同环节，不能从“可自动填卡”推出任意购买都无须判断。[Vault 付款](https://docs.x.ai/grok-bot/vault#pay-for-things)、[审批规则](https://docs.x.ai/grok-bot/approvals-security-and-privacy)

其云运行与模型选择是成品服务的一部分；当前文档不保证固定模型供应商组合。接入 xAI 推理 API，不会自动获得 Grok Bot 的账户、电脑、routine 和 Vault。[公开架构](https://docs.x.ai/grok-bot/security)

### Meta Muse：常驻 Agent、浏览器与独立动作授权

Meta 公开了每用户 Linux VM、受限 Agent 运行区、区外凭据／连接器服务和独立 Sentinel。浏览器由单独的 broker 管理，Agent 获取受控页面观察并操作；用户接管时暂停 Agent。关键是模型、真实软件、账户使用和授权系统共同工作。[公开实现说明](https://research.meta.ai/blog/security-and-safety-for-ai-agents-our-approach-with-muse)

其目标／事件／时间触发用于持续推进任务，完成后台检查后再判断是否值得通知。设计文章直接举了学校邮件、家庭日历、购物车和预约的例子，并提供 Goals、活动记录和可编辑记忆。[设计说明](https://introducing.muse.ai/)

**购物可以走到成交，不能等同于只提供链接。** Meta 的发布说明包括旅行预订及浏览器交易；其安全文章写明已存卡网站也逐笔核对购买，Link 采用绑定商家、金额和有效期的一次性卡号。[发布说明](https://about.fb.com/news/2026/09/introducing-muse-personal-ai-agent/)、[购买机制](https://research.meta.ai/blog/security-and-safety-for-ai-agents-our-approach-with-muse#purchases)

这些是厂商公开描述，尚不是我们复现的能力；FYP 不能因为能调用一个 Meta 模型，就宣称继承 Muse 的钱包和云基础设施。

### OpenAI Your dot：长期责任、选时唤醒与后台委派

Dot 把持续责任、固定日程及受支持事件分开管理，能暂停后再唤醒，也能把工作交给后台任务。语音通话结束不必结束已交代的工作；云任务可在用户设备离线时继续，本地电脑任务则仍需要该电脑在线。[产品说明](https://learn.chatgpt.com/docs/dots)

它结合当前上下文、相关 ChatGPT memory 和自己的持久笔记。主动研究读取可访问资料并形成发现；后续对外行动另受权限约束。连接工具和建立监控任务是两个动作。[任务与记忆](https://learn.chatgpt.com/docs/dots/tasks-and-memory)

操作审查使用用户指令、既有授权和规则，分别决定继续、询问或交给本人。产品体验是“持续负责并在必要时回来”，不能简化成每隔几分钟调用一次聊天模型。[控制说明](https://learn.chatgpt.com/docs/dots/controls)

## 3. 此次发现的旧结论与回答偏差

| 旧说法／遗漏 | 30 日核对后的处理 |
|---|---|
| 旧拆解把 New Computer Dot 作为可能主对象 | 当前对象固定为用户在 10 月 3 日已明确的 OpenAI Your dot；旧产品只作历史附录 |
| Grok 审批大约 10 分钟到期 | 当前官方说明：由聊天请求发起的卡片不按计时器到期；后台／routine 卡片为 30 分钟，另有关闭条件。旧数字保留历史，不用于当前设计 |
| Muse 发布页曾获取失败，只能依赖部分二手材料 | 本轮已成功打开 Meta 发布原文；不能继续把此前 HTTP 403 当作当前不可读 |
| 三家付款能力被笼统描述 | 分清 Muse 逐笔批准、Grok Vault 卡片使用与 Link 单次批准；Dot 依据具体工具／授权，未核实的商家路径不填入结论 |
| 只建议 Linux 装 Codex，就像已经解决个人 Agent 主体 | Codex 是可选执行框架。此前 Dot 研究还包含 managed Agents API／Agents SDK／Responses 等路径；连接器、责任状态、触发、通知和交易结果仍要由产品接好 |
| 旧研究未合并，因此当前像“从未研究” | 已恢复六份文本、固定来源提交并加入根入口／产品／交接；代码分支是否合并与研究是否可用分别管理 |

Grok 审批变更见[当前原文](https://docs.x.ai/grok-bot/approvals-security-and-privacy#if-you-dont-answer)。API 候选本轮只重新确认了 [Agents API 总览](https://developers.openai.com/api/docs/guides/agents-api/overview)：它提供托管 Codex harness 和会话／编排／恢复，但不是可直接嵌入的 Dot 成品。账号可用性、具体 SDK 版本、费用和与 FYP 的协议兼容尚未测试；Linux CLI／SDK 的前轮建议仍是候选，不能替代工程对照。

## 4. 对 FYP 源码的当前对照

以下是当前分支代码事实，不是把旧 PR #5 的能力移算到现有实现。

| 用户可感受到的能力 | 已有基础／证据 | 当前缺口 |
|---|---|---|
| 交代一个目标后独立做多步工作 | `TaskService`、既有作业队列、应用阶段与依赖／结果；复杂文档任务由脚本实跑；2026-11-06 起普通文字、未见来源版式、已复核语音快照和语音复核页都可以把改口送进已有 Work，并在同一条对话显示一份已核验报告文件。2026-11-07 起同一条对话的状态提问会再次读出这一条已核验结果。明确的继续请求会把这一次运行离线推进一步；运行仍开着时，下一次明确请求再推进一步。已结束、已取消、已失败或已过期则不再开始 | 真实模型受控浏览器多步任务已实测；跨子任务全自主编排与复杂办公Work仍未验收。短 HTTP 循环仍不会在无人要求时连续做完。确定性运行结束后不会被悄悄重开。真实商家账号仍未验收，Gmail自测见顶部更新 |
| 自动跟踪真实邮件并提出建议 | 事务、进展、规则检查、有限后台建议、记忆、通知入口；2026-11-03 离线样本已有游标、同一线程到同一事务、带来源的草稿和有意义通知 | Mac Gmail已于11月8日完成FYP原生自测发信与独立读回；16日Mac/Pi新授权和真实GET通过。17日新增选定线程的有界元数据跟进、同一事务记录和原线程回复，本地协议/UI通过；真实持续验收、全邮箱增量同步和Outlook授权仍未完成 |
| 已有关联邮件变化后继续原任务 | 任务版本、去重、权限和旧结果恢复；离线后续回复／改期更新同一事务 | 选定Gmail/Outlook线程可写入同一事务的来源记录并合并通知，不擅自修改进度/截止；本地协议/UI通过，真实账户的持续验收仍待 |
| 一句话买常用纸巾 | 语音工具通道、任务状态、单次／持续软件权限、应用结果核验；离线购物夹具可把同一商品或订单记到同一事务和暂停的 Work，建议只作为待批准草稿 | 新通用浏览器可操作公开网站和保存状态；购物条件已由真实OpenAI在明确标注的演练页实跑；真实京东遇验证即停，没有真实商家账号、库存承诺、地址授权、支付或订单查询。见[离线购物契约](../desk-companion/docs/shopping-fixtures.md) |
| 订机票 | 本地日历／任务与通用浏览器；演练页已实测日期、人数、行李、费用和跨日到达 | 没有航班搜索／票价规则／旅客资料授权、报价再核、预订／支付／出票状态和变更跟踪 |
| 用户离开后持续工作并收到通知 | 服务运行时可持续检查；通知 UI／配置存在 | 可靠的常驻运行、邮箱事件入口及真实离线手机推送尚未交付；关闭页面、电脑休眠和云主机在线须分别说明 |

源码依据：[Google 当前只读日历范围](../desk-companion/backend/desk/google_calendar.py)、[任务检查](../desk-companion/backend/desk/tasks.py)、[后台文字建议](../desk-companion/backend/desk/text_ai.py)、[Agent loop](../desk-companion/backend/desk/agent_loop.py)、[权限种类](../desk-companion/backend/desk/permissions.py)、[应用操作模型](../desk-companion/backend/desk/application_models.py)、[当前执行契约](../desk-companion/docs/application-execution.md)。`NoticeInbox` 是应用通知，不是邮箱接入。

**2026-11-03 工程补充：**离线日程夹具把本地事件映射进现有事务、日历记录、建议草稿和通知。安静时段的通知先保留，再由现有规则 tick 经 Notifier 发出。可移植 JSON 备份包含日程游标，恢复后再次同步仍是同一事务。这不是第三条旅行验收，也没有连接 Google／Outlook 或任何真实日历账号。邮箱、购物和日程现共同纳入11月4日审查整合；它们仍然只是离线样本。[离线日程契约](../desk-companion/docs/offline-calendar-journey.md)。

**2026-11-10 工程补充：**一条已经保存的记忆可以经拥有者批准，在指定本地时间由 Alice 提起一次。安静时段或关闭主动提醒会推迟同一条，不另开第二条；忘掉或到期则取消，并且不把原文放进通知。这不读取邮箱，也不代替事务自己的跟进。[契约](../desk-companion/docs/memory-followups.md)。

## 5. 从目标体验推导下一批实现，而不是再做一次功能清单

本节是 **FYP 工程建议**。用户已明确想要邮件跟踪、生活事务代办和语音入口；下面的先后顺序、字段与验收方法由工程方案提出，不构成采购／发信／扣款授权。

```mermaid
flowchart LR
  Input[用户语音或文字] --> Core[同一事务与责任状态]
  Event[已连接来源的新变化] --> Core
  Timer[保存的复查时点] --> Core
  Core --> Agent[规划并选择下一步]
  Agent --> Policy[现有权限和动作核对]
  Policy --> Tools[连接器 API 或受控浏览器]
  Tools --> Evidence[来源记录与实际结果]
  Evidence --> Core
  Core --> Notice[有意义的结果或待决定事项]
```

### 第一条真实验收：邮件到事务再到建议

选择一个用户授权的真实邮箱及明确范围。首次同步、增量游标和每次处理结果持久保存；重复事件不重复建事务。把同一线程的截止日期、待回复对象、等待事项与已有事务关联。只有重要变化、临近期限或需要选择时通知；用户说“处理好了”后读取新依据并关闭对应跟进。

通过标准：新邮件／后续回复／改期正确更新同一事务；无变化不反复提醒；断线补偿不遗漏、重启不重复；撤销邮箱连接立即停止读取；建议可追溯到邮件及观察时间。**最终必须有真实邮箱与实际通知证据，离线样本只用于开发，不能替代验收。** 发信从单独可审阅草稿和具体授权开始，不把收到邮件当成发件人对 Agent 的指令。

复用 `TaskService`、`PermissionService`、现有通知和状态版本；为来源接入增加明确职责，不另开完整平行任务系统。把“模型做完一个动作之后如何继续”放进这条旅程一并验证，Codex／Agents API／自有 loop 是可替换的实现候选。

### 第二条真实验收：语音购买常用纸巾

先保存经过用户确认的商品偏好、数量、可用商家、含运费预算、允许替代条件及地址使用范围。语音请求建立一件采购事务，读取当次商品与库存、核算总额、准备订单，在该渠道要求的授权点取得决定，再查询订单结果。需要本人验证时保留已完成步骤，结束验证后继续。

通过标准：没有换错规格／数量，没有漏算运费；价格或商家变化重新核对；不因一次语音重复识别创建两单；失去下单回执时先查询订单；只有实际订单回执才报告下单成功，支付失败不写成购买完成。支付凭据交给符合要求的支付服务／安全表单，不把完整卡号或密码放进模型上下文。支持的最终自动化范围由具体商家、支付接口和用户授权决定。

2026-11-03 的离线夹具只覆盖重复、乱序、断线、撤销、重启、同一事务续接、无意义变化不通知，以及草稿必须由拥有者批准。可移植备份可以恢复购物游标，恢复后再次同步不会另开事务。它不读取真实商店，也不结账。

### 第三条真实验收：旅行准备到明确的预订状态

接入可用航班／预订渠道，结合用户确认的日期、机场、行李、乘机人资料及预算进行比较。所选航班在提交前重新核验价格和退改限制；待支付、已付款、已预订、已出票分别记录。确认邮件和后续航变进入同一个旅行事务，连接回邮件跟踪能力。

通过标准：日期／机场／时区正确，行李和总价完整，真实预订编号与出票依据可读回；失败、超时或改价不重复付款，不把一次搜索结果当已保留票价。这一阶段当前没有真实外部接口或付款实测。

## 6. 以后从这里恢复，不再丢失研究线

- 根 `START_HERE_NEXT_CHAT.md`、`product.md` 和 `handoff.md` 必须指向本页。下一步同时写出用户旅程与对应代码缺口，不能只剩一个底层模块名。
- 当前事实优先于历史供应商建议、接口价格和旧测试数字；本页再链接带日期的原始研究。旧 PR 只取有用的文档／设计证据，不以恢复研究为名混入另一套运行核心。
- 验收按“真实来源 → 计划 → 实际操作 → 独立结果 → 后续跟进”记录；本地测试数量、生成一份文件或模型一句“完成”都不能代替整条旅程。
- 资料恢复、公开原文核验、实际竞品操作和 FYP 实现测试分别记录。10月30日轮只完成前两类及源码差距审查；11月6日新增实现与浏览器验收在本页顶部单独链接。

本轮[阅读／来源／验证记录](../output/qa/2026-10-30-agent-research-recovery/verification.md)。软件执行里程碑及研究现已通过 [PR #70](https://github.com/tantalum666/FYP/pull/70) 合入 main。旧 PR5 的[原始阻塞](../output/qa/2026-10-30-all-pr-review/verification.md)已在31日通过兼容整合修复，现以[当前契约与证据](../desk-companion/docs/pr5-integration.md)恢复；本页没有把邮件、购物、订票或最终 AI 选型写成完成。
