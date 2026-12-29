# 软件架构与边界

## 28 December 2026 · A service shared by one owner's devices

A phone, Pi kiosk and desktop can use the same HTTPS service without a desktop relay. The existing app scheduler and data store run on that host. Explicit shared configuration accepts the exact public authority and isolates the payment document. Public automatic access is disabled. Authentication, model calls, supplier access and the final transaction decision are separate. The original loopback installation retains its own data and policy.

Each new eligible test record stores the owner's current privacy epoch. The purchases route requires an owner, current task scope and matching epoch for cross-login reads. Moving an unapproved travel review checks supplier identity, expiry, state, serial and version under the existing service lock. The recipient gets a fresh review context. Acquiring it invalidates a stale sender, while an identical retry from the same recipient can recover the unchanged review. No browser session or transaction authority changes hands. A changed checkout token prompts clients to refresh. Only the service can validate a payment.

The managed browser still runs as a separate approved web task. The on-device link uses only an admitted public HTTPS start address. A query or fragment is reduced to the origin. Provider reports cannot become approved transactions. [Operation and rollback](shared-desk.md) · [Evidence](../../output/qa/2026-12-27-alice-everywhere/verification.md)

## 27 December 2026 · Owner plans

Ordinary text uses the existing official session and function adapter. Live delegates through the current Responses configuration. Both can request a read-only plan. The server binds its short-lived review to the login, conversation, parent task, privacy and memory versions. Only a separate owner action commits the reviewed effects. Calendar reads, rule-based supplier checks and notification delivery stay local to their existing services. No periodic model session is required. [Contract and user flows](personal-plans.md) · [Evidence](../../output/qa/2026-12-27-personal-agent/verification.md).

## 18 November 2026 current official-first boundary

Current voice uses GPT Live with official Responses delegation; new browser tasks use official Agents hosted execution. FYP owns task identity, account/permission binding, UI, local device functions and actual outcome receipts. The older text AgentLoop remains a migration gap and is not extended as a general agent framework. Future time-triggered agent reasoning should use official Agents Automations; mail_sources is bounded metadata synchronization. Current proactive research uses one strict Responses inference on changed canonical evidence with no action tools or AgentLoop. The existing Runtime worker, store, account readers and Notifier own product state. [Proactive contract](proactive-research.md) records freshness, standing read permission, quiet/dedupe controls and real-model acceptance. [Current audit](../../research/2026-11-17-official-capability-audit.md) records retain/replace decisions and modern MCP prerequisites. Older dated diagrams below are historical, not the current default-provider map.

2026-11-02：[OpenAI与Alice本地唤醒](openai-alice-wake.md)已在当前软件分支实现。浏览器PCM先到本机WakeListening，检测到Alice后才启动原VoiceService；OpenAI和Qwen共用规范化响应／工具生命周期，厂商格式独立。下文较早的Qwen与设备工作进程描述保留原范围，不能当成唯一AI选型。生产日／月费用硬限额和真人声学仍未验收。

2026-10-31：[PR5兼容契约](pr5-integration.md)新增持久 Work、选定来源、产物、变化跟踪与显式保存会话。沿用当前任务、作业、权限、事实和真实应用执行器；普通 Omni RAM 会话与 retained-messages 保存会话有独立标识。旧 A1／假记录应用不覆盖当前主线。
2026-10-29维护更新：新增独立PermissionService，网页／App共用对话内操作卡片和权限入口；[权限契约](assistant-permissions.md)。手机UI与数据／环境生命周期已拆分，网页／手机共用会话恢复和日程编辑；选中事务绑定统一AI会话，跨事务重放被拒。当前职责与验证见[维护契约](software-maintenance.md)及[QA](../../output/qa/2026-10-28-maintainable-ai/verification.md)。

> 2026-10-27范围澄清：本文的统一Omni部分描述当前已测Qwen实现，不能读成项目只采用千问。其他AI选型仍待比较；已有Qwen Audio／Gemini适配与未接入的候选分开，未声称自动多模型路由已完成。

<!-- FYP-CONTEXT-20261027 -->
> 2026-10-27 核对：**现行规范／入口**。已按本轮保存状态核对；最新软件、GitHub main 和 Pi 部署分开，Pi软件已恢复、红灯调查暂缓、旧 API 预算关闭。 [新聊天入口](../../START_HERE_NEXT_CHAT.md)。
<!-- /FYP-CONTEXT-20261027 -->

