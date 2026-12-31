# Group 2 Project Contract

## 当前要求从这里查

Alice 是 Desk Companion 的个人助理。普通对话承接文字、语音、网页和设备操作。先理解目标和可用资料，再核对有后果的操作，最后能从原记录查回结果。软件和 AI 是本阶段重点。一次查价、保存安排或换设备不会自动授权购买。

- **接续工作**　[项目约定](AGENTS.md) · [当前目标、工作树和实际版本](handoff.md) · [工作流](workflow.md) · [结果验收](quality-gates.md)。这里定义行为，交接只记本次进度，[决定日志](decision-log.md)解释取舍，[工作日志](work-log.md)和 QA 记录当时证据。
- **磁盘与回滚**　按[两版保留流程](workflow.md#磁盘与版本保留)管理本项目的发布产物和开发临时副本。保留在用版本、上一可回滚版本和各自所需的恢复资料。
- **设备和数据**　先看下方 12 月 29 日和 28 日要求。同一常在线服务内按登录、授权期和原单接续。Mac 本机资料、服务资料、模拟器及实体设备分别核对。
- **个人安排、购物和语音**　依次查 12 月 30 日本人结账、商城商品与指定商户、27 日跨任务安排、26 日行程及实时语音、13 日 Shopify 核验和 12 日晚供应商范围。旧商户、旧模型、旧预算和早期设备结论仅适用于原记录。遇到要求变化以用户最新明确指令和本页较新适用章节为准，保留未被取代的细节。
- **软件规范**　涉及个人 Agent、Muse、Dot、Grok、邮件跟进、购物或旅行时先查[研究总入口](research/personal-agent-research-index.md)的相应章节，保留旧分支上有依据的研究。按改动查[维护职责](desk-companion/docs/software-maintenance.md)、[界面文案](desk-companion/docs/ui-copy.md)、[授权](desk-companion/docs/assistant-permissions.md)、[共享设备](desk-companion/docs/shared-desk.md)、[安排](desk-companion/docs/personal-plans.md)、[购物](desk-companion/docs/shopify-catalog.md)及[航旅](desk-companion/docs/live-flight-agent.md)。
- **学校与硬件**　[组员资料](planning/2026-09-14/group-2-details.json) · [原件索引](inputs/README.md) · [Pi 运行](desk-companion/docs/pi-application-runtime.md) · [姿态](desk-companion/docs/li-posture-monitor.md)。最新私人提交副本由日常资料目录保管。

## 12 月 30 日 · 本人结账和付款记录

Amazon、eBay、Shopee 的商品核对后可选「本人结账」。先保存站点、商品、规格、数量和参考价，再打开对应商品页面。本人在商城决定是否付款、核对最终总额。回到 Alice 可以登记已付、未付或仍待核对。保存实际币种、含税运总额和件数，可另填订单号末四位、登记累计退款或更正。原站跳转、口头答复或本人登记均不能作为商家已收款的证据。

聊天和购买记录使用同一笔。已进入原站或结果未明时，先查原单。在个人 Mac 上本人可按笔选择允许原浏览器在登录自然到期后恢复，主动退出撤销。恢复不续期登录、不提供新的付款授权。常在线服务按同一拥有者、当前任务和有效隐私范围处理，改动本人记录前要先接手。

测试时可按有来源的商品小计在单独的 Stripe 沙盒试付，也可独立演练 Zinc 配送。核对测试商户原始明细、扣款和退款。正式的 Zinc 游客预览仅用于符合条件的美国站 Amazon、eBay 和美国收货，由本人单独选择并核对。不能自动转入正式支付，不能把这条路径解释为支持香港配送。

[操作与限制](desk-companion/docs/marketplace-checkout.md) · [验证与缺口](output/qa/2026-12-30-alice-owner-checkout/verification.md)

## 12 月 30 日 · 商城商品与演练

Amazon、eBay 与 Shopee 从普通对话或对应的公开商品链接进入。按用户指定站点、地区、商品编号、规格和数量选择。索引价与店铺可售性分开核实。未核实运税、库存、新旧或评价时，不能承诺可买或性价比最高。选款、改口、补数量和换页都不授权交易。曾选的方案改变时，旧的确认页失效。

本人可以另选 Zinc 沙盒模拟同一链接。确认页分开显示商品参考、虚构收件信息、独立的模拟金额和费用口径。核对原始订单、授权、扣款与配送。未决只能先查原单。平台测试、独立演练和原商城购买分别验收。原生订单仍按原商城的确认、付款、取消和退款凭证验收。平台条件不足就明确停在哪一步。

[入口及配置](desk-companion/docs/marketplace-checkout.md) · [逐站证据](output/qa/2026-12-30-alice-marketplaces/verification.md)

## 12 月 30 日 · 指定购物与订房渠道

未指定时，日常购物继续用 Shopify，航旅继续用 Nuitée。点名其他商户、要求排除默认平台、提供公开链接或改口时，以本次明确条件为准。换词、分开发日期和仅更正款式不能自动换店。渠道不明确时先澄清。语音转写可能有误，最终按商家、商品或房型、数量、日期、币种和金额核对。搜索、比较、选择与批准浏览都不代表付款。

实际网站可以查公开商品或全程房价，必要时在本人批准的网页范围内核对。展示价格要说明来源、平台、地区和未核实费用。不能证明有货或有房时交回对应网站。一般购买或预订由本人在原站确认，另选的美国配送按上方本人结账流程单独核对。不能静默转成测试订单或换另一家商户。收到原单之前不得表示成交。

另外提供明确点名的 WooCommerce 测试店和 Mews 演示旅馆。测试支付、未付款的演示预订和真实交易分别展示。只有原登录核对同一份有效报价并确认才可提交。已提交或结果未明时只查原单。即使页面重载或服务重启，另一登录也不能取得未提交报价的确认权。[入口与配置](desk-companion/docs/other-merchants.md) · [范围与实际证据](output/qa/2026-12-30-alice-options/verification.md)

## 12 月 29 日 · 日常服务入口

本人测试的首选入口是已经连接模型、语音和获准商户的日常服务。Mac 使用 8831，手机和 Pi 使用独立的常在线服务。隔离运行仅用于验证，没有接入模型或商户的样例页不作为日常交付。服务连接、沙盒查价、测试支付、真实商品和真实预订资格必须分别说明。

新测试机票按当次批准时的测试账户办理。遇到明确过期或缺少配置，停止显示不可用的付款与跨设备确认入口。历史订单始终核对原账户，已提交的未决交易不得重放。临时网络错误可以恢复，不改变原授权、账期和金额。当前版本及状态见[交接](handoff.md)。

## 12 月 29 日 · 日常使用、主动执行与可靠性

普通用户可以从原有文字、语音和任务入口提出最终目标。Alice 应在拥有者允许的范围内查日程、待办、已关注的邮件和个人偏好，先给可执行的一步，说明时间约束及核实过的来源。项目准备遇到冲突时提供可行的试排。出游时综合机票、住宿、行李、总价和时间，标明失败与缺项。用户改口后保留仍有效的条件和既有进度，未确认不替换原安排。

询价、选项核对、转移确认权及付款各自独立。未指定其他渠道时，新的常规购物使用 Shopify 目录，机酒使用 Nuitée。只接通查价时不得许诺能付款。真实查询不能自行降级成测试成交。结果不明时先查回本次原业务记录。拒绝访问、未核实和部分成功要在原对话中说明。语音播报和卡片保持同一份结果。长期偏好由本人确认，临时替人选购不得改变默认值。

网页、手机和常亮屏应能回到原任务。进度、预约、草稿、语音占用、登录和承诺范围要分别保留或释放。服务端在提交前重新检查身份、版本与金额。更换设备不能扩大授权或重放交易。共享服务的日常功能不能依赖 Mac。保留本机和常在线资料的独立边界。

[逐项验收和关键反例](output/qa/2026-12-29-alice-daily/verification.md)分别说明隔离验证、真实读取、实机及授权边界。界面可见、实际播放、外部结果和实际安装要分开核实。

## 12 月 28 日 · 手机与 Pi 可以独立使用 Alice

用户要求 Mac 关机时，联网的 Pi 和手机仍能使用 Alice 并接续购物、订房和机票测试。登录同一常在线服务后，可以从普通对话查看已保存的安排和已提交的测试订单。换设备处理未付款的预订时，只转移选定的有效确认页。原设备失去确认权，接收设备需重新核对。

货品规格、数量、商户、订单、已付金额、预订确认和机票签发各按原记录核实。查价、云端浏览、选中商品和换设备均不授予付款许可。设备未登录、多人抢同一确认页、网络中断或收款账号过期时不得补交订单。口述和屏幕操作共用这一规则。

Mac 本机资料保留在原处。显示日历检查结果时须说明实际读取的来源。远端语音唤醒在当前页面另行同意后才可传音。Mac 上的桌面工具不能成为手机或 Pi 完成日常操作的前提。[本次验收与实机边界](output/qa/2026-12-27-alice-everywhere/verification.md)。

## 12 月 27 日 · 从一个目标到后续安排

在普通对话里，Alice 应理解目标、检查本人允许使用的资料、比较相互制约的条件，并把可以一起做的步骤放入同一份安排。当前范围包括机酒、购物、聚餐和项目准备。可以一次说明演示日期、准备时长和采购要求，或分几次补充。只改时间不换商品，重新比价也不应改掉时间、数量和已完成的步骤。

本次明确要求优先。长期偏好按类别保存，支持核对、更正和删除。多次一致的已确认选择可以提示为候选，未经本人确认不能变成默认值。偏好不是付款许可。

安排预览不执行写入。核对后可以一起建立或更新私人待办、桌面日程及提醒。确认前重查时间冲突，不允许出现部分写入。已确认的出游条件可在原报价过期后重查，保持环境、航班、行李、房型与退订条件一致。单独选择跨天跟进后，才可以在登录自然到期以后继续按原条件读忙闲和查价，主动退出、停止或撤销授权后不能继续。日程、预约、订单、支付和出票分别以对应回执为准。

[四项体验及验收记录](output/qa/2026-12-27-personal-agent/verification.md)。

## 12 月 26 日 · 从出游意愿到机酒方案

在日常 Alice 对话里，说「我想去东京玩」就能启动旅行规划。本人已允许查看个人资料时，Alice 应核对桌面及已连接的 Google 主日历，避开整段出行的冲突，比较同一日期的往返航班和住宿。推荐需说明机酒小计、接驳与可玩时间的估算、跨日返程及主要取舍。日期、人数和出发地的默认值须让人看得见、改得动。偏好优先取自本次要求，再参考本人明确保存的习惯。

更改预算、日期、出发地、人数、行李或住宿区域后，保留仍适用的条件。当前卡片的顺序决定文字、语音和点击所指的选项。改聊其他事情后只有明确提及该行程才重新打开。选定前和打开机票或房型前重新核对日历。原选择冲突时可以重新规划，不能替本人选另一套。日历不可用、授权失效、供应商结果缺失、真实权限不足和超出预算都要区分。

规划只读。测试报价必须标明沙盒，真实报价要求不能降为演练。打开复核仍要沿用原报价和登录的批准边界。规划和选择均不会写入日历、预订机票或酒店、发起付款。模型调用正常计量。[本轮实现与验收](output/qa/2026-12-26-personal-trips/verification.md)。

## 12 月 26 日 · WebRTC 与持续跟进

日常网页和原生 iPhone 客户端在桌面允许、浏览器支持时优先准备 WebRTC。准备信令不采音，不发送个人历史。叫名仍在本机，触发后允许立即说话。只有登录、语音占用和用量检查通过才激活。激活之前准备失败可使用普通语音，已激活的通话不自动再开一条计费会话。通话建立、首个可用答复、实际播报、报价卡和确认回执分别验收。

普通通话保持一分钟空闲退出。可主动开启单次云端待机，最长十分钟。说明持续收音、费用和任何人声都可能唤起的边界。实时画面先本地预览，再逐次选择分享。停止分享、切走页面、进入待机或结束通话应停止发送。长待机和分享过画面的通话要求在屏幕确认软件修改。摄像头、对话、提醒均不授予购买权限。

价格提醒沿用当前拥有者、任务、登录和隐私范围。对 Shopify 的港币查询保存获准的条件，重新查货后核对库存、规格和小计。对已选测试酒店保留原酒店、日期、入住条件、房型、餐食和退款类别。明确问进度直接读已有状态，复杂说法由 Sol 调用同一只读工具。启动时确认，命中后提醒一次，后续购买另审。[本轮证据](output/qa/2026-12-26-alice-webrtc/verification.md)。

## 12 月 26 日 · Alice 语音

Mac 网页、原生 iPhone 客户端和 Pi 共用的语音服务统一请求 GPT-Live 1.2。文字和工具委派保留 GPT‑6.2 Sol，实际查价、选项核对与授权仍走原业务服务。切换版本不扩大工具权限。报价核对完毕不表示已经下单或付款。

默认音色保留 A3 v9。用户可在「助理风格」试听后另选音色。在「日历与助理」选择「多等一下」「自然」或「尽快回答」，下一次语音对话使用该回复时机。叫名优先在本地识别。只可播放经核对、匹配此声音和语种的固定应声。试听、接通、真正的答复与播放完毕分别验证。

[当前验收和设备范围](output/qa/2026-12-26-live12/verification.md)。

## 12 月 13 日 · Shopify 付款模式与原单核实

日常 Mac 已接通 Shopify 官方开发店和测试网关。真实商品与测试订单保留独立身份。商品卡到期后，购买记录可以核验原测试草稿。只有匹配的未付草稿能重新打开专属付款页，已付款则显示原订单编号和测试金额。没有真实消费、真实商户订单或配送。

同一批商品可以先按原卖家查价，再转为开发店测试付款。用户表达演练意图或明确创建测试草稿后，同一批结果不再提供真实商家结账，刷新、切页、改选和迟到的回包也要遵守。重新进行独立的普通查货不受此前测试限制。

确认处应显示商家实际返回的颜色、尺码或容量，以及购买数量和小计。重复的商品名只显示一次。语音补充相同序号可以直接接续核验，序号冲突则重新选款。只有已核实的未付款开发店草稿才能显示测试网关填写说明。

核实开发店付款时要读取完整交易并核对准确笔数，同一份草稿、订单和唯一成功的测试收款必须对应用户确认的小计。缺少证据、只有预授权或成功收款重复时均不显示成功。[当前验收](output/qa/2026-12-13-shopify-development-store/verification.md)。

## 12 月 12 日晚 · 日常购物、旅行与语音

- 新购物统一使用 Shopify。实货选项来自商家目录，显示本批匹配数和下一批入口。比较同币种、同规格、同数量的商品小计、评分和评论数，标明未核实的运费、税费及图案条件。换数量重新计算整单预算，后续页保留原序号。
- 演练付款需要自有 Shopify 开发店和 Test payment gateway。买家核价后明确创建测试草稿，付款完成后从原店读回测试订单和交易。未接通时保留实货查询，说明无法演练，不能转往原卖家的真实付款或旧测试店。已有 WooCommerce 回执及机票代理测试结算保留各自的原始绑定。
- 机票和酒店由 Nuitée Connect 查价、核价。普通表达由 Sol 和 Live 理解，明确序号或翻页可由现有服务直接执行。补充资料保持测试意图，否定真实购买不能切回生产模式。只有同一登录和报价的明确确认才能进入付款。资料提交、支付工具绑定、Hotels 和 Flights 授权逐项核实。
- 日常 Mac 的本地叫名识别在开始监听前准备模型，重新接入时隔离每次音频。设备应声、云端就绪和真正的答复分别计时。模型费用按本人授权的月度范围计量，保留用量和待结算估算，手动测试沿用本人账户的计量方式。

[当前范围、实测与待核验项](output/qa/2026-12-12-connect-shopify-live/verification.md)。

## 12 月 12 日早期记录 · 购物与航旅连续操作

日常 Alice 的文字、语音和点击共用同一份报价。用自然语言补资料时，保留当前商品的规格、数量或当前旅程的环境及条件。改换话题后，普通序号只应用于紧接着的报价。查询、比较、核价和付款各自有明确结果。确认付款始终对应当前登录的那一份最终报价。

- 普通购物查 Shopify 实货。同币种比较商品小计、评价与样本数，配送和税费以结账资料为准。测试商店用独立库存和测试付款。没有来自商家或付款方的凭据时，不能说已购买。
- 日常查票与酒店走 Nuitée。票价陆续显示，已显示的序号固定。房价失效可改选房型或保留酒店换日期。核价提供供应商返回的餐食、取消费用和时区。
- 在购买记录区分测试购物、机票和酒店。重新核验只读取原凭证，预授权与扣款分别标明。开启历史时保留问答和比较。恢复卡片仍需原登录权限。查看旧消息时，迟到的结果不能把阅读位置移走。

[日常对话验收](output/qa/2026-12-12-commerce-continuity/verification.md)。

## 12 月 7 日 · 日常对话的酒店沙盒付款

在原 Alice 文字对话明确请求测试酒店，选择房价后查看预约核对的房型、总价与可取得的退改信息。由用户确认后，同一 Nuitée 测试预订使用 Stripe 测试 Visa，界面回读原确认码和付款状态。[日常入口验收](output/qa/2026-12-07-alice-hotel-checkout/verification.md)。

## 12 月 7 日 · Nuitée 酒店查价与生产开通

日常 Alice 文字对话可查一间房的 Nuitée 酒店港币报价，使用明确的入住和退房日期、成人人数和旅客提供的国籍代码。明确指定沙盒时展示测试房价。生产航班和酒店使用独立加密的生产密钥。生产开通由真实商户资料、用户对条款的确认及供应商验证决定。[开通实况与验收](output/qa/2026-12-07-nuitee-setup/verification.md)。

## 12 月 6 日晚 · 航旅服务

日常 Mac 的新航班查询走 Nuitée Connect，旧 LetsFG 查询和订单保留为本地历史。查实时票价用开通 Flights 的生产密钥和供应商核价接口。明确要求测试时可继续使用 Nuitée 沙盒和 FYP 的 Stripe 测试付款。正式支付应以供应商报价、适用的 Stripe 收银流程和单笔确认绑定。酒店接口及当前 Link 资格见[查证与验收](output/qa/2026-12-06-nuitee-travel/verification.md)。

## 12 月 6 日晚 · 选票和测试卡

从日常 Alice 对话说「选第一个」或点航班行，都按当前列表重新核对选项。实时报价卡显示原卖方以及所需托运行李的总价能否核实。明确要求「帮我用测试卡购买这个航班」时，保留当前行程、人数与行李，在 Nuitée Connect 沙盒查独立测试报价。测试卡显示票源与测试付款，核对总价后由用户点一次确认。[验收](output/qa/2026-12-06-flight-selection/verification.md)。

## 12 月 6 日晚 · 日常网页首页

日常 Mac 网页把人物、字幕和输入区域留出各自的空间。语音进行时每次显示两行字幕。结束后首页展示一行可点开的回复预览，完整内容在原对话。有主动提醒时，在原对话工具栏显示「提醒」，按需展开全文与操作。桌面日历和待办各显示最多两条单行摘要，窄窗口并排各显示一条。完整列表仍从这两个入口进入。[验收](output/qa/2026-12-06-home-density/verification.md)。

## 12 月 6 日晚 · 首批票价与系统提醒

票源已有的有效报价可先在原对话展示，卡片提示是否还有报价与总价正在核对。无法取回状态时沿用已受理的查询，正式付款仍核对同一份最新最终报价。完整的语音查票请求一旦受理，Alice 说完一句进度并更新卡片。日常 Mac 首页观察通知中心的新增消息，恢复已过期的浏览器推送，遵循用户当前通用或详情预览以及安静时段。[实测](output/qa/2026-12-06-flight-voice-notifications/verification.md)。

## 12 月 6 日晚 · 自然叫名

用户按平常语速叫「Alice」或「爱丽丝」即可唤起对话，另可把请求接在名字后面。一次独立叫名的验收包括本地识别、网页接续语音和实际播放。对较慢、较轻的尾音也要独立回放验证。唤醒前的检查在设备本地进行。[日常 Mac 验收](output/qa/2026-12-06-wake-video/verification.md)。

## 12 月 6 日 · 对话内购买

购物与购票从日常对话的文字入口发起。明确的航线、旅客人数、日期与行李要求可直接交给票源。选项不明时，Alice 追问缺少的资料。测试票源须由用户明确选择。最终付款卡片显示旅客实际支付的整单金额。代理测试结算如存在可核实的换算尾差，票据显示供应商结算金额。[日常机票实测](output/qa/2026-12-06-haneda-chat/verification.md)。

## 2026-12-03 晚 · 日常 Mac 本人手动测试

用户要求本人手动测试暂不设本地 OpenAI 费用上限。签入这台 Mac 后，语音和文字按实际回执记账，普通测试可以连续进行。无人值守任务继续使用其原有额度。恢复手动限额需要重新选择原策略。[日常语音验收](output/qa/2026-12-03-owner-testing/verification.md)。

## 3 December 2026 · 连续语音等待一分钟

用户指定日常 GPT-Live 对话可等一分钟。用户停顿、改口或补充之前半句话时，在原通话继续，从最近一次说完重新计时。答复准备好就播放，真正静默一分钟后回到本地唤醒。业务工具继续按自己的执行时间与批准规则工作。[验收](output/qa/2026-12-03-conversation-pauses/verification.md)

12 月 3 日的购物和机票演示直接进入原有 Alice 对话。买家在输入框说「逛测试商店」或描述航班行程。查询后说「用测试卡」可沿用同一行程取得测试报价。真实票价请求沿用已连接的卖方，测试交易在报价中标明测试商户、测试旅客或测试卡，最后由用户确认。日常使用和教学共用 8831。[日常 Mac 验收](output/qa/2026-12-03-everyday-purchases/verification.md)

### 12 月 3 日 · 查价与买下后的去向

在已有购物回执上可按原清单和原商家重新核价。新价格、配送费和新付款各自核对。公开商家的单件价、课堂商店的整单应付金额以及航班的全体旅客含行李价在界面上明确标识。机票可比较整单总价和实际在途时间，重新核价后由用户确认。购后可查回商品、实扣或退款，核实名下客票，并从票据保存去程和回程到私人日历。[课堂验收](output/qa/2026-12-03-classroom-commerce/verification.md)

真实商品可在原款式上索取访客结账明细，查看商家币种、各项金额、全部提示和条款，在同一结账单继续。 整单到价提醒使用原商店或原航班条件。用户设定目标和期限，到价后自行决定是否按现价购买。

航班已列出后，用户可以继续补充机场、询问哪班最便宜，或让 Alice 重新核价所选航班。追问沿用当前行程，付款由买家在核价后确认。

同一笔购买可在多个页面重新核价。用户确认其中一份后，再打开旧报价可查回原订单。到价提醒关联这笔已完成购买。只有另行发起复购、重新核价并确认，才产生新的支付或出票。[验收与回执](output/qa/2026-12-03-classroom-commerce/verification.md)

## 2 December 2026 · 叫名、接话与语音恢复

开启本地唤醒后，准备监听时说出的名字也应被本地识别。Alice 播放答复时要区分环境音和用户真正开口打断。一次云端答复超时后，已开启的本地唤醒自动恢复，下次叫名才发起新的付费连接。首页的字幕、等待和播放提示切换时保持操作区稳定。[验收](output/qa/2026-12-02-voice-stability/verification.md)

同一句话要求先查日历再查待办时，每次查询的结果和对应的播放回执各自核对。连续查询可以在同一次语音连接中说完最后一项结果。

## 2 December 2026 · 唤醒、通知管理和角色编辑

用户说 Alice 或「爱丽丝」即可接续当前已授权麦克风进入语音。通知中心支持全部已读及清空，保留关联事项。角色与外观直接编辑当前模型的颜色、比例、表情、口型和视线，保存后应用到本机 Alice。日常设置移除诊断页面。[行为验收](output/qa/2026-12-02-wake-inbox-appearance/verification.md)。

## 2 December 2026 · 中文语序、待办截止与早晨简报

Alice 从整句话理解请求，可分别变更天气地点和日期。日、周、月历在截止日显示未完成的有期待办，并可打开原任务。简报同时说明当天日程、当天到期、逾期、未完成及示例数量。通知中心展开今天的简报时读取当前计划。自动跟进仍由每项待办自己的设置决定。[验收](output/qa/2026-12-02-language-and-agenda/verification.md)。

## 2 December 2026 · 对话、七日天气与通知预览

桌面刷新期间保留对话和阅读位置。普通对话支持直接查询指定地点未来数天的天气，在当地日期下逐日说明气温与降水。拥有者可选择仅显示新消息或在横幅和锁屏上显示提醒摘要，旧设置默认简略。 [行为验收](output/qa/2026-12-02-forecast-and-previews/verification.md)。

## 1 December 2026 · One ordinary Alice conversation

The owner wants to keep speaking and typing in one conversation, issue browser tasks there and expand a reply’s elapsed time for its actual work. Continue the retained home within the existing privacy preferences. Keep browser approval, account handoff and consequential actions bound to the original request. Explain a refused voice start at the stage that failed. [Acceptance](output/qa/2026-12-01-one-conversation/verification.md).

## 28 November · Reconfirming changed flight terms

After a seller changes a reviewed fare or its material terms, ordinary status inquiries must preserve the traveller’s right to decide again. If the original fare and baggage return, show them with the original payment and require a fresh confirmation before ticketing. A confirmed processor amount or currency mismatch also pauses booking. [Native journey and changed-term checks](output/qa/2026-11-28-native-flight-reconfirmation/verification.md).

## 27 November · Paying for a flight in Alice

The traveller reviews one specific itinerary, the requested baggage and the all-in amount in the conversation. The preferred flow uses that approval to charge the traveller’s bank card and complete ticketing. A changed amount or material term requires a new decision. An issuer may require cardholder authentication. If delegated card charging is unavailable, let the traveller complete payment inside the conversation, then retrieve the payment result and the carrier’s ticket-issuance evidence. [Provider assessment](output/qa/2026-11-27-delegated-travel-payments/verification.md#one-supplier-for-the-owners-card).

The enrolled desk supports an explicit Nuitée sandbox request for one test adult. Display the ticket and locator as soon as the supplier verifies them. Display a test charge only after the original processor confirms collection. [Observed traveller-card checkout](output/qa/2026-11-27-nuitee-traveller-card/verification.md).

## 26 November · Continuing personal assistance

When the owner accepts either airport, Alice searches every accepted route under the original dates, passenger and baggage requirements. The chat keeps live fares and baggage-verified totals distinct. An active request does not generate an immediate reminder to do what the owner just asked. [Ordinary-client acceptance](output/qa/2026-11-26-airport-choice-and-reminder/verification.md).

Opening a suggestion focuses its cited conversation card. Acknowledged suggestions remain available by date in Conversation and its Follow-up history while their sources can be verified. Explicitly seeded example tasks appear in the task list and stay separate from the owner's personal recommendations. Calendar navigation uses the main calendar toolbar. [Checks and examples](output/qa/2026-11-26-followup-history-and-year/verification.md).

In conversation, Follow up, Remind me later and Got it need distinct touch targets at phone widths. Settings titles and search hints must remain legible in both themes, including when opened directly from Home. [Rendered results](output/qa/2026-11-26-interface-readability/verification.md).

The owner authorized a six-month operating period with both calendar-day and calendar-month ceilings. Keep numerical limits and actual account figures in the operator’s private ledger. The Mac worker should keep checking during screen lock and respect quiet hours. The enrolled native Simulator can show a generic notification while the application is closed. Real-device push credentials are deferred. Opening a notification or source is a read action. Follow, snooze, acknowledgement, saving a reply draft and sending a message are explicit, separate actions. [Combined review and release](output/qa/2026-11-26-grok-and-locked-reminders/verification.md).

## 25 November · Quiet, continuous mail assistance

Closing the ordinary Alice page leaves the existing desk worker running on the awake, connected host. Opening Conversation should restore the original date and source of a previously delivered suggestion whose Gmail evidence can still be verified. New mail arriving ahead of an existing item, or a temporarily unavailable provider, must not by itself generate a second notification or establish that the owner finished the task. Quiet hours defer first alerts. A closed model allowance leaves the existing read-only inbox checks and explicit local action cues available. [Release and normal-account check](output/qa/2026-11-25-proactive-mail/verification.md).
## 25 November 2026 · One reminder when a followed thread receives a reply

After the owner chooses to follow a thread, one new reply raises one reminder on that same task. Chat keeps the evidence. Inbox can open the task. Quiet hours hold the reminder until they end. The owner can read the original message, then choose whether to draft a reply. Saving that draft does not send it. A missed or failed read is not shown as a confirmed new reply. Dismissing one reminder leaves a different one in place. A local mail sample covers this journey when paid reasoning or a live mailbox is unavailable. The sample and synthetic provider checks are not live-mailbox acceptance. [Contract](desk-companion/docs/mail-thread-followup.md) · [verification](output/qa/2026-11-25-followed-reply/verification.md).

## 25 November 2026 · Alice’s workspace

Home opens on Alice and the conversation. Today leads to a specific task or event. Desktop shows a task list beside the selected task. On a phone the same task has a full-width detail view, and Back restores the list and filters. Routine notices belong in Inbox. Group repeated morning and evening receipts there, keep each date and dismissal available, and link personal updates back to their conversation. Settings should lead directly to the effective permissions of a chosen app. [Workspace design and acceptance](output/qa/2026-11-25-workspace-redesign/verification.md).

## 25 November 2026 · Follow up from a proactive suggestion

When Conversation shows a cited proactive finding, the owner can open its Sources, choose Follow up on this, and get one private task bound to that finding. The same card then shows accurate live status for that task. Nothing is sent by that choice. Got it still dismisses without claiming an external effect. [Acceptance](output/qa/2026-11-25-initiative-followup/verification.md).

## 2026-11-24 Continue the owner's conversation and surface inbox changes

Home subtitles occupy at most two wrapped lines per page. Conversation retains the whole reply. The owner requested local continuity for ordinary text and opted into the final text of completed voice exchanges. Existing OpenAI destinations may use relevant previews and history within the approved ordinary operating budget. The active desk should discover actionable mail with no page open, show grounded suggestions in the conversation, honor quiet hours, and continue with local mail cues when paid reasoning is unavailable. Normal Gmail setup offers inbox reading and sending after review. Reminder-only users can choose a narrower grant. Reconnect preserves the active scope. A live flight quote shows the published fare while the bag-inclusive total is pending. The owner approves a purchase against current commercial terms. [Acceptance](output/qa/2026-11-24-continuity/verification.md).

## 2026-11-23 Reviewed mixed baskets and imported calendar changes

A shopping request can include up to eight entries, quoted as one cart with one shipping calculation. Material line changes need fresh approval even if the total falls or stays the same. Keep older single-item orders readable. [Checkout acceptance](output/qa/2026-11-23-api-astra-team/basket/verification.md). Google Calendar owners can review already imported copies for a selected period, preserve local edits and keep unverified missing source entries. [Calendar behavior](desk-companion/docs/google-calendar-refresh.md).

## 2026-11-23 Add a confirmed flight to the desk calendar

Alice can use the verified flight receipt from this conversation to prepare a private local calendar event. Show the complete itinerary in the desk timezone, wait for a separate calendar confirmation and read the saved event back. A repeat action must preserve a later local edit or deletion. [Journey](desk-companion/docs/conversation-flight-booking.md#add-a-booked-test-flight-to-the-desk-calendar).

## 2026-11-23 Buy an identified fare from an ordinary conversation

A request to buy a displayed fare opens the original signed-in owner's review. If its login has expired, ask for the trip in the current conversation and obtain a new decision before sharing it with a seller. Alice can check the selected seller for missing luggage rules and total, and present a bookable supplier offer once available. Show the exact itinerary, party, baggage coverage, currency and total for the owner's decision. Reprice before submitting. A change requires a fresh decision, and a missing supplier acknowledgement must never trigger a second booking. Confirm completion from the original reservation and matching captured amount. Keep listening controls compact, display the numeric amount and use the same precise value in speech. [Release acceptance](output/qa/2026-11-23-owner-flow-hotfix/verification.md).

## 2026-11-23 Ask Alice for weather at a destination

Alice answers ordinary weather and rain questions in the conversation language. Use the destination’s local date and distinguish station readings, model estimates and forecasts. Include the range and precipitation outlook available for the requested day. Keep Hong Kong Observatory observations and official local and nine-day forecasts. Resolve a city, a uniquely identified fixed site such as an airport, or explicitly supplied coordinates. Ask for a country, region or coordinates when a place cannot be identified. If only the station temperature is available on a daily weather or rain request, say that today's rain forecast is unavailable. Treat a reported zero probability or zero rainfall as useful data. The Home weather preference and device location permission remain owner-controlled. [Public weather acceptance](output/qa/2026-11-23-global-weather/verification.md).

## 2026-11-22 Match flight choices to the owner’s calendar

When asked to avoid existing commitments, Alice checks the published itinerary against the locally saved busy calendar. Show only verified fits within the owner’s search constraints, keep overnight arrival dates visible and recheck the calendar at confirmation. If the owner’s schedule changes, offer a different unbooked fare under the same constraints and ask for a fresh decision. The normal home remains one line. [Acceptance](output/qa/2026-11-22-calendar-aware-fares/verification.md).

## 2026-11-21 Focus the conversation and follow an approved order

Alice’s home shows one short current result or a link to review a quote. In Conversation, a transaction has one current presentation. Older orders and itemized receipts open on demand. A flight choice requests a fresh quote. Changed prices still require explicit approval. Once work is underway the desk can check the original order while the conversation is away and bring back a verified result or a necessary decision in that same login and chat. Preserve drafts, account privacy and the active review. [Native comparison and follow-up](output/qa/2026-11-21-quiet-order-followup/verification.md).

## 2026-11-21 Buyer cancellations and unavailable flights in ordinary chat

For a paid shippable test purchase, the owner can request a full pre-dispatch cancellation and reopen the original charge, refund and net. For a flight, allow an owner to stop an active supplier booking and separately verify its hold, charge and booking reference. Preserve the seller’s post-ticketing rules. If the selected flight is unavailable, offer eligible alternatives with local times and all-in sandbox fares, and await the owner’s new selection and approval. The Simulator verified Woo order #21 at HK$12 refunded in full and a released HK$52 LetsFG hold. [Acceptance](output/qa/2026-11-21-commerce-aftercare/verification.md).

## 2026-11-20 Overseas marketplace shopping and cancellation

The separate Link Agent Wallet acceptance uses the official CLI and the owner-connected FYP profile. Link approved a 180-day recurring test authorization of US$500 per month for the FYP sandbox. The testing path limits each order to US$10. The US$1 tissue order remains unpaid. The original issuer response contained Link's published test fixture, which fails the card-number checksum required at this checkout. The operator supports the two scope formats observed across authorizations and refreshes. [Payment evidence](output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md#approved-recurring-test-allowance) · [Issuer fixture diagnosis](output/qa/2026-11-20-link-wallet-diagnosis/verification.md).

The owner selected overseas sandboxes first. A marketplace acceptance needs an all-in quote, the owner's approval, a paid sandbox order, immediate buyer cancellation before dispatch, any required seller decision, and a completed full refund matching the same order and currency. Reconfirm changed checkout terms through the existing approval flow. A verified Amazon Pay test buyer completed a US$14.30 KitchenSmart demo order. On the separate FYP merchant, the same buyer paid US$1.00 for pocket tissues via Amazon Pay. The full refund reached `succeeded` and the hosted receipt showed US$0.00 net. The earlier standard Visa control refunded US$0.75. eBay rejected activation. The owner confirmed submission of the official registration review. [Current account status](output/qa/2026-11-21-shopping-next-step/verification.md). The buyer-side marketplace cancellation and the installed Alice WooCommerce shopping path have separate acceptance records. [Provider evidence](output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md).

## 2026-11-19 Shopping in ordinary Alice conversation (historical merchant)

The owner can name one product and quantity in regular chat. WooCommerce quotes the product, selected Hong Kong delivery rate and HKD total. A changed checkout needs a new owner decision, including for a lower amount. The desk reopens the Woo order, Stripe PaymentIntent and captured test Charge. Native acceptance produced order #17 at HK$46 from an original HK$42 quote. [Product behavior](desk-companion/docs/conversation-shopping.md) · [acceptance](output/qa/2026-11-19-alice-shopping-conversation/verification.md).

## 2026-11-19 Owner-approved flight booking in ordinary Alice chat (historical provider)

Use LetsFG for simulated bookings. The owner sees the exact flight and HKD total before booking and must separately approve a supplier increase. Alice checks the original provider record for a matching PNR and captured amount. The iPhone 17 Pro Simulator completed FR4315 at HK$36.25 after an initial HK$34 quote. [Product behavior](desk-companion/docs/conversation-flight-booking.md) · [device and provider evidence](output/qa/2026-11-19-alice-flight-conversation/verification.md).

## 2026-11-19 Flight booking sandbox

Use LetsFG’s public sandbox for the FYP booking flow with synthetic passenger data. The initial provider acceptance covers a Hong Kong to Tokyo search, matching test reservation and capture, duplicate suppression, and release of a price-increase hold after refusal. Kiwi remains the source for real public fare research. At the provider-only acceptance, ordinary Alice had quote authority. Its subsequent owner-confirmed sandbox booking capability is recorded above. An airline-hosted booking has separate evidence and access requirements. [Provider receipts and Singapore Airlines option](output/qa/2026-11-19-flight-booking-sandbox/verification.md).

## 2026-11-19 Original Pi and regional travel testing

The original Pi now runs the Web and native Simulator release `85e6aa94`. Its device screen showed Alice connected. Original data, A3 v9 and both Google grants passed on-device checks. For ticketing, Duffel’s current signup menu requires a listed incorporation jurisdiction and omits Hong Kong and mainland China. At that point a supplier booking receipt was still pending. [Pi and signup verification](output/qa/2026-11-19-pi-release/verification.md).

## 2026-11-19 Merchant sandbox payment acceptance

Two isolated FYP Stripe Checkout orders using a public test Visa and a simulated Link Checkout buyer were returned as paid by the provider, with independently matched payment intents and captured test charges. A deliberate refusal received zero. These are QA merchant payments. The live product continues to perform reviewed research, with buyer Agent Wallet authorization and independent travel-supplier order evidence still open. [Sandbox acceptance and supported platforms](output/qa/2026-11-19-test-checkouts/verification.md).

## 2026-11-19 Live flight search and cost reporting

Normal Web and native Simulator run `85e6aa94`. Alice can propose Kiwi.com's read-only flight connector for general flight requests. The owner's consent covers the displayed itinerary. The existing official OpenAI session invokes only the fare-search tool without a browser environment. Airline-specific website requests retain their selected source. The cheapest live HKG–HND result in the November 25 nonstop acceptance was HK$2,006 with one checked bag. Its weight and final payable amount remain unconfirmed. The diagnostics screen distinguishes official UTC cost reports from the local Hong Kong spending guard. [Current acceptance](output/qa/2026-11-19-flight-ledger/verification.md).

## 2026-11-19 Shopping and flight quotes in conversation

Alice can prepare a public price lookup, show its quantity or itinerary for approval, and return the price, its basis, source and observation time in the same conversation. The desk calculates eligible selling-unit and multi-buy subtotals. An airline minimum, unverified seat, or missing required baggage, taxes or delivery leaves the corresponding total unconfirmed. A follow-up reopens the saved receipt. Both purchases and ticket issuance remain outside this public research action. The implementation is on [PR 134](https://github.com/tantalum666/FYP/pull/134). The live shopping result, limitations of the two hosted airline runs, and native Safari handoff are recorded in [acceptance](output/qa/2026-11-19-shopping-flight/verification.md).

## 2026-11-18 Normal 6.2 Sol release

The owner selected GPT‑6.2 Sol for normal reasoning and the managed browser. Mac Web and native Simulator now run `00780e44`. Voice audio stays on GPT‑Live 1 with A3 version 9 and delegates to 6.2 Sol. The official browser's independent operator model is bound to admission and execution. The Pi was unavailable during the 18 November rollout. Its retained update was installed on 19 November. FYP API authorization runs through the end of 24 November under US$20 per Hong Kong day. [Delivery, real browser and budget receipt](output/qa/2026-11-18-sol62-deployment/verification.md).

## 2026-11-18 Live text model acceptance

The owner authorized one US$0.25 acceptance, explicitly chose client-side spending controls after the upstream budget field was rejected, and selected GPT‑6.2 Sol for the trial. The live session returned the configured Asia/Hong_Kong timezone, correctly compared Singapore in the same session and was deleted with independent 404 readback. Its 30,476 total tokens include 20,076 cached inputs. The test batch is closed. At the time of this isolated acceptance the installed text model was GPT‑6.1 Sol and the audio model was GPT‑Live 1. The subsequent rollout is recorded above. [Receipt](output/qa/2026-11-18-live-text-clock/verification.md).

## 2026-11-18 Ordinary conversations and paced proactive updates

Ordinary OpenAI text now uses official Sessions and Functions on the source branch. The business layer retains typed tools, owner approvals and effect receipts. A compatible follow-up reuses the same scoped session. Selected documents retain the existing Responses attachment path. Alice groups up to three current findings into one interruption and keeps each acknowledgment separate. [Text contract](desk-companion/docs/official-text-sessions.md) · [Research](research/2026-11-18-always-on-personal-agent.md) · [Verification](output/qa/2026-11-18-official-text-sessions/verification.md).

## 2026-11-18 Current priority: contextual proactive assistance and reviewed integration

Owner requests useful automatic follow-up without configuring a separate schedule or approving every read. Reviewed/fixed PR124–128 are now merged through [PR129](https://github.com/tantalum666/FYP/pull/129) atc51ece41, with all original merged statuses and tested-tree equality independently read back. [Publication receipt](output/qa/2026-11-17-proactive-agent-merge/publication.json). The implemented research path can analyze changes in saved facts, tasks, calendar and bounded connected-account previews when background inference is enabled. It supports citations, relevance filtering, quiet controls and deduplication. A fresh “follow this email” request starts read-only tracking under the existing proactivity preference, including Ask mode. Off pauses both research and mail checks. This supersedes the older requirement that every thread require another seven-day approval card; legacy manually approved grants retain their original expiry. Sending, purchases and general software writes retain their separate policies.

The new path reuses official OpenAI Responses with native strict structured output, without a custom agent loop. Multi-step browser tasks continue through official Agents; deliberate future scheduled reasoning should use official Automations. `AGENTS.md` now requires checking current official capabilities and exact API/SDK types before implementation. The subsequent ordinary-text migration is recorded above. [Proactive contract](desk-companion/docs/proactive-research.md), [research](research/2026-11-18-proactive-assistance-and-official-reuse.md).

Actual API tests exposed and repaired response timeouts and hosted-browser readiness/approval/cancellation/cleanup defects. Six real read-only research cases and a natural-language follow/stop flow passed; mail transport was synthetic. The final official hosted browser read a public catalogue, inspected stock, calculated a fictional shipping/currency comparison and deleted its session, with an independent result check. Earlier failed attempts are retained. [Current QA](output/qa/2026-11-17-proactive-agent-merge/verification.md) distinguishes local tests, real models, actual sites and untested merchant transactions.

On 18 November the owner requested the normal rollout and selected the iPhone Simulator for mobile acceptance. Mac Web, the rebuilt native app and the Raspberry Pi kiosk served `c607759e` in that rollout. Both servers retain their original stores, A3 version 9 and independent Gmail and Calendar grants. Background research was off on those hosts on 18 November. The prior US$5 batch is closed. The Pi retains its 2.4 GHz configured ceiling and enabled RTC timer. [Deployment evidence](output/qa/2026-11-18-three-end-rollout/verification.md).

## 2026-11-17 Replacement-adapter stability check

Owner replaced the adapter/charger and requested stability testing at original performance. Pi reported3000mA capability;8c67ddbe/Alice kiosk/API/application services active andCPU maximum2.4GHz. A planned10-minute observation ended on SSH timeout after485seconds/98samples:18samples showed current undervoltage/throttling, board ADC4.647–4.939V, temperatures47.7–77.9°C, all98local API health checks OK. Kernel events include fresh undervoltage during the observed interval. This power path has **not passed stability**, regardless of unchanged application settings; loss of SSH alone is not proof of a reboot. No deliberate power cycle, performance cap, model call or CI. [Evidence](output/qa/2026-11-17-pi-supply-check/verification.md).

## Historical 2026-11-17: Pi deployment and automatic wake

Owner requests latest Pi deployment and reports automatic restart still failing. Pinned VPS access returned; application8c67ddbe was staged/hashed/activated and read back on Pi, with its original A3version9, Google grants, database/schema and2.4GHz CPU maximum preserved. The next observed boot also served the same release. Three endpoints now have the same application source; current Pi availability remains intermittent.

Fresh readback found the RTC timer disabled, marker absent and hardware alarm empty. Enabled actual persistent renewal and confirmed a moving alarm; after a normal shutdown trial, logs show an alarm-following boot interrupted by undervoltage and a later return. Owner is unsure about manual intervention in the first trial, so that trial alone cannot establish autonomous recovery. The corrected early service/timer pair is installed and actual boot ordering verified: alarm finished at4.680seconds before sysinit6.454seconds. A later coordinated trial exceeded its220-second window, but the owner subsequently observed self-start and a fresh alarm/boot chain supports delayed autonomous recovery. Repeated undervoltage and intermittent access remain; stable recovery is not accepted. [Current QA](output/qa/2026-11-17-pi-mainline-wake/verification.md). No firmware, paid call or CI; no rejected CPU cap reinstated.

## Historical 2026-11-17: official execution mainline

Owner now explicitly requests making the official execution path primary. New conversation drafts and the current browser form/API default to the official managed executor; legacy omitted-engine requests and local continuation keep their original behavior. GPT Live/Responses remains the voice layer. FYP keeps task/account/permission/result binding and the existing job worker, with no parallel generic planner or queue.

Registered official sign-in forms are now rendered inside the same job, with a separate owner account-read choice, original-session/version/privacy/provider fences, no credential persistence or automatic submission retry. Interrupted SSE reopens the same session and reconciles the canonical turn/items; empty202 and lost deletion replies are handled. Account-read consent is not purchase/send/payment authority. QR/passkey/CAPTCHA, cross-job cookie persistence and real merchant acceptance remain separate gaps.

Local full backend **2,428 passed**, frontend **391 passed**, types/build/Ruff and actual desktop/phone synthetic-provider journeys passed. Tests cover default routing, same-job sign-in, missed/duplicate network events, expiry/cancel, no stored credentials and independently verified report hashes. Mac8831/native Simulator now run8c67ddbe, with build/hash/A3/account/data readback. The final scope-receipt correction passed54focused checks after the full pass. Pi was subsequently activated and read back at8c67ddbe in the wake follow-up above; present connectivity is still intermittent. The new paid-trial budget is still unanswered, so no real call occurred. [Current QA](output/qa/2026-11-17-official-mainline/verification.md). A3, user data and existing account grants remain protected. [Execution contract](desk-companion/docs/managed-browser.md).

## 2026-11-17 Preserve performance and recover from powered shutdown

Owner rejects keeping Alice slowed/disabled as the workaround. Normal CPU maximum 2.4 GHz, container and display/autostart settings were restored; temporary recovery limit/hold disabled. Persistent diagnostic logging and private backups remain. Fix the executable-bit defect in the Pi session launcher so restored autostart can actually invoke it. This supersedes the reduced-performance operating plan below, not its historical evidence.

An existing-firmware RTC one-off alarm was followed by an intermediate boot near the alarm time, then undervoltage at 5.9 seconds before networking. This supports wake capability but not complete recovery. Do not call a later manual power-cycle an automatic success. A same-version EEPROM configuration proposal was prepared but withdrawn; no flash is authorized by a stale reply to that superseded question. The later Pi follow-up enabled and verified persistent renewal; full autonomous recovery and early-boot timing remain separate acceptance limits. Preserve performance and explain that software cannot guarantee startup through an actual supply collapse. [Current wake evidence](output/qa/2026-11-17-pi-auto-wake/verification.md).

## Historical 2026-11-16: Pi automatic shutdown

Historical 16 November phase: owner resumed frequent Pi power-off diagnosis on dormitory Ethernet. Fresh access confirmed 13 kernel undervoltage episodes; older logs had been volatile. A private backup and persistent logs were verified. A temporary display/container hold and 1.5 GHz ceiling passed 8 minutes/97 samples without new undervoltage. The owner subsequently rejected retaining this reduced-performance mode; it was removed as recorded above. Original diagnostic evidence remains, but it is not the current operating configuration or proof of a permanent repair. [Recovery evidence](output/qa/2026-11-16-pi-power-recovery/verification.md).

## 2026-11-16 Daily speech, proactive help and continuous local observation

Owner reports spoken slash/dot formatting, stutter, missing HK7-day weather and weak proactive follow-up. New software adds a real HKO forecast tool to text/voice, speech-only title hints, bounded in-speech silence preservation and adaptive playback buffering while retaining A3. Existing task/nudge state now drives one concise Alice-home cue with explicit complete/progress/hour-later responses and saved next-step suggestions. Late daily opening can catch up; privacy/quiet/proactivity rules and owner-reported completion remain explicit.

The browser camera now feeds the existing personal-calibration engine through local CPU inference and a short owner-bound landmark lease. First opt-in/calibration is followed by automatic app/navigation recovery; no repeated chat-camera button. One producer, source/lease fencing, pause/stop, local assets and visible camera status are retained. No video recording or cloud vision. Mobile background execution and real accuracy are not presumed. [Behavior/setup](desk-companion/docs/daily-presence.md), [QA](output/qa/2026-11-16-alice-daily-presence/verification.md).

Actual physical Mac input returned15valid uncalibrated observations and stopped; synthetic local-model lifecycle and desktop/phone task actions passed. The complete backend suite2370passed before the final small Live silence/effort update, which then passed30focused lifecycle checks;389frontend checks/types/build passed. A fresh authorized USD0.20voice round used58.493seconds and estimatedUSD0.11280236 with complete receipts. It verified task/forecast tool reads and A3, but final full speech was truncated by the cap. Delivery hashes are recorded separately; this is not a claim of complete voice quality, posture accuracy or autonomous commerce.

## 2026-11-16 Unified release and official execution layer

Owner requested the complete current software on all three endpoints, renewed Google/Microsoft authorization and further cross-app/shopping/travel work. PR123 merged as7d7ab9fa; the full baseline, including reviewed Grok features, was activated on Mac and Pi with native Simulator frontend parity. Original stores/keys/A3 were retained. Mac Gmail reconnection and Calendar consent passed actual provider read checks. Pi received its own Google consent and both provider reads passed; Microsoft app registration/consent remains blocked at the personal-account human-verification step. [Current QA](output/qa/2026-11-16-agent-runtime/verification.md).

Reuse official execution infrastructure where it fits. Live supports Responses tool delegation; the managed Agents API supplies the browser/agent harness. This branch adds an **opt-in** public-research executor to the existing JobService, with owner admission, exact origins, bounded session lifetime, cancellation, deletion readback and report integrity. It does not add another planner or queue. Old local/browser jobs remain compatible. No voice-to-managed-browser, authenticated account takeover, real payment or ticket acceptance is implied. [Execution contract](desk-companion/docs/managed-browser.md) and [official source review](research/2026-11-16-official-agent-runtime.md).

The one newly authorized paid trial independently verified two public book prices, then deleted its session. Usage was absent: the entire US$1 remains reserved and this round is closed. No further paid request is authorized by the implementation or deployment.

## 2026-11-21 Alice’s everyday face and silhouette

At the size of the ordinary phone home, Alice’s resting face should show a readable nose tip and lip line. Listening and thinking have distinct expressions. Relief, embarrassment at a compliment and an apology use the existing ordinary Session reply to carry their tone. Brow and eyelid timing can differ from the mouth, and audible speech takes priority on the lips. Fit the existing uniform to a modest increase in chest fullness while preserving the everyday body proportions and clearance for returning hands and sleeves. Compare the same home camera before and after, also checking the clothed side profile. [Simulator, film and measured fit](output/qa/2026-11-21-alice-face-fit/verification.md).

## 2026-11-21 Relaxed arms on the ordinary home

At rest, Alice’s upper arms hang near vertical and her elbows remain softly bent. Both wrists settle beside the skirt. The timing of a gesture should be judged from the visible starting pose, the movement and its return. Shape the wide uniform around a lowered elbow and cuff. Fingers have a relaxed cascade, the palm cups on its little-finger side, and the thumb wraps around the outer index finger when gripping. Validate the front and side views on the normal home. [Native comparison and hand close-ups](output/qa/2026-11-21-alice-relaxed-stance/verification.md).

## 2026-11-21 Hand anatomy and everyday voice

Rotation along the arm belongs to the forearm. Gratitude and laughter keep the palm turned toward Alice, with the free arm clear of the working sleeve. Rehearse both sides and interruptions, including the full lift and return. Review the skinned hand, face, coat, sleeves and moving hair. The native before/after film and the per-gesture audit distinguish exposed fingers, skin naturally covered by the cuff, and textile contacts. [Acceptance](output/qa/2026-11-21-alice-hands-live11/verification.md).

On 21 November the daily service used GPT-Live-1.1 over the existing server WebSocket, with A3 v9 and GPT-6.2 Sol delegation. The [26 December update](output/qa/2026-12-26-live12/verification.md) supersedes that Live version. The local wake path handles time between conversations. WebRTC standby fits short pauses within an already-open WebRTC call and keeps its microphone track active. [Official standby behavior](https://developers.openai.com/api/docs/guides/live-conversations#managing-idle-sessions).

## 2026-11-21 Expressive reactions in ordinary Alice conversation

Alice’s reply should show a response appropriate to what the person actually said. Good news, disappointment, gratitude, surprise, shared humor, curiosity and encouragement have distinct facial and body performances. Routine replies can stay neutral. Select the delivery alongside the words in the existing ordinary OpenAI Session. Authoritative tool receipts retain their normal path. Preserve quiet intervals, the licensed character, foot contact and the static reduced-motion presentation.

Home also has casual gestures, including tucking hair behind an ear and adjusting a sleeve. The Web and native Simulator release is `88fbc532`. Four real text turns were checked against the rendered reaction and the scoped response receipt. [Film and acceptance](output/qa/2026-11-21-alice-expressive-conversation/verification.md).

## 2026-11-21 Alice movement during conversation

Alice should make eye contact, glance and turn with a short delay between the eyes, head and shoulders. A greeting uses unequal hand sweeps. During speech the hand presents a point, adds a smaller emphasis and settles. A change to listening lets the arm finish moving down. Keep the feet planted and the whole hand visible during the lift and return. Preserve quiet pauses, the current avatar, and the reduced-motion poster. Mac Web and the iPhone 17 Pro Simulator run these movements at frontend `64485c7f`. [Simulator comparison and verification](output/qa/2026-11-21-alice-natural-motion/verification.md).

## 2026-11-16 Motion variety and personal-agent status

Alice now uses short contextual motions with quiet pauses: nod/smile, curious tilt, compact open-hand explanation, glances, shoulder relaxation and pondering, alongside the corrected wave. Tap responses vary and finish cleanly; shared timing prevents a visually finished gesture from swallowing the next tap. Mac web and native Simulator updated with A3/model/size preserved; Pi remained unreachable and received no new rollout. [16 November motion QA](output/qa/2026-11-16-alice-variety/verification.md).

The [personal-agent status map](desk-companion/docs/personal-agent-status.md) distinguishes source, delivered runtime and real acceptance. The earlier motion-only overlay/status audit below is historical: full runtime deployment and Mac Google consent were completed later on16November as recorded above. Continuous mailbox follow-up, real browser owner takeover and merchant payment/ticketing remain incomplete.

## 2026-11-13 Alice presentation motion

Owner asks for a livelier Alice and subsequently rejected the reversed palm and stiff first wave. Both hands now use the corrected normalized wrist roll, slower staggered elbow/wrist motion and light finger relaxation, checked against Alice's actual rig. Preserve dominant mobile size, framing, calendar/composer access, A3 and business/approval boundaries; motion stops with navigation/visibility and respects reduced motion. [Motion contract](desk-companion/docs/avatar.md) / [correction QA](output/qa/2026-11-13-alice-motion-repair/verification.md).

The compatible motion frontend is active on the original Mac web runtime and the rebuilt native iOS Simulator, and its files were atomically activated/read back on Pi. Pi's device page was checked from Mac; its physical kiosk opened, but the relay disconnected before the character finished loading. Pi local motion/performance is therefore **not accepted**. Source publication, native installation, Pi asset activation and Pi physical rendering remain separate states. A3 is preserved; no paid call or CI.

## 2026-11-11 Current integration review

Merged source in PR121 (main44185f7a, all24original PRs confirmed merged) now combines the current Alice/A3/attachments baseline with Grok's conversation Work continuation, local next-step/availability/meeting/waiting/reply answers, memory follow-ups, saved checklists/schedules, purchase preferences, offline trip quotes, cited notes and held choices. [Review evidence](output/qa/2026-11-11-grok-review/verification.md) and [exact PR inventory](output/qa/2026-11-11-grok-review/pr-inventory.json) distinguish local verification and publication from deployment.

The compact Alice home remains primary. Optional forms belong in Work & tools or expandable Memory controls. Attachments keep their provider path even when a follow-up matches a local shortcut. Private goals/facts cannot leak through paired display, hidden context, stale receipts or system notifications. Shopping confirmation/update/approval uses the version the owner actually saw, and a cheaper substitute needs an original total for comparison.

Offline quotes, checklists and purchase receipts are explicitly local rehearsal/records, not live purchases or tickets. The shipped browser has no interactive owner-control transport: a wall pauses the job, but takeover/return controls are unavailable until a capable driver exists. Existing controlled-browser and Gmail self-send evidence is preserved; no fresh paid call, runtime deployment or physical-device claim is made by this review. The dated entries below retain their original scope.


9 November2026 composer update: compact + menu, real chat attachments, consistent dark controls, one file-subview back control and generic cloud-sharing wording are active on Mac and the rebuilt native app. Pi main feature release was independently activated/verified, then its forwarding connection became unavailable; only the last safe-area CSS follow-up remains unconfirmed there. File selection stays local until Send; same-operation recovery preserves drafts. A3 remains selected, all budgets closed, no CI. [Current UI QA](output/qa/2026-11-09-composer-attachments/verification.md) separates live transport/render checks, mocked provider results and device availability.

9 November 2026 current voice update: the owner selected **A3 / Alice · Taiwan Light** as the default on Web, phone and Pi, superseding the earlier original-A selection. Mac and Pi version9settings match A3's exact existing voice ID/original description; both serve the same cached A3 WAV. Phone browser shares Mac; the running native Simulator app connects to Pi8891 and inherits Pi's choice. Original A remains available. No paid generation, source rebuild or service restart was needed. All audition budgets remain closed. [Current activation QA](output/qa/2026-11-09-a3-default/verification.md) / [voice brief](planning/2026-11-09/alice-sweet-taiwan-voice.md).

Earlier9 November technical result: isolated Mac V2ProPlus CPU generated six cases, but that reference is now rejected for Alice's sound. Cantonese numeric accuracy and interruption/latency stability remain open. Classroom Ethernet/VPS/app/OpenAI metadata connectivity passed, with preview recovery through the existing reconnecting launcher. [Trial QA](output/qa/2026-11-09-sovits-classroom/verification.md). The new Outlook plugin identity is confirmed; FYP Microsoft registration/consent are separate and pending.

8 November2026 evening: latest captions wrap on a dark background; the immersive technical footer is removed, and phone agenda space follows the real conversation height without shrinking Alice. Actual voice selection is verified; Alice · Bright and cached trilingual samples are available. The fresh USD1round is closed at conservativeUSD0.346456, all receipts finalized. FYP now has its own browser-authorized Gmail sender; one self-email and independent readback passed. Microsoft365/Teams/SharePoint software is prepared with actual authorization deferred by the owner. [Current QA](output/qa/2026-11-08-caption-mail-voice/verification.md) / [app contract](desk-companion/docs/connected-apps.md).

7 November 2026 later repair: complete27-tool Live startup, explicit built-in Mac microphone selection and full browser wake/query/playback/idle recovery now pass. Old schema conversion lost business title fields; the earlier restricted-query smoke test did not cover that full catalog. Fresh repair ledger closed at conservative USD0.1864995 under USD0.50. Post-input useful playback6.393seconds remains above the approximate5second target. [Repair evidence](output/qa/2026-11-07-alice-wake-repair/verification.md).

7 November 2026 current UI/voice update: Web, phone and Pi share the dark Alice home. Phone retains a large Alice with full month, clock/date and location-aware weather (Hong Kong fallback); prompts never repeat automatically after location failure. GPT Live is the primary voice route, Realtime retained explicitly. A fresh synthetic identity/calendar voice trial passed at conservative USD0.0518613333, budget closed. Local wake and cloud sessions are separate. [Current contract](desk-companion/docs/alice-home.md) / [QA](output/qa/2026-11-07-alice-home-wake/verification.md).

10 November 2026: the same browser job can pause at a login, SMS/OTP, captcha, or payment wall so the owner can take over and hand that job back. Offline fixtures only; no live JD login, payment, or new paid model call. [QA](output/qa/2026-11-10-owner-takeover/verification.md).

7 November 2026 update: real OpenAI browser and text/tool tests now ran on Pi through the owned VPS. Shopping constraints/continuation, flight comparison, browser-result-to-calendar drafting and in-flight cancellation passed on explicitly fictional inputs. Real JD stopped at verification; Cathay did not load. One owner test email was drafted by FYP and delivered/read back through the connected Codex Gmail tool; FYP itself still has no sender connection.31generation requests, USD0.37970163 conservative accounting, fresh USD1 ledger closed. No real order, booking, ticket or human voice acceptance. [Actual results](output/qa/2026-11-07-live-agent-eval/verification.md) / [current handoff](handoff.md).

11月4日历史合并：Grok PR78–82已通过[PR83](https://github.com/tantalum666/FYP/pull/83)合并，代码合并89dc92f与验收树一致：离线邮箱、购物和日程样本接入既有事务/Work/通知/备份；已修复恢复、去重、撤销、过期消息、冲突与回执校验问题。新增建议卡片显示具体对象、来源和确认效果。最终本地验证及GitHub状态见[审查QA](output/qa/2026-11-04-grok-journey-review/verification.md)。真实邮箱、商店、支付、机票和真实日历账户仍未接通。

用户随后明确要求合并74–77。[PR85](https://github.com/tantalum666/FYP/pull/85)已将74–77合入main（b663204，验收树一致）；统一软件包含主对话、Alice、OpenAI/本地唤醒和跨应用Work，并保留刚完成的Grok修复；[本轮QA](output/qa/2026-11-04-merge-74-77/verification.md)记录完整1769后端/319前端及实际页面检查。上述是11月4日历史节点；11月6日已恢复Pi软件并实际部署新版。实验预算仍关闭、无CI。

历史整合基线：2026-10-31。PR5 已按用户明确授权修复并合并（代码合并 `9b655e1`，与已测候选完整树一致）。本轮兼容整合：保留 Alice／Omni／权限及真实应用执行器，接入持久 Work、来源与产物、事务变化跟踪、定期检查和显式保存会话；事实统一保留在 owner_memories。迁移及发布状态见[本轮QA](output/qa/2026-10-31-pr5-repair/verification.md)与[兼容契约](desk-companion/docs/pr5-integration.md)。此前 PR70 已合入 #19／#64–#69，#4／#15／#16 的旧界面由当前主线取代。Grok #20–#59及#60已通过[PR61](https://github.com/tantalum666/FYP/pull/61)合入main（软件合并c2037cd），原41个PR状态均已核对。当前方向为 **Desk Companion个人AI助理**。本分支基于完成归档的main，整合Grok #20–#59和#60的Alice／统一Omni／网页／手机软件，修复权限、上下文、恢复和跨栈兼容问题。分支推送、PR合并、目标设备部署及真实模型验收分别记录；此前跨端权限／事务接续与OpenAI受限真实评测已完成；现已实现受限 Chromium／Calc／Writer 执行，并跑通脚本驱动的复杂任务、改口和重启恢复；语音模型自主完成仍未验收。结果见[交接](handoff.md)、[本轮QA](output/qa/2026-10-30-application-execution/verification.md)与[实际交付门槛](desk-companion/docs/delivery-readiness.md)。合并基线的[整合QA](output/qa/2026-10-28-grok-review-merge/verification.md)保留历史范围。

## 当前要求

本节保留基础设计约束。模型、语音、登录、交易和部署按页首较新的专节及[交接](handoff.md)核对。

三位学生、一台桌面原型；默认英文、支持简体中文。组号统一Group 2，身份与计划分工以[成员资料](planning/2026-09-14/group-2-details.json)为准。**本学期以完成软件和AI为主，硬件尽量完成Luwu机械臂与树莓派集成。**清扫、自动回座、无线充电与光学整机保留研究，不作为本学期软件交付的前置。

- 三端以深色Alice主场景进入，保持自适应、大尺寸虚拟形象和可见的半透明输入区；手机左侧保留完整月历、时间、天气和待办，较矮屏幕允许信息区独立滚动；Mac媒体先本机预览，显式分享后才发画面。界面详情按需展开。手机、电脑及Linux触摸屏共享业务数据；设备常亮页独立构图。手机使用全屏Alice首页与按需Plan／More，保留虚拟形象和简洁操作。
- 个人 Agent 的目标包括邮件跟踪、建议和语音生活事务代办。离线邮箱/购物/日程样本已实现同一事务接续、拥有者核对、静音延后通知和联合备份；它们不能代替真实账号、订单或出票验收。[研究总入口](research/personal-agent-research-index.md)保留真实旅程目标。
- 同一助理贯通文字、语音、短期上下文、经批准的长期记忆、日历和事务。**默认OpenAI：独立文字／托管浏览器和Live委托推理GPT‑6.2 Sol，语音按 12 月 26 日决定使用 GPT-Live 1.2，Realtime2.1 保留显式对照；Qwen保留历史已测候选，不作静默回退。**Qwen Audio／Gemini已有协议适配；OpenAI Realtime2.1与GPT-Live1＋Luna已完成一轮虚构业务／合成语音实测，Mini有英文参照。真人同条件比较仍待；不能把协议模拟当成真实效果。
- 真实、受限的电脑／软件操作是核心；先推进Linux。允许范围、批准、取消、超时、未知结果和独立读回由程序控制。默认每次询问；拥有者可在输入框旁／设置中显式启用完整权限，对新请求中的已支持软件操作授予持续授权。模型不能更改权限或自行确认，实体输出仍独立批准。见[权限契约](desk-companion/docs/assistant-permissions.md)。
- 日历等简单查询约5秒提供有用回答是体验目标。工具等待、首音、首个有用词与作业完成分别计时。
- Alice声音先验收音色和自然感，再推进集成：甜、轻软、可爱而自然的台湾国语女声；英语和粤语仍需自然、保持同一角色。原创音色按年轻成年女性设计，不靠变调或夸张奶音代替自然度。已被用户否决的LJSpeech参考样本只保留技术记录。当前按用户最新明确要求将A3作为三端默认，保留原版A便于切回；A1已否决、A2尚不满意，三语与真人声学效果仍分别验收。
- 角色为AliceChan，保留原貌、作者署名与CC BY-SA4.0；不恢复被否决的自行制作脸发路线。旧A1研究与作者源按历史保存。
- 固定相机→个人标定→可见性／持续条件→具体反馈→新观察复测仍是必做主线。遮挡／缺帧为无法判断，不宣称医学诊断、情绪／专注评分或长期健康改善。

## 当前分支实现与边界

**HISTORICAL**　下表记录 11 月分支当时的实现。按[页首入口](#当前要求从这里查)核对更新后的行为及版本。

| 模块 | 已实现 | 仍须独立验证 |
|---|---|---|
| 应用连接 | Google/Microsoft共享OAuth、Gmail/Outlook邮件核对发送、外部只读查询；Mac Gmail本人测试实际送达；16November Mac/Pi Gmail/Calendar新授权及真实读请求通过 | 微软注册/授权、持续真实邮件跟进、全邮箱增量同步、Office云端编辑和真实商务操作仍待 |
| 日历／事务 | 持久CRUD、重复／例外、冲突、提醒、进展／跟进、版本与操作ID、草稿确认；离线夹具可增量更新同一事务；Mac Google Calendar真实读取通过 | 复杂生产数据、持续外部同步和远程通知另验 |
| AI会话 | GPT Live语音与Responses文字复用业务工具／批准及有限上下文；Realtime保留对照；短期重放、记忆失效、逐轮时限；选中事务经服务端读取并绑定会话 | 新选型同条件比较、真人声学／泛化、成本与长期资源运行 |
| 软件结构 | 手机拆成首页、计划、管理、环境与日历读取；网页／手机／Pi共用自动本地连接、会话恢复及日程编辑；读取去重、迟到响应和未保存保护 | 完整跨设备故障矩阵和辅助技术验收 |
| 网页／手机 | 三端深色Alice首页、可见输入区与按需Plan／More；手机完整月历／时间／天气，保留共享操作卡片／权限和草稿；较矮屏幕信息区独立滚动 | 原生触控／软键盘完整流程、真机、功耗和温度 |
| 记忆／人格 | 网页／手机可搜索、更正、删除有效事实；模型可检索全部有效事实，旧事实删除／到期也清旧重放；按需查看档案／目标／别名／检查记录；受支持的新事实操作可由完整权限授权。2026-11-10 起，拥有者批准后可在指定本地时间提起一条记忆跟进，安静时段和关闭主动提醒会推迟同一条。同日可再批准一次早晨核对，把多条已到期的跟进合成一条并引用仍有效的事实 | 不承诺永久聊天档案或供应商删除旧留存。这些跟进仍是离线行为，不是真实推送或邮箱验收 |
| 持久 Work／跟进 | 选定来源／现有事务、持久决策／提问／恢复、独立文件核验、变化审阅及本地定期检查；普通聊天与显式保存会话的标识分开 | 选定邮件元数据跟进/原线程回复已有本地协议与UI证据；真实持续验收、全邮箱事件、模型自主完成复杂任务和远程通知仍待 |
| 电脑作业 | 原有笔记／指定目录／Mousepad及受限Chromium/Calc/Writer/PDF；新增原生computer调用的公开浏览器、实际输入／截图、显式状态接续和停止恢复，仍用同一队列 | 真实模型已通过受控购物／航班和取消检查；真实商家账户／交互接管、语音自主浏览器任务、任意桌面GUI及远端PC仍待 |
| 坐姿／输出 | 固定关键点与标定逻辑、复测、回放隔离；命名预设、期限、停止与驱动回执 | 真人标注／误报／准确率、Luwu驱动及台架／物理急停 |
| 交换与平台 | ICS、只读分享、事实／人格／作业备份、拥有者合并恢复、私有SQLite副本、诊断和默认关闭Web Push；Google只读、Linux安装、iPhone Keychain／Widget／App Intents | 公网／真实TLS配对、原生通知交付、学校服务器及App Store |

旧运行目录须先停服务并核对备份，再执行显式 schema 1→2→3 迁移；原 PR5 的 personal_memories 另有兼容转换。Pi此前已实际完成schema3迁移；本轮浏览器功能不增加数据库迁移。

实现职责与新增协议见[维护契约](desk-companion/docs/software-maintenance.md)，原业务边界见[架构](desk-companion/docs/architecture.md)。本分支保留main较新的Vite8.3.5，不回退旧工作区的8.3.1。

## 当前证据

**HISTORICAL**　这里的数字只对应下列 10 月至 11 月的候选，不汇入新任务的验收。

11月7日：Pi上的真实OpenAI已操作Chromium完成受控购物改价／数量／折扣／运费与显式状态接续、航班比较及跨日时区检查；同一FYP工具服务生成日历草稿，经测试拥有者确认后独立读回且重复确认不重复创建。真实京东遇验证即停，国泰页面加载失败；原生邮箱仍未连接。测试邮件由Codex Gmail连接器协助送达并读回，与Pi独立发信明确区分。[本轮详细QA](output/qa/2026-11-07-live-agent-eval/verification.md)。

11月6日：合并候选1949后端／328前端；浏览器功能1991全后端、后续33项配置／OpenAI／浏览器检查、330前端及类型／构建通过。真实Chromium操作覆盖购物改价／数量／折扣／运费、航班日期／人数／行李／跨日到达、公开测试网站导航及停止后接续。规划由离线协议脚本驱动，不是实时模型自主通过，真实订单／出票0。[浏览器契约](desk-companion/docs/computer-use.md)与[研究更新](research/2026-11-06-general-browser-and-openai.md)。

11月4日整合证据见[本地验证](output/qa/2026-11-04-grok-journey-review/validation-summary.json)及[兼容检查](output/qa/2026-11-04-grok-journey-review/compatibility.json)。下文数字保留其原日期，不视为本次重跑或真实账号验收。

10月30日应用执行轮全后端524项、前端89项及类型／Vite构建通过，另有真实 Linux Chromium／Calc／Writer／PDF、进程与应用重启、文件 SHA／mtime、同日程 ID 更新和网页／手机浏览器批准／取消证据。核心服务沿用原任务／作业／权限边界；没有新增模型成绩或原生构建结论。10月29日OpenAI的504／15及此前权限489／89保留各自日期与范围。实际网页／手机检查覆盖对话内一次允许、完整权限自动执行、取消／到期、丢失响应后的恢复、未发文字保留、权限撤回与事务结果接续；文件由独立API／SHA读回验证。28–29日版本曾重建、安装、启动到iPhone17Pro／iOS26.5并看到新版权限入口；本轮应用执行代码没有重新做原生构建。镜像点击仍未可靠触发页面转换，因此原生触控／软键盘不算通过。之前459／89记忆和450／89整合结果保留原日期与范围。

既有2026-10-23–24真实Qwen／合成输入结果保留其原日期：40条有效实际开声计时p50=3.0741s、p95=3.8889s；不是本轮重测，也不是真人有用词或Pi成绩。10月29日OpenAI评测包含16次真实短会话，其中11次为最终控制条件下的检查；不能与旧Qwen实际播音计时直接混合排名。用户新授权节省使用OpenAI额度，本轮采用5美元小上限，返回usage保守估算0.3035168833美元，账单未核；测试已结束，预算账本已关闭。旧Qwen预算仍关闭；11月6日的明确OpenAI配置已取代当时的none预览，配置就绪不等于付费推理验收。

## 身份、数据与硬件

默认不开摄像头／麦克风，不持久保存原始音视频；外部密钥只留后端。模型不能更改拥有者权限、任选路径或启动任意电脑动作；已授权的软件动作由独立PermissionService核验并调用原有业务服务。回执丢失先核验，不重放未知写入。配对身份不等于拥有者管理权。

可信回环的本机工作区采用 `DESK_AUTO_OWNER=1` 自动连接。常在线服务按[独立登录与退出规则](desk-companion/docs/shared-desk.md)运行，早期移除密码表单和退出入口的本地约定仅适用于当时的本机模式；仅直接回环、无转发、可信本地来源可取得普通8小时Cookie。公网与配对设备仍保留原权限边界，真实远程手机使用可信HTTPS／配对。会话恢复不自动重试业务写入。旧口令API只保留兼容／恢复用途。[连接契约](desk-companion/docs/passwordless-device.md)。

硬件组的[11 月 17 日采购评审、外壳 V3 和 ArUco 打印资料](research/2026-11-17-hardware-progress/README.md)记录当时的硬件进度。商品预算 HK$1,944.43，待核运费。V3 保持 320 × 200 × 200 mm，由六块面板和一件可拆 Qi 发射支架组成。H2D 打印包另含五块 ArUco 薄片，学校配置切片、部件尺寸、实际装配和回充待核。[10 月 26 日原审核稿](research/2026-10-26-hardware-procurement-review/README.md)保留历史。

**Pi 软件继续推进，自动红灯调查仍暂缓。** 以下保留当时的设备记录，最近核实的设备版本见[交接](handoff.md)。宿舍网线通过443管理中转恢复访问，main abf6387/schema3已经部署；新免登录／Alice／应用运行环境已经部署，四项真实应用作业与恢复通过。教室与大陆网络保留配置，但不能将宿舍本轮结果当作在其他地点重测。用户澄清红灯先出现、之后才拔插电源，旧“正常按键重启”表述无效；保留已核对的开机后软件／主机身份结果。Luwu与Mini硬件研究、采购批准、接线、台架及连续运行分开；[硬件成员资料](research/2026-10-23-mini-robot-hardware/README.md)不代表本轮实物成绩。

## 保存与协作

退役 Senplate 维持[统一归档](archive/senplate/README.md)，学校原件与既有报告不改、不代签或提交。旧软件工作区与发布副本按[两版保留流程](workflow.md#磁盘与版本保留)管理。独有的私有备份和必要的恢复资料保留。本分支只发布可复现软件、分发素材、规范与选定的验收记录，不上传凭据、运行数据库或个人限定作者原件。

开工按最新[AGENTS](AGENTS.md)精简阅读，验证只在本地完成，不使用GitHub CI，也不把Actions／账户额度列为待办；重要进度在检查后推送独立分支／PR。当前唯一下一步以[handoff](handoff.md)为准。

## 2026-10-28 整合规则

临时聊天与引用指向使用登录／事务隔离的有界RAM；业务回执独立持久保存，重新登录只能显式恢复已知同一拥有者操作，不能重放旧聊天。只读工具重新查询当前数据；删除不因重试复活事实。备份最终应用和目标草稿决定都要求拥有者，恢复作业不携带批准或运行令牌，导入路径重新校验。

网页／手机共享身份切换边界，权限降低清掉私人聊天与诊断；同身份预览续期保留输入。流式EOF不代表完成，必须保留原操作编号供明确恢复。学校Progress Report I及其他原件没有因本次代码整合而修改或提交。

## 2026-10-29 OpenAI实时语音评测

独立[评测工具](desk-companion/docs/openai-voice-evaluation.md)复用现有工具／业务服务，测试Realtime2.1与GPT-Live1＋Luna的英／普／粤日历、待确认记忆和合成插话；Mini只测英文参照。初次语言跟随失败、Live收尾过早及含糊记忆回应用例保留，不只发布成功样本。模型输出录音可试听；收包首音包含铺垫语，不是首有用词或真人／Pi成绩。用户批准的本机密钥仅留Git忽略配置；没有开启常驻OpenAI服务。

## 2026-10-30 更复杂的真实应用验收

用户认为“编辑器写笔记→浏览器预览”过于简单。它降为冒烟检查；主验收改为[跨应用演示准备包](planning/2026-10-30/complex-application-acceptance.md)：核对资料、网页报价、真实电子表格公式、文档／PDF、日历／事务，以及中途预算／数量／日期改口和断线恢复。固定材料与参考核验已经完成；本轮新增[真实应用执行与恢复](output/qa/2026-10-30-application-execution/verification.md)：初始 Aster 809.60 港币、改口后彩印不可行、脚本澄清黑白后 Delta 669.24 港币，五份实际产物及原日程更新通过。此为受控脚本验收，非语音 Agent 自主任务通过。

新增独立类型的 application 动作和持久阶段投影，保留原六种笔记动作；[运行契约](desk-companion/docs/application-execution.md)说明单队列、依赖／来源哈希、暂存发布和未知写入只读恢复。内容正确、真实应用执行、语音 Agent 独立完成三项分别验收。下一步是复用这些工具的模型任务接续与离线变体；普通聊天接续和真人同任务语音比较仍待；OpenAI App接入在独立PR77继续。旧付费轮与 Pi 继续关闭／暂停，本轮模型调用为零。

## 2026-11-24 ArUco 定位原型与硬件补充（当时状态）

[定位进度](research/2026-11-24-aruco-localisation/README.md)发布由硬件成员负责的本机定位原型：相机／录像、ID 4 像素轨迹、L 形三牌厘米记录、高级四角标定、语义和空桌变化候选、边界与近障提示、录像及 CSV。当前默认像素模式，L 形显示 cm、API／CSV 保持 mm，最新网页 CSV 37 列。L 形区域为测试矩形，不能当整桌。

只完成生成输入与浏览器功能验证，未接主应用、RIG 取流、Mini 电机／路线、物理防跌落或自动回充。用户反馈的手机覆盖和截图识别不等于本版物理精度验收。RIG 官方图示含原装底座高 234 mm；叠到现有 200 mm 机箱约 434 mm，镜头高度与活动包络另量。纸牌与尺寸依据、待验项见同目录。已有采购／V3 模型继续保留；此次发布不改软件部署优先级。

## 2026-11-30 ArUco广角演示与任意三参照（取代前述旧三牌限制）

定位由硬件成员负责，保持独立localhost原型。用户接受未校正广角镜头的近似厘米／轨迹演示，并要求0–3任意缺一张仍能跟踪ID4。四张参照先摆成矩形，启用ID3后用任意三中心仿射或四中心最小二乘；旧L配置未启用时仍只用0/1/2。严格校验保留，默认不自动改为近似。页面显示cm，API／37列CSV仍mm；像素模式px与其隔离。界面简化但保留检测、提示、录制和导出，已修复实时定位方式菜单反复刷新。

实际iPhone取流、坐标与轨迹已运行，生成输入组合和菜单检查通过；未验收尺量精度、全桌覆盖、RIG取流、Mini行驶／物理避障／回充。[更新入口](research/2026-11-24-aruco-localisation/README.md) · [验证](output/qa/2026-11-30-aruco-wide-progress/verification.md)。本轮仅分支／PR同步，不部署。


## 2026-11-30 · 对话中的桌面识别

用户要求把 Xu Ziqian 的视觉识别方案接入日常 Alice。对话和摄像头菜单可以打开同一个识别界面。选定的画面在连接的桌面即时处理。带入对话先生成文字草稿，发送沿用普通对话权限。支持物品识别、定位牌像素位置及显式标定后的严格或广角近似轨迹。物理精度需用固定相机和尺量另验。[使用与安装](desk-companion/docs/desk-vision.md)。

## 30 November 2026 · PostureMonitor K

Li Wenhua's webcam monitor provides a local single-reference geometric comparison alongside the existing three-pose daily coaching engine. The maintained CLI and labelled replay evaluator share the desk observation format. The measured signals, public-clip inference and human-validation boundary are recorded in the [contribution verification](output/qa/2026-11-30-li-posture-monitor/verification.md).

Classroom attendees can browse real test-store choices by delivered price and adjust an unpaid basket before confirmation. The same chat also offers a structured flight search when model access is limited. [Classroom checkout evidence](output/qa/2026-12-03-classroom-commerce/verification.md).
