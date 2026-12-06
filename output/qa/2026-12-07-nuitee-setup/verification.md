# 2026-12-07 · Nuitée Connect 开通与酒店查价

## Connect 后台实况

Chrome 已使用现有账号登录。Flights → Introduction 显示该账号为 Sandbox 并要求先启用生产模式。打开 Get production access，再打开向导的 Get started，已进入第 1 步。当前表单要填写交易／公司名、职位、可访问的官网、法定注册名称、登记地址，以及适用的登记或 VAT 号码，并确认 Nuitée 条款。身份和邮箱以页面已填写的信息为准。Verify business details 在关键资料未填、条款未确认时不可提交。

向导后续还列出 CUG 价格资格、收款商业模式、卡片验证及可选的收款银行，再到 Go Live。第 1 步仍在等待账户持有人处理。生产 Hotels、Flights、附加产品和扩大权限须从已开通账号及对应接口逐项核实。Flights 的生产接入条件参考[官方开通文档](https://docs.nuitee.com/docs/getting-access-to-flights)，活动服务另有[Experiences 批准流程](https://docs.nuitee.com/docs/getting-access-to-experiences)。

## 应用和实际供应商验收

| 检查 | 本轮结果 |
| --- | --- |
| Hotels 沙盒 | 从 Nuitée 实际查回指定入住和退房日期的香港房价。HKD、1 间房、1 名成人，给出旅客国籍代码，返回 5 家酒店的报价。省略国籍的只读探测被返回 400，因此 Alice 会要求用户给出这一参数。 |
| Alice 对话 | 冻结包中用普通文字入口展示 Nuitée 沙盒价格。OpenAI 的函数调用采用隔离协议样本，酒店报价来自真实沙盒。明确要求真实房价时，页面提示接入生产密钥。航班查询仍到 Nuitée，应用目录无 LetsFG。 |
| 生产密钥录入 | 用虚构密钥回归 `scripts/configure_nuitee_sandbox.py --production`，确认仅生产读取能解密、文件内容及输出不含明文。本轮尚无生产密钥。 |
| 真实预订 | 本轮增加酒店查询。实际生产酒店订房、航班出票及付款须等待账号和付款入口核验。 |

Nuitée 房价搜索是一间房、成人港币报价。最终房型、全程税费、退改和实际扣款在同一份供应商预订中核验。工具诊断不记录酒店的日期、目的地与旅客国籍参数。[房价接口](https://docs.nuitee.com/reference/post_hotels-rates) · [Go Live 密钥规则](https://docs.nuitee.com/docs/getting-a-sandbox-key)

## 版本、回退与项目资料

Mac 日常 8831 读回 `3d9e122396faf5c9947d352e0b14723894f01c52`。切换保留原用户、会话及 150 张数据表。回退包 `7785458e`。141 项后端测试、450 项前端测试、Ruff、TypeScript、生产构建及冻结 Chrome 路径通过。语音清单仍排除文字专用的酒店工具。

核对了日常 AGENTS、产品要求、交接和近期决定，读了前次 Nuitée 迁移验收、密钥本地录入、航旅适配、OpenAI Functions 与实际供应商接口。已同步[产品要求](../../../product.md)、[交接](../../../handoff.md)、[工作日志](../../../work-log.md)和[决定](../../../decision-log.md)。