更新：2026-10-28。下文描述本分支软件；GitHub交付和Pi部署分别见[新聊天入口](../../START_HERE_NEXT_CHAT.md)。AliceChan为当前角色；已有Omni基线贯通文字／语音、RAM上下文和批准记忆，确定性草稿／JobService／读回保持，其他模型候选仍开放。Pi软件已恢复，红灯调查暂缓；通用GUI、完整业务归档、人民币硬预算和RIG／清洁模块尚未完成。

2026-10-27：模块划分、数据流、供应商／工具／作业扩展点，以及批准、上限和安静时段在代码中的当前限制，集中在[模块说明](modules.md)。该说明只记录已对照源码的行为。

## 运行单元

```mermaid
flowchart LR
  Web[电脑浏览器] --> API[单进程 FastAPI]
  Phone[iPhone / Keychain] --> API
  Screen[Linux 常亮屏 / Chromium] --> API
  API --> DB[(SQLite)]
  Camera[本地相机工作进程] --> Pose[关键点 / 标定 / 时间窗]
  Pose --> API
  Wake[本地唤醒工作进程] --> Voice[统一 Omni 会话与模态代理]
  Web --> Voice
  Voice <--> Context[登录隔离的 RAM 上下文]
  Voice <--> Provider[选定的 Qwen Omni]
  API --> Legacy[显式配置的旧适配器 / 默认关闭]
  Provider --> Tools[受限工具 / 待确认草稿]
  Tools --> API
  API --> Jobs[持久作业 / 拥有者审批]
  Jobs --> Executor[笔记 / 指定文件夹 / Linux 固定双应用]
  Executor --> Verify[独立文件读回]
  Verify --> DB
  API --> Queue[有时限的命名输出]
  Queue --> Driver[已验证驱动 / 独立停机]
  API --> Avatar[角色状态与独立显示页]
```

现场主机是数据与设备控制中心。浏览器、常亮屏和iPhone共用API，界面布局分开。SQLite负责事件、例外、操作去重、记录、配对、提案与连接配置，另保存事务、进展依据和持久检查。姿态时间窗、输出停机与语音活动同时存在内存中，故必须使用一个API worker。进程重启清理不可靠的时序和未执行动作，不恢复旧的运动队列。

日历版本与工作空间状态定期刷新；语音音频用WebSocket流动。AliceChan 使用按需加载的完整 VRM／MToon、原生骨架／表情及发骨；浏览器输出音量驱动嘴部开合，尚无逐音素识别。独立3D页和常驻层共用呈现实现，完整2D保留为回退。主触摸屏与独立角色页可以先用同一主机；最终是否能驱动特定风扇或光学模块，取决于该设备接口。

## 身份与边界

- 拥有者会话8小时，口令使用Argon2，Cookie为HttpOnly／SameSite Strict，TLS时启用Secure。
- 配对码一次使用；终端需拥有者批准，长期身份可单独撤销。网页用HttpOnly Cookie，iPhone令牌留在Keychain。
- 网页和 iPhone 的文字回复使用同一条 SSE。原生桥可以一次交回整个正文。契约见[助理回复流](assistant-stream.md)。
- 本机工作进程用独立令牌，不借用拥有者口令。相机与输出API只接受该身份。
- 分享令牌与控制身份分开，只能访问服务端投影，不获得写入或设备权限。
- 外部提供商的密钥留在后端。Google令牌使用本机Fernet密钥加密；业务JSON备份不带这些秘密。
- 默认只监听回环，明确配置HTTPS来源后才接受相应Host／Origin；本轮没有对外开放服务。

这是一名拥有者的原型，不是跨家庭／学校／企业多租户权限系统。展示隐藏与授权控制分开：已授权控制屏可以编辑本人内容，常亮屏和公共分享投影隐藏相应字段。

## 坐姿处理

MediaPipe提供头、双肩与双耳的二维关键点。程序用亮度、关键点可见性、人数、距离、时间顺序和标定来源作质量门槛。特征按肩宽与画面宽高比归一化，个人参考／前倾／侧移形成基准；保留“无法判断”。侧向参考使用镜像对照。

