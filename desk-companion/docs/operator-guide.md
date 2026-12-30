# Desk Companion 操作与安装说明

## 12 月 30 日 · 指定网站

想在 Amazon、eBay 或 Shopee 买东西，可以说「在 eBay 美国站帮我找一个 128 GB 的 U 盘，付款我自己来」。选「本人结账」再去商城，回来登记含运税总额或标记未付。要试付款则选「模拟下单 → 本人试付」，认准 Stripe 页面上的 Sandbox。直接链接缺单价时无法试付。另有独立的 Zinc 模拟配送。见[逐步操作和运行条件](marketplace-checkout.md)。

从普通对话说「在淘宝找两件白色 XL T 恤」或「在 Booking.com 查广州四季，三月二日住到三日，一个人」。报价来自公开目录、预订网站比价或本人批准的单次网页查询。原站结账由本人完成。需要完整测试时指定 WooCommerce 测试店或 Mews 演示酒店。两条路径分别核实模拟支付和未付款的预订。详见[站外购物和订房](other-merchants.md)。入口是否已更新及可以使用的商户见[交接](../../handoff.md)。

## 12 月 29 日 · 日常使用入口

在自己的 Mac 打开 [Alice 日常对话](http://127.0.0.1:8831/?page=assistant&lang=zh)。手机和 Pi 通过本人的私人登录卡打开常在线服务。两处资料各自独立。要在另一台设备继续，先登录同一个常在线服务，查看「购买记录」或「我的安排」。只在本人决定保存时开启「允许保存文字会话」和「也记住语音对话的最终转写」。是否让 AI 使用历史记录需要另行选择。

直接说「帮我查测试酒店，广州四季，明天入住后天退房，一名中国籍成人」，或「帮我查测试机票，香港去东京羽田，三月二日单程，一位成人托运二十公斤」。先核对日期、房型、航段、行李和实际总价。机酒使用 Nuitée 沙盒。测试收款登记有期限，到期后须重新获得有效登记，不能自行延长。

购物可说「帮我查两件纯白 XL 的 T 恤，用 Shopify 开发店测试付款」。选款后商品页显示规格、库存和小计。确认只在开发店演练后再创建测试草稿，原卖家不发货。遇到中断先查看原单。不要在对话中发送卡号或付款凭据。[发布与回退依据](../../output/qa/2026-12-29-alice-release/verification.md)

## 12 月 29 日 · 较早的隔离环境检查

[这次软件验收](../../output/qa/2026-12-29-alice-daily/verification.md#q1)使用应用提交 `23df9b9e`。运行前先看[实际版本与开放条件](../../handoff.md)。全新安装默认走 Nuitée 机酒与 Shopify 目录。能查真实商品不代表可以在开发店创建草稿。缺少商家或模型时先看实际连接，勿复制日常账户私有目录到试用服务。

### 恢复业务资料

停用会继续处理订单的旧进程，保留所有原件和未决清单。先核对已提交的原单、授权与账本。新版自动快照带 `desk_backup_manifest` 标记，不能直接作为在线数据库启动。旧版程序和没有标记的旧副本不受这项保护。

在 `desk-companion` 目录中，使用与来源相同的可信账户和当前数据库格式，命令如下。路径为示例。

```sh
.venv/bin/python scripts/recover_business_backup.py \
  --snapshot /private/alice-recovery/desk-snapshot.sqlite3 \
  --output /private/alice-recovery/review.json
```

只读提取独立的、本人所有的 schema 3 完整快照。不能使用活动文件名 `desk.sqlite3`、符号链接、硬链接、其他用户可读的文件，或仍需 WAL 和日志的副本。使用私有目录和全新的输出路径。程序复用业务导出和导入预览校验。文件仍含私有资料。校验值只能帮助发现损坏。

在新服务重新登录，先到「导入与分享」核对业务备份预览。只有同一次授权下才能应用。取消后重新选择文件。登录、设备授权、云账户和待执行的订单不会从导出中重建。移动端超出原生传输大小时，改在可信浏览器中访问同一服务。恢复后分别核对待办、日程、记忆和原订单来源。

## 12 月 28 日 · Mac 关机时的入口

在手机或 Pi 上使用[常在线服务](shared-desk.md)，每台设备分别登录。服务器直接执行已授权的查询、安排和跟进。Mac 本机版的资料、自动登录和叫名设置都保留在原处。以下「本机」和「桌面服务」的开关针对独立安装。远端使用时需要网络、当前服务的权限与本人登录，页面唤醒需要另行同意传音。

## 一句话安排和持续跟进

在原有对话菜单里选择「我的安排」。确认前先看日程、准备提醒、商家小计和跟进截止时间。正常开启桌面服务才能在页面关闭后继续查价。复查使用本机的后台工作进程，不需要再次启动语音或模型。已有测试订单从「购买记录」逐单核验。[操作指南](personal-plans.md) · [本地验收](../../output/qa/2026-12-27-personal-agent/verification.md)。

## 日历与机酒安排

在普通对话说「我想去东京玩」。有已授权的 Google 主日历时会一起核对，未授权时只核对本机资料。若 Google 授权失效，打开「连接 → Google Calendar → 重新连接」。重新授权后重新查询才会用到新账号。没有接通生产机票与酒店时，普通规划会明确标注沙盒，指定只看真实报价则说明缺少的条件。[试用和筛选规则](trip-planning.md) · [验收](../../output/qa/2026-12-26-personal-trips/verification.md)。

## 12 月 26 日 · 快速接话、实时画面与价格提醒

语音仍由桌面服务校验登录、预留用量和执行工具。支持该模式的桌面可在私有 `service.env` 中设置 `DESK_LIVE_WEBRTC=1`，按原方法重启服务。默认示例保持关闭。日常使用时在「日历与助理 → 语音连接」选择「快速接话和实时画面」。浏览器需要能直接连接 OpenAI 的 WebRTC 媒体服务。模型 HTTP 代理只处理控制请求。准备失败或票据过期时普通语音仍可用。已经激活后不自动重复开通话。

- 平时可打开「叫 Alice 唤醒」。声学唤醒留在本机，准备连接不采音。叫到名字后，看到「已开麦，可以说话」即可提问。没有工作的普通通话安静约一分钟后结束。
- 需要较长停顿时，在连接准备好后打开「摄像头与麦克风 → 开启本次云端待机」。这会启动一次有费用的语音会话，最长十分钟。任何人声都可能恢复对话。切到后台仍可能传音，关麦即结束，不自动续开。
- 通话中选择「打开摄像头」预览，点「分享实时画面」才会发送。停止分享、进入待机、切出页面或结束通话会关闭共享轨道。延长待机或分享画面的通话需要在屏幕上确认软件修改。
- 购物和旅行用同一个价格提醒列表。后台需保持桌面服务和当前登录有效。商品提醒只保存确认过的搜索条件，达标后重新查询。酒店按所选测试房型及原条款复查。付款需要单独确认。暂停主动跟进时仍可手动核价。

回退语音时优先选择「普通语音」，也可以将服务开关调回 `0` 后重启。回退整个应用前，保存当前资料快照，结束或等待新的 Shopify 和酒店提醒过期。旧程序只认识原有的购物清单和机票提醒。不要用旧快照覆盖期间的新订单和消息。原有 iPhone 来源、账本、语音账号和支付授权独立保留。[验证范围](../../output/qa/2026-12-26-alice-webrtc/verification.md)

## 本机拥有者的手动 OpenAI 测试

日常 Mac 的私有 `service.env` 可使用 `DESK_OPENAI_OWNER_TESTING=meter_only`。它与已有 `DESK_OPENAI_DAILY_LEDGER` 配合。已登录拥有者主动发起的语音、文字和新建电脑作业可直接开始，原账本继续记录费用和实际回执。后台及非拥有者请求沿用原授权。要恢复拥有者的费用上限，移除这一行并在当前通话结束后重新载入日常服务。保留账本文件即可延续全部历史用量。[验收](../../output/qa/2026-12-03-owner-testing/verification.md)。

## Nuitée flight sandbox

Choose API integration and Flights on the enrolled desk’s Nuitée dashboard. Run `PYTHONPATH=backend python scripts/configure_nuitee_sandbox.py /absolute/private/profile` from `desk-companion`. Enter the private sandbox API key and sandbox Stripe publishable key at the hidden prompts. Point `DESK_NUITEE_SANDBOX_PROFILE` at that owner-only directory when starting the desk. Use `--replace` after an intentional credential rotation. The profile stays outside Git and release packages.

For an original test purchase, name the Nuitée sandbox, flight date, airports, one adult and checked weight in ordinary chat. Select the priced fare and confirm the named test Visa. Direct production-card credentials and real passenger data have no role in this test. [Checkout and receipt states](live-flight-agent.md#nuitée-traveller-card-sandbox).


## 26 November · Locked devices and monthly admission

The normal Mac serves the enrolled simulator and Web client. An independently running Pi needs its own share of the same operator-approved daily and monthly ceilings. On the primary ledger, use `reserve_device_share` to debit a named peer’s fixed share, then pass the returned terms to `renew` on that peer. Retrying the issuance for the same device and terms returns the original receipt. Keep the opening statement, historical holds and each ledger private. [Original-device acceptance](../../output/qa/2026-11-26-pi-account-and-power/verification.md). Renew through `desk.openai_calendar_allowance.renew` only after reconciling the organization’s cost opening; identical terms are idempotent and overlapping terms are rejected. Store separate day and month ceilings in micro-USD. Keep the former daily-only term closed for older executables. In Diagnostics the statement opening, observed estimates and unresolved holds have different meanings.

[Mac and Simulator setup](web-push.md) · [Current release and hardware scope](../../output/qa/2026-11-26-grok-and-locked-reminders/verification.md).

2026-11-02当前网页：[OpenAI／Alice唤醒契约](openai-alice-wake.md)。页面勾选一次“叫Alice唤醒”后，本机监听名字，再启动云端对话；安静后回待机。不要同时启动下方旧设备CLI工作进程争用麦克风／会话。最新配置与实验关闭状态以handoff为准。

2026-10-31：**已有数据库先按[显式迁移步骤](pr5-integration.md#store-migration)升级，再启动新版。**正常启动拒绝旧 schema 1／2；原 PR5 personal_memories 另有转换。先停所有服务并独立核对备份，命令不会代做这两步。本轮只验证了虚构副本。
2026-10-29接续：网页／App共用对话内操作卡片和Ask first／Full access设置；手机管理改为有返回键的整页导航。[维护契约](software-maintenance.md)／[本轮QA](../../output/qa/2026-10-29-assistant-permissions/verification.md)。本机免登录会话失效后重新建立会话并保留输入，不自动重试未确认写入。

<!-- FYP-CONTEXT-20261027 -->
> 2026-10-27 核对：**现行规范／入口**。已按本轮保存状态核对；最新软件、GitHub main 和 Pi 部署分开，Pi 暂停、旧 API 预算关闭。 [新聊天入口](../../START_HERE_NEXT_CHAT.md)。
<!-- /FYP-CONTEXT-20261027 -->

适用：Group 2单拥有者原型。先使用本地日历，再按实际条件连接设备与服务。以下命令在`desk-companion/`执行。配置中没有真实账号密钥。

## 本机免登录预览（2026-10-28）

当前开发预览显式使用`DESK_LOCAL_PREVIEW=1`，打开网页或已连接的模拟器即可进入，无需设置用户名／密码。仅接受直接回环请求；公网、远端、转发和外部Origin不能使用。正常API权限、8小时会话和写入批准保留；关闭该标志恢复下节登录方式。真实设备／Pi／公网不自动采用此模式。隔离数据、启动命令及当前模拟器入口见[实现说明](../../planning/2026-10-28/phone-simulator-implementation.md)。

## 1. 日常操作与配对

拥有者登录有效8小时；配对屏幕使用独立身份，可在连接页撤销。长期常亮屏先登录，在设备界面的Connections选择“Keep this display paired”。退出登录会清理该终端凭据，不能用退出按钮保留同一配对身份。

手机／另一浏览器选“Pair with an existing desk”，输入拥有者生成的8位单次码。码有效2分钟；申请有效5分钟。拥有者核对两端4位号码后批准。iPhone的长期令牌由原生桥保存到Keychain，不放入localStorage。拥有者管理、导出、分享和第三方授权要求重新进行拥有者登录。

当前所有配对屏幕属于同一个人的工作空间，不是学校多人租户系统。私人／可展示是展示政策：普通已授权控制界面可编辑本人内容，常亮屏可在离桌或无法判断时隐藏私人标题。分享是单独生成的只读授权。

## 2. Linux／Pi主机

2026-10-27：用户已暂停实机。以下教室成功是历史结果，不能直接在宿舍复用旧 IP。当前 Student 接入但远程超时，Halls 冷启动 v2 已写好但未运行；恢复入口见[当前交接](../../handoff.md)。

Pi5 8GB已实际启动并于10月26日通过NETGEAR02接通Mac网页与桌面。按[无屏幕连接说明](pi5-usb-mac.md)使用Wi-Fi连接脚本；USB数据仍未接通。当前卡含systemd路径／8891来源／VNC认证热修复，新的统一Omni代码仍待同步。外接屏幕与离线镜像说明保留在[首次启动说明](pi5-first-boot.md)。下列手动安装流程用于其他主机，Pi现场性能仍需实测。安装Node、uv和Python依赖后，执行README中的前端构建。系统需具备Chromium、摄像头权限、音频系统和中文字体；Debian系可按实际镜像安装`chromium`、`libgl1`、PortAudio和`fonts-noto-cjk`。不要把Mac安装结果当成Pi已安装。

```sh
uv sync --frozen --extra vision --extra audio
.venv/bin/python scripts/fetch_models.py
.venv/bin/python scripts/fetch_wake_model.py
.venv/bin/python scripts/diagnose.py
.venv/bin/python scripts/install_linux.py
```

最后一条默认只在`.runtime/linux-preview/`生成可审阅单元。目标Linux确认路径后：

```sh
.venv/bin/python scripts/install_linux.py --install --enable
systemctl --user status desk-companion.service
./scripts/kiosk.sh
```

它只启用API；相机、语音和输出单元保持关闭。10月26日修复WorkingDirectory／EnvironmentFile的路径引用；四个生成单元经Pi systemd解析通过，实际运行也验证了含空格／百分号路径及环境文件读取。可将kiosk启动器加入目标桌面会话的自动启动。X11启动器只调整当前显示会话的屏保／DPMS；Wayland的空闲抑制、触摸键盘、旋转和背光要在所用桌面环境上配置验证。Chromium保持默认沙箱。代码没有修改当前Mac的全局休眠。

网络访问使用[示例Caddy配置](../config/Caddyfile.example)及`DESK_PUBLIC_ORIGIN`。先确定主机名／局域网地址、安装可信证书，再配对手机；不会自动开放公网或跳过证书验证。API继续绑定回环，由TLS代理转发。

## 3. 摄像头与个人标定

```sh
PYTHONPATH=backend .venv/bin/python -m desk.agents.camera --camera 0
```

进程先查询“允许观察”，未允许／已暂停／控制连接失效时不会持续打开相机。允许后在界面依次记录平时姿势、轻微前倾、轻微侧移。每项需至少20个有效观察且持续至少5秒；无法分开的姿势会要求调整机位。移动相机、换输入或改变分辨率后应重新标定。设备编号相同的物理移动不一定能自动检测。

模型只提供可见关键点。亮度、可见性、多人数、时序和标定匹配由程序检查；缺帧／遮挡等显示“无法判断”。不会用不可靠髋点算角度，也不把低置信度当作正确姿势。默认不保存或上传图像。

macOS使用MediaPipe0.10.35，已实际运行空帧；1.0.1的macOS CPU图存在已复现的问题。Linux使用1.0.1，因为该发行版有官方aarch64轮子；Linux分支已在ARM64容器安装／导入，并装入离线镜像；没有在Pi实跑。模型内容使用SHA256固定。

## 4. 回放演示

回放只能在明确设置`DESK_ALLOW_REPLAY=1`的隔离运行目录使用。主服务默认关闭。

```sh
DESK_RUNTIME_DIR="$PWD/.runtime/demo" DESK_ALLOW_REPLAY=1 .venv/bin/python -m uvicorn desk.app:create_app --factory --app-dir backend --host 127.0.0.1 --port 8832 --no-access-log
```

在第二个终端启动：

```sh
.venv/bin/python scripts/replay_posture.py --runtime .runtime/demo --api http://127.0.0.1:8832 --seconds 600 --pose reference
```

界面标定时，回放会提供对应的合成姿势。可用`--pose forward`／`side`／`away`／`dark`演示，或使用`--control`指定仅包含姿势名称的本地文件。画面和记录始终显示Replay。回放产生的姿态提醒不会驱动已连接的真实输出。

## 5. 自然语音

新版的 `DESK_VOICE_PROVIDER=openai_live` 使用 `DESK_VOICE_MODEL=gpt-live-1.2`。文字与工具委派保留 `gpt-6.2-sol`。从 [service.env.example](../config/service.env.example) 核对配置。旧的 1 和 1.1 在服务初始化时转到 1.2。回退要还原上一个程序和它的环境文件。保留资料库和账本，启动后核实服务端回执。普通 Live 每轮等待上限为 60 秒。

「助理风格」里可切换试听，按「保存声音」后下一次通话生效。「设置 → 日历与助理 → 语音回复时机」可选「多等一下」「自然」「尽快回答」。默认「自然」。选择「尽快回答」可能使 Alice 在长停顿时先开口。试听只读本机已有片段，不触发新的模型生成。未安装片段的设备仍可选择内置音色。

核对机票价格时检查行李、总价和未付款状态。若模型说出的港币金额无法核实，卡片仍显示已确认的价格，对话会标明「金额未播报」。有匹配音频的日常设备会提示「请看卡片上的金额」。提示音不含价格，不能作为付款或数字播报成功的证据。

[本地叫名与会话约定](openai-alice-wake.md) · [Mac 与模拟器实际检查](../../output/qa/2026-12-26-live12/verification.md)。

### 2026 年 10 月的其他语音适配器与旧等待策略

当时选择的 Qwen3.8 Omni 同时承接拥有者输入框与语音，使用同一上下文／记忆／工具。完整合成操作链和实际播放采样已有最终 QA (local historical material: `output/qa/2026-10-23-ai-acceptance/resumed/verification.md`; not included in this checkpoint)；真人声学与 Pi 尚未验收。早期 PR #15 不包含全部最新本地功能。所有已执行预算均关闭；普通示例不自动读取私有 Key。

后端从环境读取配置。复制[service.env.example](../config/service.env.example)到`.runtime/service.env`并设权限0600；systemd会读取该文件。手动启动时由本机安全加载环境后再启动服务，不把密钥粘贴到前端或Git。

| 字段 | Qwen Omni | Qwen Audio | Gemini Live |
|---|---|---|---|
| `DESK_VOICE_PROVIDER` | `qwen_omni` | `qwen_audio` | `gemini` |
| `DESK_VOICE_MODEL` | 留空默认`qwen3.8-omni-flash-realtime` | 实际获准型号，如`qwen-audio-3.1-realtime-plus` | 实际获准型号，如`gemini-3.8-live` |
| `DESK_VOICE_ENDPOINT` | 留空默认`wss://maas.qianwenaiapi.com/api-ws/v1/realtime`，不带query | 对应工作空间`wss://…maas.aliyuncs.com/api-ws/v1/realtime`，不带query | 可留空使用官方端点 |
| `DESK_VOICE_API_KEY` | 可留空，显式`DESK_QWEN_CREDENTIAL_FILE`绝对路径读私有Key | 对应工作空间密钥 | Gemini密钥 |
| `DESK_VOICE_VOICE` | 留空默认Tina，尚非最终选声 | 可选官方音色名 | 可选官方音色名 |

配置重启后，“Configured”仅表示字段可用；真实连接、语言效果、费用和自然度要另外测试。没有凭据时不会自动调用服务。用户选择Omni，其余适配器仍保留；Omni本次短测不替代真实麦克风、语言自然度或Pi验收。

浏览器／iPhone在助理里“Start conversation”后申请麦克风并持续交谈，不必按住按钮。浏览器请求AEC／降噪，结果取决于设备。输入PCM16、16kHz、单声道；输出24kHz。每轮5秒仍等待给提示、10秒仍无合格播音结束并围栏迟到结果。More → Response timing显示首包／首音／工具后首音来源；后者不是自动语义正确评分。每次会话最多10分钟，45秒无活动会结束；不会自动重连造成重复费用。打断清空播放，取消未确认草稿；已保存日程不会被打断撤销。

日历和命名动作由后端工具执行。默认Ask first时创建／修改／删除先在对话卡片确认；已支持软件操作可显式启用Full access，设备预设仍独立确认；模型没有确认接口。命名动作排队与驱动回执分开。软件停止可直接请求，不受另一个待保存日程阻挡。

Omni活动语音会话中，拥有者可主动选择一张图片或浏览器屏幕来源。图像会送至已配置语音提供商，不打开摄像头；最多1280×720 JPEG、1fps，后端检查身份、分享状态、大小与速率。停止屏幕分享或结束对话会释放采集，已发内容仍在当前提供商上下文中。选择图片后直接提问；模型使用随音频提交的图像。配对终端不开放该分享功能；移动端无屏幕接口时按钮禁用。

较早的设备CLI唤醒路径（不同于当前网页Alice入口，Pi仍暂停）：

```sh
PYTHONPATH=backend .venv/bin/python -m desk.agents.voice --language zh
```

需先在偏好中允许本地唤醒，且已配置服务。此旧CLI示例仍使用 **Hey desk**／**你好桌伴**；当前网页已按用户决定使用 **Alice／爱丽丝**。sherpa-onnx模型在本地识别，检测到词后才申请语音会话。sounddevice路径需使用合适的AEC麦克风／扬声器通道；尚无真实回声或唤醒率结论。浏览器会话与本地工作进程共用单会话限制。

当前完整Alice角色出口为`?surface=avatar`，支持旋转／缩放及原生表情；纯黑输出加`&clean=1`，反射显示可加`&mirror=1`。嘴部跟随浏览器实际输出音量，尚无逐音素口型或跨设备声音桥；风扇／反射器接口与光学仍需实物确认。

## 6. 灯光与机械臂

默认停机，API只接受命名预设，没有任意角度、脚本或抓取接口。控制器需持续心跳；命令5秒过期、只领取一次、重启不重放。模拟回执显示Simulated。

```sh
PYTHONPATH=backend .venv/bin/python -m desk.agents.outputs --driver simulator --runtime .runtime/demo --api http://127.0.0.1:8832
```

真实驱动使用PCA9685／ServoKit与GPIO Zero，需在目标Linux安装相应驱动。以[outputs.example.json](../config/outputs.example.json)复制至`.runtime/outputs.json`，完成台架标定后再填写实际限位、脉宽、预设和停机GPIO；样例`commissioned=false`不能直接启动电机。

```sh
PYTHONPATH=backend .venv/bin/python -m desk.agents.outputs --driver pca9685 --config .runtime/outputs.json
```

采用常闭停机检测；实际设备还需要独立电源切断，不把GPIO软件检测当成物理急停。首次启用先在台架设定的rest位置开始。没有编码器，`driver_completed`仅说明驱动写入完成，不证明机械角度正确。实物型号／电源／包络仍须验证。

**RIG-Arm候选（2026-10-05）：**[研究与接入缺口](../../research/2026-10-05-rig-arm/secondary-development-review.md)已核对，尚未增加RIG驱动；不要把上面的PCA9685命令用于其SCS009总线舵机，也不要把端口80 `/mcp`当作所有出厂固件均有的接口。先取得实际型号／版本和工具清单，再完成停止、限位和反馈台架检查；teach_stop或关闭空闲微动不能当作动作急停。开发时保留当前输出默认停机。

## 7. 日历、分享与恢复

- 普通事件保存本地墙钟时间和IANA时区；全天事件以日期表达。查询最多62天，最多3000个发生项；单库最多500项主事件。
- 重复按公历；每月31日或闰日不存在时跳过。农历目前用于显示，不是农历重复。
- 声音默认关闭；常亮屏需要主动启用声音。安静时段抑制声音，不删屏内提醒。简报使用可用的本地系统语音；没有本地语音时仍可显示／提示。
- 香港天气每10分钟刷新，失败保留来源时间并标过期。假期数据覆盖2025–2027，指公众假期；其他地区未选时不猜测。
- ICS导入展开所选范围内的发生项为单次副本，默认私人／无提醒。预览显示新增、相同、变化与跳过原因；匹配变化只有明确勾选后替换，版本冲突会拒绝整个应用。
- ICS导出包含原生系列和例外。文件不是云端实时同步。
- Google连接使用只读scope、一次性状态、PKCE和后端加密令牌。需自己的Cloud OAuth客户端与回调地址；导入前预览，不向Google写入，也不自动删除本地副本。
- 忙闲分享只返回合并时间段；详情分享只返回可展示标题和时间。分享码在URL片段中，API校验撤销／到期；不自动发送链接或暴露公网。
- 业务备份包含事件、例外、设置快照、事务及每件最近20条进展、未删除的拥有者事实和更正记录、已保存的人格，以及电脑作业记录和已指定文件夹。不含登录、配对、云令牌、作业运行令牌、原始媒体或vault密钥。恢复只合并缺少的事项、事实、人格和作业，保留现有事项、事务、事实、人格和当前设置；恢复的新增事务默认暂停跟进，仍在运行的作业恢复为待审阅。JSON校验值用于发现损坏，不是加密或真实性证明。

## 8. iPhone与系统功能

部署原生 iPhone 客户端时，使用 [示例](../config/service.env.example) 中的 `DESK_NATIVE_CLIENTS=1` 并重启服务。保留现有监听地址和登录范围。纯网页部署可以关闭。原生桥负责登录、获取票据与读取试听，网页视图从 `capacitor://localhost` 分别连接 `/api/wake/ws` 和 `/api/voice/ws`。票据有效期和单次消费规则保持不变。

验收时先从目标客户端发起连接，检查本地叫名的 ready 和 wake、语音的本地应声、上游就绪与关闭回执。若 HTTP 成功但 WebSocket 返回 1006，检查实际请求来源、原生开关和服务端拒绝记录。不要放宽跨域配置或信任空来源。

```sh
cd frontend
npm ci
npm run build
npx cap sync ios
node scripts/configure-ios-features.cjs
cd ..
.venv/bin/python scripts/prepare_ios.py
```

`prepare_ios.py`是Xcode下载受阻时的可复现路线：下载官方8.5.2框架、验证其官方SHA256、引用本地Swift包。不修改框架内容。SDK版本改变后需要重新核查，不能沿用旧校验值。

打开`frontend/ios/App/App.xcodeproj`，scheme为App，bundle为`dev.group2.deskcompanion`，iOS17+。2026-10-28全屏Alice版本已在iPhone17Pro／iOS26.5编译、安装、启动并检查实际画面；原生触控／键盘尚未通过完整自动验证，见QA (local historical material: `output/qa/2026-10-27-phone-simulator/verification.md`; not included in this checkpoint)。真机Team、App Group与签名需使用拥有者账号配置，未进行App Store提交。

正常首次填桌面HTTPS地址，再配对。当前本机模拟器已设置回环主机地址并使用上述免登录预览；HTTP回环只对Simulator开放。手机进入全屏Alice首页，从Plan查看日历／事务、More打开管理面板；对话输入在面板切换时保留。通知由使用者在Settings（原Device）页面启用，最多缓存未来七天64条，离线时远端修改不会自动同步，重新打开App刷新。私人标题在通知及小组件中始终隐藏。

WidgetKit含小／中尺寸，缓存超过20分钟提示刷新。系统控制实际刷新频率。快捷入口为打开Today和准备新事件，后者只打开表单，不直接创建。退出或撤销后本App清理本地快照和通知；原生通知仍不是APNS远程推送；另有默认关闭的浏览器Web Push，真实交付需独立验证。

## 9. 主动事务与文字AI

Tasks中创建并保存事务，记录截止与下一步。需要安排工作时点时选择“Choose time in calendar…”，检查并保存独立日程；这不会自动标记事务完成。下次检查到期后出现一个入口，可以保存进展、延后一小时、暂停、完成或取消；完成／取消可在History恢复。步骤全部勾选仍须明确确认整体完成。

未配置AI时，助理明确使用本地规则：`Track: report`／`跟进：报告`准备事务草稿；在事务详情选择“Discuss this task”记录新进展，检查后保存。本地规则不会理解任意表达，也不会自动把进展改成新的状态。网页和 iPhone 都把这条回复显示为事件流；手机可能一次拿到整段正文。字段见[助理回复流](assistant-stream.md)。JSON 接口仍在。

拥有者配置Qwen Omni后，输入框与语音使用同一模型、上下文与记忆。下面是保留的独立文字适配器配置，可用于未配置Omni时的HTTP文字入口和显式后台建议，不是Omni日常对话的第二个聊天模型：

| 环境变量 | 内容 |
|---|---|
| DESK_TEXT_PROVIDER | none（默认）、qwen、gemini，或离线演示用的fake |
| DESK_TEXT_MODEL | 账号实际可用、支持JSON输出的文字型号 |
| DESK_TEXT_API_KEY | 该服务的密钥，仅留后端私有配置 |
| DESK_TEXT_ENDPOINT | Qwen官方工作空间兼容接口，路径以/compatible-mode/v1/chat/completions结束；Gemini可留空 |
| DESK_TEXT_BACKGROUND | 默认0；明确启用后1，为待跟进提示补充AI建议 |
| DESK_TEXT_DAILY_CAP | 默认40。只有1至500的整数会替换默认值。这是UTC日内文字对话的托管调用上限，含失败和重试。跟进建议仍单独最多20次 |

后台建议最多20次尝试／UTC日，失败计入，不自动重试中断请求；失败保留本地规则提示。文字对话的托管调用另受 `DESK_TEXT_DAILY_CAP` 约束。无法使用的模型回复会重试最多三次，然后告诉拥有者没有修改。单个工具超时后不再重试，晚到的未批准草稿会被取消。拥有者在助理面板查看工具记录和一句说明；配对屏不能打开这份记录。主程序关闭后不能继续检查，主机仍须常开。自然语音单独按第5节配置；没有从本机其他项目读取或复用密钥。

`DESK_TEXT_PROVIDER=fake`只用于离线演示。它不读取密钥，也不发起网络请求。演示数据、口令和十分钟讲解顺序见[演示稿](demo-script.md)。

详情与数据边界见[事务契约](task-tracking.md)。可选文字服务尚未真实试测；第5节 Omni 已完成虚构日历／记忆全链与合成多语言采样。`configured`只是配置有效，不能当作质量或费用验收。浏览器Web Push虽有默认关闭的实现，真实远程锁屏交付仍未验证；没有邮箱监控或学校服务器部署。

## 10. 受限电脑作业

默认`DESK_COMPUTER_ENABLED=0`，只控制专用笔记目录。拥有者还可以在 File activity 的文件夹设置中指定一个已存在的真实文件夹；该路径的任一层不能是符号链接，也不能是运行目录本身、上级或子目录。按[电脑作业操作说明](computer-jobs.md)试用。对话内文件卡片与File activity要求拥有者会话，配对终端不能批准；模型只能准备、查询或请求取消，不能提交路径。默认核对全文及目标后Allow once；Full access可授权新请求的既有受限工具。结果未知时先Check result，不要重复生成相同任务。

没有安装LCU、启用Mac录屏／Accessibility或操作硬件。已新增Linux专用Mousepad→Chromium流程并在隔离ARM64容器实际跑通，DESK_LINUX_DESKTOP_ENABLED显式启用；它不具备任意桌面操作能力。10月6日[云端核验](../../output/qa/software-completion-2026-10-06/verification.md)保留当时浏览器受限的事实；10月9日[本地整合核验](../../output/qa/2026-10-09-dot-integration/verification.md)补充实际浏览器操作及语音断连回归。普通启动仍默认关闭笔记执行；需要试用时只按作业说明在独立运行目录启用。

## 2026-10-15 记忆与人格

拥有者可在Memory查看「我了解的关于你的事」、更正、忘掉或设7天到期，并在同一页查看「为什么提醒我」。相同文字不会存成第二条。填充词不同、同一姓名或同一偏好主题会出现核对建议，确认后才停用旧的一条。`记住：`、整句姓名或偏好先生成草稿，默认单次确认；Full access下受支持的新拥有者请求可自动应用。配对终端不能经助理草稿、文字或语音取得事实。人格冲突会保留草稿；“放弃草稿并加载当前人格”才替换为服务端版本。保存回执丢失时使用“Check save status／核对保存状态”，不另建操作；恢复只清理匹配的草稿。重置默认人格仍增加版本。业务备份包含未删除的事实、已保存的人格和电脑作业记录。它仍不是整机镜像：登录、配对和云令牌不在里面。

安静时段、早晨简报时间和可选晚间检查在同一份偏好里。检查出现时会写明为什么出现；安静时段内不新发。关闭某一条检查不会删除事务。同一页的「我该怎么说、何时打扰」保存语气（平实／温暖）、详略（简短／平常）和主动程度（关闭／较少／平常）。只有按下保存才写入，对话不会擅自修改。关闭会停掉早晨和晚间检查；较少保留早晨简报并跳过晚间检查。事务跟进仍用各自的开关。旧的偏好记录没有这三项时按平实、平常、平常补上。文字和语音提示把人格放在最前，安全规则在风格句子之前。默认平实、平常、平常时，本地回复原文不变；简短只留第一句，温暖只加固定招呼，关闭主动时去掉“要不要／Want to”这类建议句。离线场景在 `evals/persona_style.json`。

## 当前助理与常驻人物操作（2026-10-22）

Assistant opens directly into one composer. Empty text shows the configured microphone action; entered text shows Send. More opens file activity, help and character review; rejected A1 studies remain historical. Plus provides briefing, or selected-image/screen controls during an eligible owner voice session. File actions show a full-content approval card in Ask first; Full access authorizes eligible new requests through the same bounded executors. Unknown writes are independently reconciled. Local mode states the supported text-rule scope. With Qwen Omni enabled, owner text and voice use the same model and context; typing does not request a microphone.

2026-10-23续轮：新连接最多缓冲5秒早到语音，取消立即丢弃；对话失败或10分钟到期后需本人再次发起，不自动收费重连。记忆确认后重新连接会读取新事实，旧连接释放期间短暂等待。改口产生的新草稿会取代同一事项旧稿，取消及过期不能再确认。若最新日程无法核实，显示失败并停止连接，不把旧数量当成新结果。

The current resident is AliceChan. Drag, wheel/corner/slider resize and left/right/bottom docking remain available, with recall and intact2D fallback. Click produces a short response; native expressions and speaker-output mouth amplitude remain. Rejected A1 motion studies are historical. See [avatar limits](avatar.md). Resident display never starts a microphone, screen share or paid session automatically.


## 2026-10-27 网页布局与操作更新

桌面角色默认位于侧栏预留区域，伙伴控制可切换自由悬浮／回侧栏。编辑和审核模态框会暂停角色；宽屏助理保持角色可见。1200px及以上助理打开在右侧，主页面可以继续使用；小窗口回到弹层，跨断点保留输入。事务讨论使用同一个网页助理入口，已有对话时先正常关闭／处理草稿，不再叠开第二个助理。

新建日程先填标题和时间，详情／提醒可展开；收起仍显示分类、隐私和提醒，保存／取消固定可见。记忆删除先确认，风格编辑保留未保存保护；记录筛选可展开和清除。日／周／月与中文日期展示已回归。此段是27日网页及共享组件结果；28日手机实现另见上述接续说明，不代表Pi部署。[完整说明](../../planning/2026-10-27/web-ui-implementation.md)。

Web Push 默认关闭，说明见 [web-push.md](web-push.md)。只有 `DESK_WEB_PUSH=1` 才在本机生成 0600 私钥并向已订阅的浏览器发送；安静时段和重复 id 仍然不发第二次。

## 2026-10-28 整合与操作恢复

文字流中断时保留原操作编号；核对状态会恢复原回复并清掉对应错误，不把待确认记忆草稿写成已保存。重新登录可恢复已知拥有者操作回执，但不恢复上一次登录的聊天历史。配对身份不能确认目标草稿或应用拥有者备份。

手机仍为全屏Alice＋Plan／More。记忆页把近期活动、别名、档案、目标和检查记录按需展开；别名输入也有离开保护。网页增加拥有者诊断入口。身份降低时旧私人聊天／诊断清除；本地预览续期保留未发送输入。450项后端、89项前端及本轮浏览器范围见[QA](../../output/qa/2026-10-28-grok-review-merge/verification.md)，不等于已更新原生模拟器／Pi或真实模型验收。

## 权限与对话内恢复（2026-10-29）

输入框下方或Settings → Assistant permissions可选择Ask first／Full access，再按Use…保存；两处使用同一工作空间设置。Full access只覆盖界面列出的已有软件工具，不连接账户或开启实体／媒体功能。旧待确认动作仍需单独决定。可随时切回Ask first，尚未开始的自动作业会重核该撤回。

发生丢失回执时在对话中选Recover previous action；它使用同一操作编号，不重复写文件，也不会清除另一段未发送文字。权限设置和Stop／Check result不被未知业务写入队列挡住。Task详情的Continue with Alice保留所选事务；手机Back to Alice返回全屏人物主页。完整范围见[权限契约](assistant-permissions.md)。

## Desk vision

For camera and file input, CPU dependencies, verified YOLOX weights and the text-only conversation handoff, see [Desk vision](desk-vision.md).
