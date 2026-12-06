# Group 2 · Current handoff

## 12 月 7 日 · 日常 Alice 酒店沙盒付款

Mac 日常 8831 已安装 `fb757910`。同版在隔离 Chrome 从原文字对话完成 Nuitée 选房、Stripe 测试付款及酒店确认回读。保留上一版 `3d9e1223` 和数据快照。生产航班与酒店查价要求独立的生产密钥，学生账户资格待供应商答复。[日常入口](http://127.0.0.1:8831/?page=assistant&conversation=open) · [本次验收](output/qa/2026-12-07-alice-hotel-checkout/verification.md)。

## 12 月 7 日 · 生产开通与先前酒店查价版本

酒店查价首次随 `3d9e1223` 安装。Connect 已登录现有账户并打开生产向导，供应商要求登记资料与条款。无注册公司的学生团队已向供应商询问生产资格。[先前步骤与验收](output/qa/2026-12-07-nuitee-setup/verification.md)。

## 12 月 6 日晚 · 航旅切换

日常 Mac 在 `7785458e` 首次切到 Nuitée。原 Chrome 回读到已归档的 LetsFG 航班卡、对话与本地唤醒。新航班生产查询和核价已接入应用，等待本机接入已开通 Flights 的生产密钥。Nuitée 沙盒酒店目录、房价与 FYP 测试商户的 Link 设置已实读。下一步核对 Connect 后台的 Go Live、生产密钥和 Flights 开通状态。[查证与验收](output/qa/2026-12-06-nuitee-travel/verification.md) · [打开 Alice](http://127.0.0.1:8831/?page=assistant&conversation=open)。

## 12 月 6 日晚 · 语音选票与测试付款

原选票更新先前安装于 `f684c576`。原 Chrome 已重新打开原话题，回读了选择后的 LetsFG 卡，并确认输入及本地唤醒就绪。原单选中 UO622，票源尚未核实含每人 20 公斤托运的总价。语音现在可选当前班次或切换到 Nuitée 的同程测试库存。原条件请求 Nuitée 沙盒有 7 条测试报价，5 条符合托运，另复核了一条 23 公斤的报价。冻结包在隔离 Chrome 从原选择走到一次模拟测试出票和扣款回执。下一步按小组流程评审。[验收](output/qa/2026-12-06-flight-selection/verification.md) · [打开 Alice](http://127.0.0.1:8831/?page=assistant&conversation=open)。

## 12 月 6 日晚 · 日常 Mac 首页

首页更新先前安装于 `94de5265`。原 Chrome 标签页已确认 Alice 模型就绪、输入框可见且本地等待叫名。主动提醒从输入框上方的长卡缩进原对话工具栏。实时字幕和结束后的回复预览在人物下方。四种浏览器尺寸核对过长回复、长提醒、日程和待办同屏，以及键盘查看提醒、原对话回读、草稿和实时字幕。下一步按小组流程评审本轮更改。[打开 Alice](http://127.0.0.1:8831/?page=assistant) · [验收](output/qa/2026-12-06-home-density/verification.md)。

## 12 月 6 日晚 · 查票、语音与通知

先前安装 `b12a3fa2` 完成了以下查票、语音和通知核对。第一批有效航班先显示，补充报价在同一卡片更新。日常网页实测香港飞羽田首批 8.4 秒显示。真实 A3 先收到查票受理，再完整播出查找状态。原 Chrome 已登记新推送地址，macOS 确认收到一条通用测试通知。原页等待叫名。下一步按小组流程评审本轮更改。[实际回读](output/qa/2026-12-06-flight-voice-notifications/verification.md) · [打开 Alice](http://127.0.0.1:8831/?page=assistant)。

## 12 月 6 日晚 · 语音唤醒

叫名修复在 `9be865bc` 上线。故障录像里的四次叫名在旧识别器中全部漏掉。修复后，本机 Chrome 分别从待机回放每一声，四次均触发并播放测试回应。日常 8831 另以单次合成英语叫名验证真实 GPT‑Live 1.1／A3 v9 回应。原标签页已回到本地监听。当前安装只覆盖 Mac，组员下一步评审语音变更。[验收与隐私范围](output/qa/2026-12-06-wake-video/verification.md) · [打开 Alice](http://127.0.0.1:8831/?page=assistant)。

## 12 月 6 日 · 日常 Mac 文字购票

文字购票在 `db048c3b` 上线。在原输入框说「帮我买机票」，可接着给地点和日期。香港至羽田 12 月 10 日单程查得 8 个实时报价。说「用测试卡」可按同一行程切换测试库存。本机实测单次确认，核对到 1 张测试电子客票与 HK$2,425.23 的测试扣款。机主手动测试继续按用量记账。[打开 Alice](http://127.0.0.1:8831/?page=assistant&conversation=open) · [验收与回执](output/qa/2026-12-06-haneda-chat/verification.md)。

## 3 December 2026 · Purchases in everyday Alice

The buying features first shipped on `0d982938`. Open [Alice on the Mac](http://127.0.0.1:8831/?page=assistant&conversation=open). The owner now types the shopping or flight request in the regular conversation. It also accepts a spoken or typed explicit test request. An ordinary request for real fares continues to the live seller. The earlier separate web service on port 8841 is stopped. Its historical records remain in private storage.

On port 8831, WooCommerce and Stripe verified the delivered notebook at HK$32. For a two-adult Tokyo return the buyer gave one test payment approval, Nuitée returned two individual e-tickets with 23 kg per adult, and Stripe captured HK$10,612.68 once. The same day-to-day app reopened the issued purchase from history. The earlier recordings remain available offline. The current registered test merchant expires on 9 December. The last original iPhone Simulator installation is `8b2ae611`; the original Pi was last verified at `949d76df` on 26 November. [Current acceptance](output/qa/2026-12-03-everyday-purchases/verification.md) · [Presentation guide](desk-companion/docs/classroom-commerce.md) · [Earlier recordings and prices](output/qa/2026-12-03-classroom-commerce/verification.md).

## 3 December · One-minute speech pauses

The preceding normal Mac and Simulator release was `410f073d`. Continuous Live voice treats acoustic pauses as provisional and uses a one-minute wait. The same connection can take corrections and follow-up speech. A real 145.7-second A3 v9 call played five answers, including a recall question after 129.92 seconds. The normal desk retains its spending and approval settings. [Acceptance and prior implementation](output/qa/2026-12-03-conversation-pauses/verification.md).

## 2 December · Wake, reply timing and the Home controls

The preceding application release was `22f6beaf`. It introduced local startup preroll, stable Home controls and separate audible receipts for successive calendar and task lookups. [Incident and acceptance](output/qa/2026-12-02-voice-stability/verification.md).

## 2 December evening · Wake and everyday controls

The preceding Mac and iPhone Simulator release was `feb15fa3`. The normal Web home detected one synthesized 爱丽丝 and played “我在。” from the real GPT-Live 1.1 custom A3 v9 voice. The Inbox can mark all as read or clear its current contents. Character & appearance is the live model editor, and diagnostics is outside normal settings. [Acceptance and screens](output/qa/2026-12-02-wake-inbox-appearance/verification.md).

## 2 December · Weather language and task deadlines

The preceding normal Mac Web and iPhone Simulator release was `510f5e5a`. The normal desk answered an indirect Lisbon umbrella question through the real GPT-6.2 Sol and weather Function, using the city rather than the similarly named neighborhood. All 53 existing sample task IDs and due times appeared once across a year of calendar reads. The current-day brief includes overdue and upcoming work. The calendar and inbox link to the original task and do not schedule additional pushes. [Acceptance and screenshots](output/qa/2026-12-02-language-and-agenda/verification.md).

## 2 December · Everyday Alice

The preceding normal Mac and iPhone Simulator release was `a9ba6440`. The Beijing seven-day request completed in 4.83 seconds in the normal composer and survived reopening. Slow workspace polls retain the transcript. The owner can select detailed or generic notifications in reminder settings. Both variants were observed in Chrome and iOS Simulator system notifications. The existing desk reads back generic. [Release, source and behavior checks](output/qa/2026-12-02-forecast-and-previews/verification.md).

## 1 December · Ordinary Alice conversation

At 21:26 Hong Kong time the normal Web microphone completed a real GPT-Live 1.1/A3 v9 turn. The browser played the returned phrase and final usage was received on the same deployed build. [Live voice recovery](output/qa/2026-12-01-a3-live-web/verification.md).

The preceding normal Mac and existing iPhone Simulator release was `6bbdbe11` ([PR 195](https://github.com/tantalum666/FYP/pull/195)). The ordinary entry keeps one home transcript, opens browser work from the composer and attaches measured work to each reply. Voice startup distinguishes an upstream refusal from a local budget denial. See the [acceptance and release evidence](output/qa/2026-12-01-one-conversation/verification.md).

## Running software and ordinary conversation

The preceding desk-vision acceptance used application `7d1c69a5` on Mac Web and the iPhone Simulator. Both returned visual observations from the existing desk and placed them in a draft. [Current vision release](output/qa/2026-11-30-alice-desk-vision/verification.md#normal-release). On the preceding release `ff7abaef`, the original iPhone Simulator completed the traveller test-card journey in ordinary chat against the supplier sandbox. Restoring a changed fare now requires a fresh confirmation using the existing payment. [Native acceptance and released correction](output/qa/2026-11-28-native-flight-reconfirmation/verification.md). The enrolled Mac supports an explicit Nuitée sandbox request in ordinary conversation. Chrome returned the original issued electronic ticket, booking reference and test Visa hold after a service restart. Stripe capture remains pending. The Pi retains its separately enrolled providers. [Traveller-card checkout](output/qa/2026-11-27-nuitee-traveller-card/verification.md). An either-airport answer continues into real supplier searches and the active chat no longer raises its own reminder. [Flight and reminder acceptance](output/qa/2026-11-26-airport-choice-and-reminder/verification.md). Acknowledged follow-ups remain accessible with their verified sources. Both normal clients show 53 labeled weekly sample tasks. The main calendar toolbar handles navigation, and Alice uses a more balanced smile. [Release and visual checks](output/qa/2026-11-26-followup-history-and-year/verification.md) · [Reminder spacing and theme contrast](output/qa/2026-11-26-interface-readability/verification.md).

The preceding release integrated 19 Grok contributions with existing workspace and Gmail history. Source links open the cited task, memory or local calendar occurrence. Follow-up, snooze and dismissal retain separate receipts. Dated history and withdrawn suggestions retain their existing disclosure rules. [Reviewed heads and lock-screen checks](output/qa/2026-11-26-grok-and-locked-reminders/verification.md).

The Mac checks the connected Gmail inbox during quiet hours with no Alice page open. Its native Simulator receiver is enrolled and Chrome has a Web Push subscription. The Mac and original Pi have separate shares of the same six-month Hong Kong daily and monthly ceilings. The simulator uses the Mac share. Actual figures and credentials remain private. The ordinary worker used GPT-6.2 Sol; the voice profile remains GPT-Live-1.1 / A3 v9. The owner deferred live iPhone APNs keys and requested a background-only check on the real Mac during quiet hours. [Original continuity and source evidence](output/qa/2026-11-24-continuity/verification.md).

The original Pi also runs `949d76df`. [Current hardware readback](output/qa/2026-11-26-airport-choice-and-reminder/checks.json). Its 1280 × 720 kiosk loaded the new frontend and its own store still holds the 53 weekly examples. Existing data, Gmail and Calendar grants, A3 v9 and the RTC helper were verified. The owner connected a separate live LetsFG grant on this Pi. The initial two-airport search returned offers at one airport. After manual power restoration, the original kiosk retried the failed airport alone and displayed fresh fares. All eight offers there also lacked a verified bag-inclusive total. The seller listed a possible extra charge when one checked bag was selected. [Return and payment-readiness check](output/qa/2026-11-26-pi-return/verification.md). [Independent account and device receipts](output/qa/2026-11-26-pi-account-and-power/verification.md). [Original-device release and temperatures](output/qa/2026-11-26-original-pi-update/verification.md) · [Previous Pi baseline](output/qa/2026-11-23-api-astra-team/pi-owner-hotfix/verification.md) · [World weather sample](output/qa/2026-11-24-continuity/weather-checks.json).

On 26 November the previous Pi boot recorded nine undervoltage warnings and a valid RTC renewal 12 seconds before its last journal entry. The owner restored the same power connection. The new boot reported 900 mA supply capability. The RTC deadline again agreed across firmware, Linux and stored state after the clock synchronized. The particular failing component remains unconfirmed. [Latest field readback](output/qa/2026-11-26-pi-return/verification.md). The rebooted Pi later reached 85.9 °C at ordinary load. [November 23 firmware repair and clock reset](output/qa/2026-11-23-api-astra-team/pi-recovery/verification.md).

## Parallel development

Five independent worktrees used the OpenAI API's GPT-6.2 Astra with maximum reasoning effort. API commits identify the real contributor. Integration commits identify the coordinating engineer. [Combined acceptance](output/qa/2026-11-23-api-astra-team/verification.md).

| Area | Latest verified behavior | Source and evidence |
|---|---|---|
| Shopping | One cart and shipping selection for multiple products. Changed terms, even at the same total, require new consent. Prepayment substitutions, partial refunds, pending refunds and zero net have distinct receipts. | [PR 145](https://github.com/tantalum666/FYP/pull/145) · [Woo and Stripe acceptance](output/qa/2026-11-23-api-astra-team/basket/verification.md) · [substitution](output/qa/2026-11-23-api-astra-team/basket/substitute-acceptance.md) · [three partial refunds](output/qa/2026-11-23-api-astra-team/basket/partial-refunds.md) |
| Flights | Restore the exact offered option after restart, retain the new lower budget, and check calendar conflicts before fresh approval. A booked itinerary can become one private local event after a separate review. | [PR 148](https://github.com/tantalum666/FYP/pull/148) · [shortlist](output/qa/2026-11-23-api-astra-team/flight-shortlist/verification.md) · [Simulator](output/qa/2026-11-23-api-astra-team/simulator/verification.md) |
| Calendar | Review selected Google changes, preserve separately imported copies and manual edits, and read the last confirmed result in chat. | [PR 143](https://github.com/tantalum666/FYP/pull/143) · [upgrade](output/qa/2026-11-23-api-astra-team/google-review/verification.md) · [ordinary Web](output/qa/2026-11-23-api-astra-team/google-web/verification.md) · [normal chat](output/qa/2026-11-23-api-astra-team/google-review/chat-readback.md) |
| Routines | Skip one selected occurrence, preserve the regular schedule, and read or acknowledge only the current chat's verified quiet-hours updates. | [PR 146](https://github.com/tantalum666/FYP/pull/146) · [clock, scope and restart checks](output/qa/2026-11-23-api-astra-team/continuation/verification.md) |
| Work | The owner can recover a retained run from a fresh chat. A verified CSV can advance one checkpoint. An original approval stays bound to its run. A historical chat that predated durable linkage is recovered through a fresh chat. | [PR 147](https://github.com/tantalum666/FYP/pull/147) · [independent Work journeys](output/qa/2026-11-23-api-astra-team/continuation/verification.md) |

## External services and accounting

For personal LetsFG bookings, the traveller approves each trip on the supplier’s own page. Its developer sandbox uses synthetic payment. Etraveli’s separate developer MCP documents baggage selection and a traveller payment link at Tier 4. Access is by application. Its application grants internal testing access. Separate commercial terms apply to agent-initiated payments. The owner prioritizes one reviewed purchase against the traveller’s bank card and ticket issuance, with in-chat cardholder checkout as fallback. The Nuitée sandbox now supports traveller checkout inside the conversation. The actual prebook offered the Stripe traveller payment method and the account-card method. FYP verified issuance and a traveller-card hold using the first method. Direct traveller-card payment and production ticketing require separate supplier enablement. [Account and receipt evidence](output/qa/2026-11-27-nuitee-traveller-card/verification.md). The earlier Atlas tests cover a seller balance. [Current recommendation](output/qa/2026-11-27-delegated-travel-payments/verification.md#one-supplier-for-the-owners-card). [Travel provider comparison](output/qa/2026-11-26-travel-connectors/verification.md) · [Delegated payment evidence](output/qa/2026-11-27-delegated-travel-payments/verification.md).

The normal Gmail grant includes reading and sending after individual review. The standing monitor reads previews. The current full grant was independently inspected and the original self-send retains its [Gmail Sent and Inbox receipt](output/qa/2026-11-08-caption-mail-voice/verification.md). The connected live LetsFG account returned published return fares. One seller explicitly included a checked bag. Its listing did not specify kilograms and its web price differed from its agent price. A separate airline guest quote explicitly confirmed the requested 20 kg on both legs and itemized its own tax-inclusive total. The normal account has no live booking record. A payable review still requires a matched itinerary, baggage and amount. Search and seller comparison are read-only operations. An expired cached price cannot enter approval; a genuinely reissued search keeps each login’s own binding. [Provider evidence](output/qa/2026-11-24-continuity/verification.md) · [live purchase contract](desk-companion/docs/live-flight-agent.md).

The standard storefront is the WooCommerce sandbox. In a separate eBay sandbox check, a public seller displayed a unit price and ZIP-specific postage. Alice kept the two-unit total unverified when its hosted browser could not open the listing. [Named seller and price evidence](output/qa/2026-11-28-ebay-sandbox-price/verification.md). Stripe’s original test-mode charges and refunds were read independently on isolated merchant copies. The separate Link recurring test authorization has an issuer-fixture compatibility issue. eBay’s developer registration review remains pending. [Marketplace evidence](output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md) · [eBay follow-up](output/qa/2026-11-21-shopping-next-step/verification.md). The organisation's billing, keys, customer data and operator allowances are kept outside Git. Previous paid acceptance trials retain their original closed status.

## Posture monitoring

Li Wenhua supplied PostureMonitor K with webcam input, keyboard calibration and a three-second tilt/head-down warning. The maintained local monitor and optional replay comparator reuse Alice's landmark adapter. Its controlled input checks are available in the [posture acceptance](output/qa/2026-11-30-li-posture-monitor/verification.md). Consenting participant evaluation remains open.

## Hardware localisation · updated 30 November

Xu Ziqian’s ArUco station supports opt-in approximate wide-angle tracking and any three of references0–3 when ID3 is explicitly enabled and placed at the far-left rectangle corner. Preserve the measured A/B and ID0 origin. The original strict mode remains available; a rejected strict calibration can recognise ID4 without producing any trajectory. For the agreed wide demonstration, select “广角演示（近似坐标与轨迹）” and enable ID3 if correctly placed. Do not leave that user's browser in strict mode after UI QA. Settings belong to each browser, not forced source defaults.

The compact interface retains all controls and automatically visible priority alerts. The live mode selector no longer rewrites its native options every frame. UI L-mode units are cm, the API and37-column CSV use mm; pixel mode uses px and clears physical fields. Changing coordinate systems intentionally resets trajectories.

Actual iPhone position and trajectory were observed (734CSVrows/590TRACKING; later158→342→556valid samples). Synthetic geometry, missing-reference and menu checks are separately documented. No ruler accuracy, full-table coverage, real occlusion matrix, RIG camera, motor route, fall prevention or wireless return acceptance. [Current source, ZIP and instructions](research/2026-11-24-aruco-localisation/README.md) · [Local checks](output/qa/2026-11-30-aruco-wide-progress/verification.md). Next hardware action: fix the lens and compare multiple ID4 positions against a ruler, then hide each reference in turn. The standalone contribution was subsequently repaired and merged.

Alice now opens this station from ordinary conversation or its camera menu. Explicitly selected frames go to the connected desk. The owner can carry just the observed text into a draft. [Integration and verification](output/qa/2026-11-30-alice-desk-vision/verification.md).

**Next step** — Read the original test card intent for its final captured amount. The existing evidence for direct traveller-card enablement and the Pi power comparison is preserved above.