持续偏离达到阈值后，形成具体提示；经过复测窗口后，用新的有效观察判定回到参考范围、仍偏离或无法判断。短动作、遮挡、断流、重复旧包和源切换不能累积成持续偏离。确认按钮不被当成恢复证据。活动提醒只使用可靠在桌时长，无人至少30秒才重置；无法判断不算已休息。

这个实现尚未获得真人分类准确率。正面二维关键点、衣着、遮挡、机位和个体差异都会影响可分性。不是脊柱角度、健康评分或情绪诊断。完整机位与标注试验见[evaluation.md](evaluation.md)。

## 助理与语音

工具只允许读取事务／日历／姿态／设备状态和仍有效的拥有者记忆、准备事务进展／日历／记忆或命名输出草稿、准备／查询／取消受限电脑作业、请求软件停止。创建／修改／删除、记忆写入、文件夹路径与设备预设的确认接口不提供给模型。草稿5分钟过期；日历和记忆动作检查版本，内部操作ID使保存回执丢失后仍可重复确认而不重复创建。停止输出绕过前端的一般待保存队列。电脑作业仍是同一个队列：专用笔记目录，或拥有者事先指定的一个真实文件夹，或单独启用的 Linux Mousepad→Chromium 固定流程。发给托管模型的选择见 `desk/context.py`：活动记忆、事务和近七日日历；删除、到期和已停用的记忆、密钥、文件夹路径和相机帧不进入该包。相同文字只保留一条。填充词、同一姓名和同一偏好主题的核对仍由拥有者经既有草稿确认后停用，说明写在建议里。未删除的事实进入业务 JSON 备份；忘掉一条会清掉本机回复缓存里的原文并结束当前语音会话。契约见[记忆](memory.md)和[电脑作业](computer-jobs.md)。早晨简报和可选晚间检查使用同一份安静时段偏好，跟进写明触发原因，见[事务](task-tracking.md)。

Qwen Omni、Qwen Audio与Gemini协议由不同适配器转换。Omni按响应关联函数、等待生成结束并批量回传，取消响应的旧结果不送失效call_id；显式私有文件加载Key。拥有者主动图片／屏幕分享先经浏览器选择、JPEG缩放／编码和后端会话／速率检查；停止后不传未来帧，已发内容仍在提供商会话中。图片不进应用数据库，固定姿态相机保持独立。

输入16kHz PCM16，输出24kHz，队列受限；插话清空播放并取消未确认草稿。会话有单实例、短期票据、空闲和总时长限制；记录时长、图像帧计数和提供商用量字段，不落盘原始音频、图像或转写。主动开始／唤醒后的语音及所请求的日历上下文会经过所配置提供商；Omni 配置下拥有者输入框直接走同一实时模型，纯文字不创建 AudioContext 或申请麦克风；未配置时保留明确的本地规则。未配置Omni时可显式选择HTTP文字服务或离线规则；HTTP走有界AgentLoop／SSE，Omni仍不自动调用第二个模型。

同一上下文最多 40 条／32,000 字符，登录隔离、闲置 30 分钟失效、服务器重启清空；长期事实经本人批准后持久保存。记忆修订结束旧连接并清重放缓存，不承诺提供商删除。5 秒等待提示／10 秒截止不随工具回合延长；新连接最多 5 秒 PCM 缓冲。缺本轮成功工具依据的日历答案不转发，在原期限内最多补查一次；图片问答以本人分享的画面为依据。[统一契约](omni-conversation.md)。

完整链和最终采样 (local historical material: `output/qa/2026-10-23-ai-acceptance/resumed/verification.md`; not included in this checkpoint)区分真实提供商、合成输入、实际播放时钟和真人声学：日历／记忆全链、变化图片、600 秒生命周期与 40 条有效短查询计时已经验证；真人自然度／AEC、首个有用词、完整账单与 Pi 仍独立待验。学校 DGX 资源没有访问，商业实时 API 不被称为同款开源权重。

## 输出与提醒

输出只允许灯光／机械臂等命名预设。命令5秒有效，领取后不重复执行；停止取消未完成队列，重启过期队列。驱动可报告失败或完成，回放只能报告模拟。没有编码器时，驱动完成不等于实际机械位置达标。

