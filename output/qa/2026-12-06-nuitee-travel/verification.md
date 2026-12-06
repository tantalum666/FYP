# 2026-12-06 · Nuitée 航旅与 Stripe Link

## 航班生产权限

Nuitée Connect 提供生产航班可用性、票价、座位和行李选项、预订和售后。Hotels 与 Flights 使用同一环境的 API key，生产航班还须开通对应 Flights 权限。先在 Connect 启用生产模式，再从 Flights → Introduction 确认开通或走供应商的 Flights access 入口。高级矩阵与信用额度另有资格。现有 Mac 的密钥配置仅有沙盒。Connect 后台在 Chrome 返回登录页，因此该账户的生产开通状态暂无法独立核实。[Flights 权限](https://docs.nuitee.com/docs/getting-access-to-flights) · [API key](https://docs.nuitee.com/docs/getting-a-sandbox-key)

生产接口先按路线、日期和人数调用 `/flights/rates`，选择后对同一个 offer 调用 `/flights/verify`。正式付款和出票还需要 prebook、行李或座位附加项最终总价以及付款回执。沙盒航班是测试库存。代码按密钥和供应商响应区分环境，实际生产报价还需接入密钥后验收。[航班流程](https://docs.nuitee.com/docs/build-a-flight-booking-experience) · [Verify](https://docs.nuitee.com/reference/post_flights-verify)

## 酒店实测和接入范围

Hotels 可按城市、经纬度或酒店名从 `/data/hotels` 找物业，再按入住、退房、房间和人数在 `/hotels/rates` 获取房价、房型和条款。应用应按同一币种展示住宿总价，并在用户确认之前复查税费、不可退截止和当地另收费项。初步最低价的比较接口与完整房型报价有独立范围。正式订房还需 prebook 和 booking 回执。[酒店目录](https://docs.nuitee.com/reference/get_data-hotels) · [房价](https://docs.nuitee.com/reference/post_hotels-rates) · [订房流程](https://docs.nuitee.com/docs/booking-a-room)

使用当前部署的 Nuitée 沙盒账户做了两次只读请求。香港目录返回 HTTP 200 和 8 家酒店，包括 Hotel ICON 与 The Langham Hong Kong。对其中 5 家发出 12 月 15 日到 17 日、1 房 1 人的 HKD 询价，HTTP 200，响应明确为 `sandbox: true`，5 家均有房价数据，共 447 个报价组。此项验证到供应商 API。日常 Alice 的酒店对话入口及预订尚未接入。

## Stripe 与 Link

- **Nuitée 的付款流程。** API-only 的 User Payment 由 Nuitée 发起 PaymentIntent，并按其文档负责收款。在已支持的 SDK 或 Stripe Elements 中，实际可展示的方法由该商户和该笔交易决定。官方直接 Stripe Elements 说明位于 Hotels 技术文档。生产航班的支付方式仍需按 Flights prebook 与 booking 实际回执验证，不复用酒店假设。[User Payment](https://docs.nuitee.com/docs/user-payment) · [Stripe Elements](https://docs.nuitee.com/docs/direct-stripe-integration-stripe-elements) · [Flight booking](https://docs.nuitee.com/reference/post_flights-bookings)
- **FYP Stripe 商户的 Link。** 以目前已授权的测试商户密钥只读查 `payment_method_configurations`，HTTP 200，默认配置 `link.available=true`、`display_preference=on`。Stripe 对符合条件的 Checkout 或 Payment Element 交易显示 Link。Alice 的现有模拟出票链路使用 FYP 测试 Visa。FYP 若在生产自行收旅客款，还需要独立落实对 Nuitée 的供应商结算、退款和 Stripe 订单读回。[Stripe Link 集成](https://docs.stripe.com/payments/link/link-payment-integrations) · [Nuitée 付款选择](https://docs.nuitee.com/docs/implementing-payment)
- **Link Agent Wallet。** 代理使用的 Link Pay Token 需要收银台具有对应支持并接受授权，官方文档仅提供生产凭据流程。前次虚拟测试卡在原测试收银台被拒，详见[旧测试诊断](https://github.com/tantalum666/FYP/blob/b6685b1b9e08a17ac05443ad1891995b3a611d26/output/qa/2026-11-20-link-wallet-diagnosis/verification.md)。本轮查证了 Link 设置，生产钱包和航旅付款仍待核验。[Link Pay Token](https://docs.link.com/guides/link-pay-token)

## 日常 Mac 切换

- `7785458e26ff93bddb5b39cd5e3199d2fe325416` 已从原 8831 的 `build-info.json` 读回。服务选择 Nuitée，仅按显式测试请求进入沙盒。旧卡显示已归档，旧 OAuth 连接和票源请求均受限。
- 从冻结发行包的隔离 Chrome 用日常对话询价。缺生产密钥时显示 Nuitée 生产权限说明，既有沙盒路径仍可用。按原行程说「用测试卡」后，单次确认在隔离票源和支付模拟中产生一张测试票和一笔模拟扣款。LetsFG 调用计数为零。
- 模拟生产协议覆盖读取和核价、无生产密钥、生产权限拒绝、沙盒行程隔离、旧付款和改价入口阻止及旧票据读取。生产报价经过同一份行程和行李约束，付款未接入时作为报价显示。
- 已保留原数据和登录，切换前后 150 张表。原 Chrome 回读旧卡为已归档，输入框可用，保持叫名待机。164 项后端、450 项前端、Ruff、TypeScript 和生产构建通过。回退包为 `f684c576`，切换前环境副本保存在本机私有目录。

## 阅读与项目记录

开工查阅了日常 AGENTS、产品要求、交接与近期决定。对照原航班验收、实时航班、课堂商户、Link 钱包诊断、官方 Nuitée 和 Stripe 文档、实际已装适配器及厂商只读响应。自审覆盖新旧航班入口、OAuth、历史状态、报价环境和确认边界。已更新[产品要求](../../../product.md)、[交接](../../../handoff.md)、[决定](../../../decision-log.md)和[工作日志](../../../work-log.md)。
