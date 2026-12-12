# Group 2 · Current handoff

## 12 月 12 日 · 当前版本与验收

[日常 Alice](http://127.0.0.1:8831/?page=assistant&conversation=open) 运行 `db7389b7`。上版 `3ba2b72a` 及切换前数据快照保留。已按实际服务核对 Web 入口及 12 个引用资源、151 张表和 43 条已存订单及搜索记录。GitHub `main` 为 `bb76ed24`。当前发布来自独立分支 `codex/alice-commerce-continuity-20261212`，接在 [#215](https://github.com/tantalum666/FYP/pull/215) 后。主线与设备版本分开记录。

[购物、机票、酒店及恢复验收](output/qa/2026-12-12-commerce-continuity/verification.md) 用同一段中文对话查实货、核价、确认独立测试订单并查原回执。最终后端 3,441 项、前端 456 项、最终 Web 构建的 19 项界面复验通过。未发生真实付款。

## 日常使用

[打开 Alice](http://127.0.0.1:8831/?page=assistant&conversation=open)。查真实商品可分轮说「我要买 T 恤」「纯白、XL」「两件」「哪款性价比最高」。要走模拟付款，明确说「用测试店买两件纯白 XL T 恤」。机票可说「帮我查测试机票」，再提供出发地、目的地、日期、人数和行李。酒店可说「帮我订测试酒店」，再补酒店名、入住和退房日期、成人数及国籍。说「选第一项」核价，核对后在卡上确认。说「查看购买记录」可以分类核验原单。

## 能力与限制

- Shopify 可查真实商品并核实原商家未付款结账单。跨商家的运费和税费可能要等补充地址后才能确定。模拟付款由独立 WooCommerce 测试店完成。
- 航班和酒店使用 Nuitée。生产模式尚未开通，普通查询缺权限时可说「那我们走一遍测试」。Nuitée 托管航班的等额预授权可以是出票后的最终测试状态。另行收款的测试商户仍以实扣凭证为准。
- 已确认的酒店、机票和购物记录按原登录核验。临时 Stripe 测试商户沙盒有效至 2026 年 12 月 19 日，影响测试购物和代理收款的机票。酒店使用独立的 Nuitée 测试支付。没有新增本人手动测试的用量上限。
- 普通文字与语音分别配置 GPT‑6.2 Sol 和 GPT‑Live 1.1。当前改动用协议回放验证语言工具和跨模式接续，另用原服务核验订单。未在本轮调用付费语音或模型，也未在真机 iPhone 或 Pi 上验收。

## 其他设备与已有工作

本轮只更新日常 Mac Web。原生 iPhone 模拟器和原 Pi 沿用各自上一次设备记录。此前交付包括[同一对话与语音](output/qa/2026-12-01-one-conversation/verification.md)、[日常测试购买](output/qa/2026-12-03-classroom-commerce/verification.md)、[姿态监测](output/qa/2026-11-30-li-posture-monitor/verification.md)及[桌面定位](output/qa/2026-11-30-aruco-wide-progress/verification.md)。更多材料见[历史交接](https://github.com/tantalum666/FYP/blob/3ba2b72a2c529eba624b5ec887dd3aef9719bd99/handoff.md)和[工作日志](work-log.md)。

## 下一步

在临时商户有效期内，用获准的模型额度在日常入口进行真人语音和不同自然表达的整段复验。保留账号和付款的原有边界。