2026-10-05的[RIG-Arm评估](../../research/2026-10-05-rig-arm/secondary-development-review.md)提出“本组核心 → 受限RIG适配器 → 现成ESP32／总线舵机”的候选路线，尚未实现。当前PCA9685驱动不能直接控制SCS009总线；厂商工具的接受回执不能冒充动作完成。选定后需匹配固件、预设、取消／失联、命令去重和关节反馈，固定姿态相机与独立常亮屏仍由主机负责。更换原机文字LLM与接入Qwen／Gemini实时音频是不同工作，后者需网关或固件协议适配。

屏内提醒、桌面提示音、iPhone本地通知和默认关闭的浏览器Web Push分开。Web Push需明确配置并订阅，实际交付未由单元测试证明。桌面提示音一次领取，遵守安静时段；失败不会重复响。手机只缓存未来七天最多64条，远端离线修改不会自动推送。Widget缓存过期后提示刷新。通知权限由使用者操作，OS交付与刷新时机仍须真机验证。

## 数据交换

ICS导入明确展开所选日期内的发生项为单次副本，检查大小、规则、日期、UID和匹配版本；不静默假装完整双向同步。Google使用只读OAuth与预览应用，不改远端数据。忙闲分享合并区间，不泄露标题或事件数量；可展示详情分享也不包含私人字段。

JSON恢复校验内容完整性、完整作业意图及实际目录指纹，合并缺少的事项／事实／人格／作业记录；已有记录保留。备份最终应用及缓存回执都要求当前拥有者身份，恢复作业不带批准／运行令牌。原始SQLite备份与用户可导出的业务备份不同：前者可能含本机认证资料，应保存在受限运行目录中。

## 主动事务层

见[完整契约](task-tracking.md)及[主动分析](proactive-research.md)。一秒确定性规则保留；旧30秒task_advice推理工作进程已退役，改由15秒initiative检查当前来源变化。成功分析过的相同来源不会重复调用模型；正常模式每日最多8次、低频最多3次分析，且需要后台模型配置启用。模型无动作工具，提醒有来源校验与去重。旧普通文字三步循环仍是迁移缺口。完成标注单次用户确认或owner_policy持续授权，不由传感器、文件成功或到期时间推断。

Tasks使用两秒轮询、页面可见时即时读取，选中事务的历史按任务版本和跟进ID刷新。UI区分读取断连与写入结果未知，表单及父面板共享未保存／忙碌退出保护，并发修改可保留草稿、加载当前版本后重新编辑。常亮投影与控制界面分开；私人缓存随断连隐藏。

业务备份增加每件事务最近20条进展；恢复只创建缺失事务且默认暂停，现有进展保留。源代码中的模型协议与测试模拟不等于真实API效果或目标Pi性能。

## 持久作业与非阻塞语音（2026-10-06）

层级保持模块化单体：路由负责身份／输入；`JobService`负责授权意图、版本、状态、调度与恢复；`ComputerExecutor`负责具体受限动作；`VerificationReceipt`负责可核对的独立结果。`task_id`仍指向原事务，作业完成不修改事务完成状态。相机、姿态复测和实体输出边界保持。

两个文件适配器在应用运行目录下的`computer-notes/`或拥有者指定的一个真实文件夹创建由随机作业ID命名的新文件；模型不能提交路径，无 shell、URL、任意 GUI、覆盖或删除接口。新建文件使用独占／不跟随链接，写入后独立读回并核对字节数、SHA256、适配器身份、范围和文件名。未知写入不会重试，只有只读对账。未经批准不写文件；批准绑定完整意图哈希和版本，并在调度前再次检查关联事务版本。

第三个 Linux 适配器只启动新的 Mousepad 与 Chromium 进程：编辑器经 AT-SPI 保存，浏览器独立读取固定本地文档，再比对文件 SHA。模型不能提供路径、URL、JS 或键鼠命令；35 秒辅助进程期限、取消和未知写入保留。ARM64 容器实跑通过，Pi Wayland 尚未验证。

作业状态为review、queued、running、verifying、succeeded、failed、cancel_requested、cancelled、expired、unknown。待批准5分钟、批准后执行期限60秒。已启动作业在重启后转unknown，旧运行令牌失效；未启动且未到期的已批准队列可继续。取消不能撤销已经写成的文件，迟到且完整的真实回执可如实显示成功。执行器抛出错误前是否已经发生写入由接口契约区分；任何写后核验异常保持unknown。

语音接收、工具执行和结果回传分开。普通工具最多2个并发、8个未完成；最多保留32个普通调用及一个Stop保留槽，结果队列64条。重复ID不同参数拒绝；打断立即设置取消标记，迟到未批准草稿被取消，客户端发送阻塞期间再次检查状态。提供商发送按批串行，已取消调用不会再次发起Qwen生成。已经由拥有者批准的作业不因语音断开而偷偷取消。原600秒／45秒会话限制保留，未新增自动收费重连。

下述历史四循环设计后来扩展为[模块说明](modules.md)所列工作进程；现有规则、天气、主动分析及作业对普通异常保留错误状态并继续检查；`/api/workspace`返回workers状态。此方案仍要求单个API进程；不是分布式租约系统、任意GUI沙箱或硬实时线程终止保证。更换GUI适配器前必须另行建立OS隔离、权限、云传输范围和执行器强制停止能力。

2026-10-09整合审查修复：工具调用ID的拒绝回复不代表原调用结果已送达。送达标记必须对应同一个Invocation保存的实际结果对象；重复ID带不同参数或无效参数时，断连仍会取消原调用及其迟到草稿。[本地整合证据](../../output/qa/2026-10-09-dot-integration/verification.md)补充两种先失败后通过的回归及实际浏览器验证。

[运行与状态说明](computer-jobs.md)／[审查与剩余清单](../../planning/2026-10-06/software-architecture-audit.md)／[实际核验](../../output/qa/software-completion-2026-10-06/verification.md)。

## 当前界面与角色呈现（2026-10-27）

AssistantPanel uses one composer and a focused voice view; file activity/help are secondary, while existing proposals/JobService and draft guards remain authoritative. Ephemeral conversation entries are not persistent memory. PageCompanion mounts on authenticated Web/DeviceApp, reusing placement/scale preferences and a lazy complete VRM/MToon renderer for AliceChan; [asset/motion/voice limits](avatar.md) and [resident behaviour](page-companion.md) are explicit. Speaker RMS sends only level/time on the same-origin presentation bridge. No provider, model approval or physical output boundary changes.

## 2026-10-28 整合后的身份与会话

共享 WorkspaceProvider 在服务器 principal 类型／ID 改变时重建子树并清掉旧待确认请求，防止拥有者 Cookie 到期后成功回退到配对身份仍显示旧聊天／诊断。普通本地预览续期不改变这个身份边界，保留未发送输入。流式 EOF 不能当完成，恢复只使用原操作 id。

`turns.py`是现有RAM会话的预算视图，不建SQL转写表。读工具不持久缓存旧结果；副作用回执仍幂等，删除记忆不会因清掉操作键而重新执行。具体修复、测试和远端状态见[整合QA](../../output/qa/2026-10-28-grok-review-merge/verification.md)。

## 2026-10-29 持续授权边界

PermissionService保存拥有者版本化偏好并签发当前请求的内部grant；TextAssistant／ToolDispatcher复用原提案服务，JobService继续负责意图与执行前检查。没有新增模型权限工具、会话存储或作业队列。物理输出、账号连接、路径配置和媒体授权仍独立。模式撤回与业务写入恢复不共享前端阻塞队列。自动任务／记忆／作业结果记录owner_policy及策略版本，详见[当前契约](assistant-permissions.md)。

## 2026-10-30 受限应用操作与阶段证据

新增 `ApplicationJobInput` 和 `ApplicationExecutor`，与原笔记／文件夹／固定桌面动作并列登记到原 JobService。模型仅可准备显式单元格／文档块／PDF／本地文字意图；来源、依赖文件、任务、权限和范围版本在准备／执行／发布时核对。实际 UNO／CDP 在仅挂载输入与产物的隔离 Linux 中运行，无任意路径／URL／脚本入口。

`staging` 中保存并重开核验后，原子发布一个活动文件并保留不可变下载版本。失去回执或进程重启后保持 unknown，只读回原文件恢复回执；文件阶段由既有作业投影，不新增队列或任务表。浏览器报价、Calc 公式、Writer／PDF和日历的受控脚本已实跑，语音自主规划及正常 OpenAI 会话接入仍待。[执行与恢复契约](application-execution.md)／[实际证据](../../output/qa/2026-10-30-application-execution/verification.md)。
