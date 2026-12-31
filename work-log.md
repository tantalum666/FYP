# Group 2 Work Log

Updated 29 December 2026. See the [handoff](handoff.md) for the current state. Pre-pivot Senplate entries are preserved in [the archive](archive/senplate/work-log.md).

## 2026-09-25 智能工作台／AI电子日历转向研究

- **目标：**执行用户推翻 Senplate 并研究组员新想法的指令；用户补充适用家庭或办公室桌面，并明确 Chrome 中已打开指定 OpenAI 视频。
- **开工阅读：**按 AGENTS 完整盘点和读取86份项目自有 Markdown、7847行、69批；批次截断处逐项补读，记录显示阅读期间无文件变化。[阅读记录](output/qa/new-concept-2026-09-25/reading-record.json)。两份组员原文件只读提取；DOCX两页结构与页面渲染核对，渲染环境缺中文字体，故正文判断依据结构提取。原件SHA-256、旧Proposal哈希留在本轮QA。
- **公开研究：**核对 Echo Show 存在感知、Skylight Calendar、Microsoft Viva、Upright GO 2、Razer AVA、Pi官方规格、Google日历API、OpenAI GPT-Live官方技术／价格、微软提醒时机研究、OSHA／NIOSH，以及情绪推断与AI情感使用研究。Chrome 实际播放指定约55秒X视频，查看0:06、0:16、0:21、0:30、0:39、0:51画面／可见字幕，再与OpenAI官方完整技术文章交叉。未声称观看所有音轨或复现视频装置。
- **研究结论：**电子日历、存在感知、姿态反馈和语音角色已存在；“更有硬件／功能”本身不是差异。首选可测命题是基于日程紧迫度、在桌状态和用户专注设置减少不合时宜提醒，同时守住重要事件的及时性；用用户确认构成闭环。情感障碍治疗和自动情绪诊断不在可承诺范围；LCD角色可做，反射影像和小云台仅作可选实验。GPT-Live语音按需开启，官方按活跃会话秒数收费，后端另计。
- **交付：**[新方向完整分析](research/2026-09-25-desk-companion/feasibility-review.md)，含竞品矩阵、四种定位、商业假设、硬件与语音架构、验证、六个月分工和英文Proposal表述。重写[product.md](product.md)，将旧全文保留在[product-senplate-historical.md](archive/senplate/product-senplate-historical.md)；README、brand、旧软件总规范、商业计划、RFQ入口与旧Proposal规范标历史，更新decision-log与handoff。
- **未完成：**团队与Marco尚未选定具体新题、新硬件清单和用户试点；新英文Proposal DOCX／PDF尚未制作或提交。没有新代码、采购、语音API调用、实物精度测试、真人访谈、外部消息、签名或Moodle上传。旧学校文件与软件保持原样，不把历史验证移植为新项目成绩。
- **收尾验证：**[QA核对](output/qa/new-concept-2026-09-25/closeout-validation.json)检查新旧规范及修改文件中的本地链接、两份组员原件和旧Proposal双格式哈希、Senplate旧product逐字内容归档；文档任务没有运行软件或硬件测试，也没有新DOCX／PDF可供渲染。

### 同日补充：语音模型与成本重新选型

- **目标：**回答用户对GPT-Live按时间计费的成本担忧，比较可替换的实时、分段和本地方案，以及自训是否值得。
- **范围与阅读：**沿用同一新方向研究的[全库阅读记录](output/qa/new-concept-2026-09-25/reading-record.json)，本次补读AGENTS、product、handoff、当前报告、最新决定及要改文件；官方新资料实际打开核对。没有重做旧食物项目测试。
- **证据：**OpenAI官方语音架构、价格、Realtime每音频token计量与Mini能力边界；Google Gemini3.8 Live价格／重复上下文费与地区；阿里云Model Studio香港区域及Qwen3.8 Flash香港文字单价、Qwen3.8 Omni Flash香港音频输入→文本能力；Azure Speech East Asia基础语音服务；whisper.cpp、llama.cpp、Piper及Qwen3-ASR／TTS开源资料。记录两家直连Developer API未列香港的限制；阿里云香港实时语音价未核清，不移植新加坡价。成本算例分新音频、会话历史、文本和TTS。
- **交付与建议：**[语音成本专项](research/2026-09-25-desk-companion/voice-model-cost-review.md)与总体报告、product、handoff、decision-log同步。先用可替换的按键说话链／本地ASR、受控日历工具及本地TTS验证；动态文字模型可用香港区域服务，真人式双工会话作为选测。不要从零训练语音大模型；若需学术模型贡献，收集允许使用的反馈来验证轻量提醒时机模型。
- **未完成：**没有建立/试用任何API账号、支付、下载模型、用Pi跑语音、收集录音或产生实测月费；新学校Proposal还未改稿。

### 同日补充：免按键实时语音与设备控制再次比选

- **目标与用户条件：**不以地区或按键说话筛选；对比能免按键实时交互、打断及调用设备工具的主流型号，给出性价比首测候选。
- **开工衔接：**沿用[新方向86份Markdown全读记录](output/qa/new-concept-2026-09-25/reading-record.json)，补读AGENTS、product、handoff、前次语音专项、最新决定／工作记录；新报告写完后再逐段读回。旧食品方案没有重新启动。
- **新核官方来源：**Qwen3.8 Omni Flash Realtime型号、价表、计量和会话限制；OpenAI Realtime 2.1／Mini与GPT-Live计费；Gemini3.8 Live监听与历史计费；Amazon Nova2 Sonic、Grok Voice、Hume EVI、ElevenAgents、Deepgram Voice Agent、Azure Voice Live及豆包端到端／RTC的工具与价格可比性。把MiniMax TTS与文字模型区分于完整语音代理。只以有公开证据的方案纳入，不声称穷尽世界所有型号。
- **交付：**[同口径比选与实验方案](research/2026-09-25-desk-companion/realtime-voice-model-comparison.md)；Qwen3.8新加坡价在仅新增音频的5＋5分钟／天算例约US$0.27／月，8小时输入＋10分钟输出／天约US$6.05／月。多轮历史、文字、重试等额外费用另计；没有实际账单或任务成功率数据。首测Qwen，用OpenAI Realtime Mini与Gemini3.8 Live对照。受限工具由Pi执行，模型不得直接执行任意GPIO／shell。同步product、上一版语音研究的取代提示、decision-log与handoff。
- **验证与剩余：**[QA记录](output/qa/realtime-voice-comparison-2026-09-25/validation.json)检查算式、当前规范链接和文件存在性。未使用语音API、连接硬件、训练、采购、发送外部消息或重做学校Proposal；正式题目、供应商和硬件组合仍待组员／Marco核定，新英文Proposal双格式仍需制作与逐页审阅。

### 同日补充：用户确定语音候选顺序

- **用户决定：**在免按键唤醒词交互前提下，依次优先考虑Qwen、Gemini、Realtime、Live；保留前轮语境下Realtime＝OpenAI GPT-Realtime-2.1 Mini、Live＝GPT-Live 1的暂定映射。
- **落实：**更新[当前规范](product.md)、[交接](handoff.md)、[实时语音比选](research/2026-09-25-desk-companion/realtime-voice-model-comparison.md)和decision-log，使顺序与用户最新选择一致；四款不是同时集成的交付承诺，供应商尚未最终锁定。
- **验证／剩余：**[本次QA](output/qa/voice-priority-2026-09-25/validation.json)检查术语、文件及内部链接。没有新API或硬件测试，也没有学校新Proposal双格式；下一步仍是制作新题目的英文Proposal审阅稿并逐页核对。

### 同日补充：新题目中文版 Proposal 审阅稿

- **用户目标：**先看新方向的中文完整 Proposal，再讨论英文正式稿。以学校原指南和一页 Proposal Guidelines 为结构依据，不复用 Senplate 旧正文。
- **资料与研究：**沿用本轮[86份项目Markdown全读记录](output/qa/new-concept-2026-09-25/reading-record.json)及其后语音补读；本次聚焦读AGENTS、product、handoff、最新决定、新方向研究、学校指南扫描页和范例、课程结构化组员资料。重新核对微软提醒时机研究、Echo占用例程、Skylight、Razer AVA、Pi5、Qwen官方型号和Google Calendar开发文档。学校指南第5页列初期报告要素，第12页列A4／12pt／页边距／参考资料规范；一页 Proposal Guidelines 列七项必需栏目。
- **交付：**[中文版正文源](planning/2026-09-25/desk-companion-proposal-zh-review.md)、[12页可编辑Word](<output/docx/Group 2_DeskCompanion_ProjectProposal_ZH_Review.docx>)及[可重建脚本](scripts/build_desk_companion_proposal_zh_20260925.py)。核心问题为在不遗漏关键日程前提下减少不合时宜的桌面提醒；一台树莓派候选原型、本地唤醒词、Qwen第一候选、受限工具控制、明确失败降级；三人40／30／30新角色，六个月拟议阶段。未将情感障碍治疗、全息或六轴臂列为必做。
- **渲染与修复：**首轮LibreOffice渲染缺中文；从官方Noto CJK仓库取得OFL字体，仅置于任务QA并以本地fontconfig渲染；修复Title继承蓝色边框、封面摘要溢出、参考资料与意见页分页。最终render-05为12页，逐页视觉检查与上一轮像素比较无缺字、截断、表格重叠。a11y高0／中0／低7，低级项均为可追溯来源的原始URL显示。[本轮QA](output/qa/new-proposal-zh-2026-09-25/validation.json)。
- **剩余：**中文稿待用户／团队审阅；Marco尚未正式批准该具体题目。没有硬件、语音API、用户访谈或真实效果实测；英文提交版DOCX／PDF尚未生成、签署或上传。

### 同日补充：根据用户反馈重写中文Proposal第二版

- **用户纠正：**坐姿必须持续监测、作判断并给反馈；机械臂大概率加入；“提醒时机／可检验的桌面工作流程”表述太抽象；重新看组员材料，若学校没要求调查访问就删掉。第一版保留为历史而非覆盖。
- **材料与要求：**重读组员DOCX全部段落和智能屏／电子墨水竞品Markdown全文，核对学校一页Proposal Guidelines七项，无访谈、问卷或调查访问要求；新核Google MediaPipe Pose Landmarker实时模式、Raspberry Pi Camera Module3、OSHA工作站姿态及UPRIGHT现有姿态设备。原组员文档的“防脊椎损伤”“姿态得分／专注度／工作质量”不作为已验证能力。
- **改稿：**[第二版中文正文](planning/2026-09-25/desk-companion-proposal-zh-review-v2.md)与[可编辑14页Word](<output/docx/Group 2_DeskCompanion_ProjectProposal_ZH_Review_v2.docx>)。主问题改为固定机位的持续可见姿态偏离判断、屏幕／语音／计划中小型机械臂提示与复测；电子日历保留多类日程、私人／公开、冲突、TimeTable和每日记录；明确预训练视觉关键点只是输入，个人标定、时间窗、遮挡拒判和对照实验由本组实现。机械臂拟2–3自由度轻载非接触提示，最终型号／安全尚待台架。删除访谈人数和调查里程碑。
- **验证：**[本次QA](output/qa/new-proposal-zh-v2-2026-09-25/validation.json)记录学校七项、术语、来源与组员资料核对；最终render-02逐页检查14页，中文字体完整、表格跨页重复表头，参考资料与意见页分开；a11y高0／中0，低9项为原始来源URL显示。未运行姿态模型、接摄像头、驱动机械臂、调用语音API或收集真人数据；新英文双格式及导师批准／提交仍未发生。

## 2026-09-26 Razer AVA 式实体形态可行性

- **目标：**回答用户希望把桌面设备做得像Razer AVA、实现会否过于复杂；保留坐姿监测必做和机械臂计划。
- **官方核对：**Razer现行官网与官方结构图确认圆柱罩、5.5英寸“3D hologram”角色、双远场麦克风、HD相机、灯环、底座扬声器、USB-C供电／数据；FAQ说需直连Windows电脑，图中没有机械臂。官方没有公开光学堆栈或Pi独立运行规格；查看官方两张产品图片，未观看完整宣传视频。对照Adafruit Pepper's Ghost对亮度／双影／视角的说明和Looking Glass Go的6英寸光场屏／Mac Apple Silicon条件。
- **分析交付：**[AVA式外观可行性专项](research/2026-09-26-desk-companion/razer-ava-like-feasibility.md)分圆柱小屏、倾斜反射片和现成光场屏三层。建议先做圆柱小屏＋深色罩＋角色表情／口型及灯环；若要求漂浮感再做反射样机，真实多视角显示需光场屏与Mac主机集成验证。姿态摄像头固定，机械臂从侧底座伸出，单外部电源经内部合适支路供电，不能直接假设Mac单口能带Pi／屏／电机。
- **状态与验证：**只完成公开资料研究与工作区规范同步；[QA记录](output/qa/ava-form-factor-2026-09-26/validation.json)核对本地链接和修改文件。未购买、搭建光学原型、实测画面、运行Pi负载或驱动机械臂。中文第二版原稿与Word保持，英文正式提交稿仍未制作／签署／上传。

### 同日补充：AVA式圆柱小屏路线实施草案

- **目标：**把用户所问“第一种怎么做”落到模块、连接、外壳、软件状态、供电和逐步验收，不把推荐候选当实测采购单。
- **官方复核：**Pi5双HDMI／双MIPI与5V／5A、USB外设预算；Waveshare 5.5英寸HDMI AMOLED竖屏及Pi兼容说明；Seeed ReSpeaker XVF3800四麦、AEC、LED环、实体静音、USB／3.5mm输出；Adafruit伺服独立供电；openWakeWord现成框架。当前Pi5操作系统与具体屏幕版本、中文自定唤醒词仍需真实验证。
- **交付：**[A路线详细草案](planning/2026-09-26/ava-cylinder-route-a.md)提出上盖麦阵列／相机、深色外罩与后置AMOLED、底座Pi／扬声器／侧边2–3DOF轻载机械臂；姿态相机可在筒顶和显示器边缘换位。软件拆分本地姿态、角色日历UI、唤醒/Qwen会话、白名单工具与预设臂位。四道早期门槛是光学可见性、相机姿态视野、Pi并行负载／AEC、机械包络与电源。角色和TimeTable在同一小屏切换，不同时塞满。
- **边界／验证：**[本次QA](output/qa/ava-cylinder-route-a-2026-09-26/validation.json)检查当前规范与链接；未生成新DOCX、采购、搭台、测帧率、发语音API或驱动机械臂。中文Proposal第二版保持，英文正式双格式仍未制作／签署／提交。

### 同日补充：AVA光学机制与淘宝风扇／无风扇盒辨别

- **目标：**回应用户纠正“AVA不一定是直接塞屏幕”，解释所附全息风扇和有斜透明片的非风扇盒如何成像，修正本组原先A路线的优先级。
- **已完成：**重新查看IMG_0297的旋转臂图及IMG_0294红盒侧放图的斜片；核Razer官方产品页及新闻稿（5.5英寸display，但无内部光路）、Adafruit Pepper’s Ghost实作（玻璃反射、45°与亚克力双影）、旋转LED风扇公开专利、Looking Glass Go官方光场规格。记录哪些是截图可见、哪些是光学推断、哪些仍未知。[光学辨别报告](research/2026-09-26-desk-companion/ava-optics-fan-vs-reflection.md)。
- **规范修正：**将[形态复核](research/2026-09-26-desk-companion/razer-ava-like-feasibility.md)、[A路线后备草案](planning/2026-09-26/ava-cylinder-route-a.md)、[当前产品规范](product.md)、[交接](handoff.md)和decision-log统一成“先做隐藏屏＋斜反射片的便宜光学台架；直接屏作后备／对照；不宣称AVA内部结构已知”。
- **验证与剩余：**检查本轮文件及内部链接，证据见[本次QA](output/qa/ava-optics-2026-09-26/validation.json)。未购买、联系卖家、拆机、搭建或测试设备；无法从截图认证卖家的屏幕位置和AVA结构。英文Proposal仍需双格式制作并逐页检查；旧中文稿保留。

### 同日补充：全息风扇成熟度再判断

- **目标：**回答用户全息风扇是否成熟，纠正可能过早排除成熟显示模块的工程建议。
- **公开核对：**HYPERVSN官网与知识库的四叶商业设备、HDMI／RTSP、保护罩、停机和M/L噪声；HDFocus 18cm带罩款、Giwox 20cm款、Fursol 18cm款的内容格式与更新方式。证据表明成熟的是预制内容播放和较大商业系统，具体小款的低延迟实时视频输入尚未证实。没有使用淘宝截图价格作采购价或把大机指标外推到小机。
- **交付与修正：**新增[成熟度专项](research/2026-09-26-desk-companion/hologram-fan-maturity.md)，更新[光学辨别](research/2026-09-26-desk-companion/ava-optics-fan-vs-reflection.md)、[形态复核](research/2026-09-26-desk-companion/razer-ava-like-feasibility.md)、product、handoff及decision-log。当前把带罩小风扇纳入与反射像的并列候选；用户未做最终选型。
- **验证与剩余：**[本次QA](output/qa/hologram-fan-maturity-2026-09-26/validation.json)记录阅读范围、来源与内部链接核对。未联系卖家、购买、获取样品、测试噪声／延迟／安全；英文Proposal双格式仍待制作。

### 同日补充：风扇预置视频与即时反馈输入方式

- **目标：**回答小风扇是否只能预置视频、及时反馈是否必须HDMI。
- **证据：**复核HYPERVSN官方Player／HDMI／RTSP模式、HDFocus 18cm文件／App更新和其100–180cm HDMI系列；另见公开厂商手册中App选现有文件的操作。仅确认**相关型号**公开能力，不把人工App动作当开放API。
- **落实：**在[成熟度专项](research/2026-09-26-desk-companion/hologram-fan-maturity.md)加入“预制内容可由实时事件触发，但需Pi可调用切换接口；动态逐帧内容可经HDMI或其他实时渠道”的分层说明；同步product、handoff和decision-log。自动控制、延迟、语音同步均未实测；[本次QA](output/qa/hologram-fan-feedback-2026-09-26/validation.json)。

## 2026-09-28 Group 2团队日志与新桌面Proposal复核

- **目标及澄清：**填写学校双周日志并再检查Proposal。用户确认9月14至27日周期，最新转述老师每组一份；此前个人提交推断已撤回，最终由Yuan代表Group 2，备注列三位成员。
- **开工：**全量读取96份项目Markdown共8742行、43批，截断批次均补读至EOF；记录[阅读清单](output/qa/logsheet-proposal-2026-09-28/reading-record.json)。重核学校日志DOCX、Proposal Guidelines、Guide扫描页和组员身份，Chrome只读课程／作业页获得真实截止及学期节点。
- **文档：**[一页团队日志DOCX](<output/submission/2026-09-28/AY26_Logsheet_Group 2_YuanYuchen_250342840.docx>)／[PDF](<output/submission/2026-09-28/AY26_Logsheet_Group 2_YuanYuchen_250342840.pdf>)完成四块内容；[12页中文v3](<output/docx/Group 2_DeskCompanion_ProjectProposal_ZH_Review_v3.docx>)及[11页英文DOCX](<output/submission/2026-09-28/AY26_ProjectProposal_Group 2.docx>)／[PDF](<output/submission/2026-09-28/AY26_ProjectProposal_Group 2.pdf>)加入相机边界、显示接口、拟议指标、实际学校计划和AI辅助记录。详见[复核说明](planning/2026-09-28/logsheet-and-proposal-review.md)。
- **验证：**日志最终log-render-05为1页；英文proposal-en-render-04为11页；中文proposal-zh-render-05为12页。逐页视觉检查，中文2至4页与已检查render04像素完全一致；所有身份、日期、七项内容、表格和页码核对。学校日志原件SHA256保持9cdca9493e9fabd6a0e671ea6d226f38419d437e7ac0269acc3d8c73500bacb7，成品仅word/document.xml变化。两份proposal的a11y高0／中0，低11为公开来源URL标签。使用打包运行时及局部fontconfig，未安装全局字体。
- **流程同步：**更新product、handoff、README、decision-log、本条work-log和聚焦复核；本轮[QA](output/qa/logsheet-proposal-2026-09-28/validation.json)保存结构、产物、阅读与链接核对。旧提案与学校原件保留，未重跑旧软件测试，也没有新硬件/API测试、采购、外部联系、签名或Moodle提交。
- **剩余：**团队／Marco审阅和学校提交；后续才验证相机、显示、Pi负载及机械臂。日志截止9月28日17:00，Proposal截止9月29日23:59；期限来自本轮页面，不等于已提交。

## 2026-09-28 新桌面助理软件与跨端讨论

- **目标与补充：**梳理软件平台、功能与显示。用户明确手机／电脑控制及设备触摸偏好，角色／日历布局未定；补问是否需要Linux软件，已解释现成OS＋本地全屏界面＋独立后台。
- **全读：**99份自有Markdown、9198行、71批，所有正文至EOF；初始组合截断后补读2／3、decision-log140–220、13和34批，期间无文件变化。[记录](output/qa/desk-software-scope-2026-09-28/reading-record.json)。另读取组员原DOCX正文，不重做旧软件测试。
- **研究：**官方Pi kiosk和Touch Display 2触控／键盘、Capacitor移动原生容器、Flutter平台／Linux构建、FastAPI WebSocket单进程示例、MediaPipe实时及Pi示例、Qwen工具与VAD、PWA安装前提。没有下载安装或执行厂商代码。
- **交付：**[软件范围V1](planning/2026-09-28/desk-software-scope-v1.md)，三端矩阵、7类页面／面板、显示方案对照、核心图、AI职责、同步／离线规则、三条旅程与6阶段开发计划。建议React／Capacitor＋Python本地核心，Flutter保留；一屏验证／二显示候选并存，外网和Android范围未定。
- **验证与同步：**检查Markdown围栏、表格、内链、成员计划及新旧状态；更新product、handoff、README、decision-log和本条工作日志，[QA](output/qa/desk-software-scope-2026-09-28/validation.json)。本轮未改学校文件、未创建新产品工程或运行应用／硬件测试，无采购、API调用、外部消息、上传或签名。
- **唯一下一步：**细化触摸屏／手机首页与电脑日历布局和状态，按反馈再实现；继续保护坐姿判断与反馈复测为必做，不被外观或跨端数量稀释。

### 同日日志修订：三人工作列在同一份内

- **目标：**按老师进一步要求，把一份组日志改成逐人可辨的工作、发现、待完成及下阶段计划；用户授权直接安排角色归属。
- **阅读：**作为同一日志任务的内容纠正，沿用日志制作全读及其后99文件／9198行全读记录，补读当前入口、变更日志、软件新稿、原日志构建器、身份与模板契约；[补读记录](output/qa/logsheet-members-v2-2026-09-28/reading-record.json)。没有机械重读未变历史。
- **交付：**[三人明细DOCX](<output/submission/2026-09-28/member-breakdown-v2/AY26_Logsheet_Group 2_YuanYuchen_250342840.docx>)／[PDF](<output/submission/2026-09-28/member-breakdown-v2/AY26_Logsheet_Group 2_YuanYuchen_250342840.pdf>)，仍为1页学校横向表。表头三人，正文名字加粗，三个个人行与一行共同工作清楚分开；[脚本](scripts/build_logsheet_member_breakdown_20260928.py)。
- **内容边界：**个人归属按计划职责整理，用户未核实各人原文作者或实作，成品备注保留member-review draft和AI辅助说明；无虚构硬件、语音API或个人独立代码结果。
- **验证：**首轮因姓名／学号强制换行将备注挤到第二页；去除多余换行后render-02为1页，全部实际查看。原节、表格网格、合并、标签与包部件保留，仅word/document.xml改变；6份学校原件／既有交付hash不变。修改入口与内部链接检查见[QA](output/qa/logsheet-members-v2-2026-09-28/validation.json)。
- **剩余：**组员核对本人工作归属；本地修改不等于学校提交。本轮没有改Proposal、软件应用、采购或外部操作。


## 2026-09-28 学校服务器本地语音选型

- **目标：**回应学校可提供服务器的新条件，比较本地语音与第三方API及不同配置；用户确认配置未知、先分档分析。
- **阅读：**100份自有Markdown／9463行完整读取，长批拆段，所有截断区间另补，阅读期间无变化；[阅读记录](output/qa/local-voice-models-2026-09-28/reading-record.json)。未继承旧全读计数冒充本轮阅读。
- **官方研究：**Qwen3-ASR／TTS、Qwen3.5 4B／9B及Qwen3.8 27B模型卡、MiniCPM-o 4.5与官方本地Demo、Step-Audio 2 mini、Qwen3-Omni、CosyVoice3、sherpa-onnx中英唤醒、Silero VAD及vLLM-Omni的TTS／分轮／双工接口；未把公开benchmark、初始化显存或参数量当整机实测。
- **交付：**[服务器与本地语音比较](research/2026-09-28-local-voice/server-deployment-comparison.md)包括具体组件、两条主路线、CPU至多卡分档、API概念、训练／推理区别、设备分工、故障边界和首测计划。建议模块化Qwen为功能主线、MiniCPM-o为自然语音对照，不自动撤销云服务备用顺序。
- **规范：**同步product、handoff、README、软件范围V1和旧云比较入口；追加decision-log。正式学校Proposal／身份文件hash保持，日志未改。新MD内部链接、围栏、语音网络／执行边界和文件存在性核对见[QA](output/qa/local-voice-models-2026-09-28/validation.json)。
- **剩余：**服务器GPU／显存／系统／权限／网络与常驻条件；选型后同任务测试。未登录服务器、下载权重、安装、启动服务、训练、调用收费API或进行真实音频／硬件测试，未联系学校、采购或提交。

### 同日服务器补充：DGX-1／V100兼容性

- 用户初步提供DGX-1／Tesla V100。沿用本任务100文件全读，补读入口、完整比选／软件稿及最新决定；截断尾部补齐，[补读记录](output/qa/dgx-v100-followup-2026-09-28/reading-record.json)。
- 官方核对16／32GB版本、Volta sm_70、CUDA12.x／13差异、PyTorch cu126、vLLM≥7.5和标准FA2支持范围；查Qwen3工具／llama.cpp、TTS FP16选项及Qwen3.5 PyTorch回退。官方DGX规格正文直达失败，只用其官方索引，不伪称实机确认。
- 追加[比选第8节](research/2026-09-28-local-voice/server-deployment-comparison.md)，给1／2张16GB、1张32GB及多卡布局、受限工具／音频边界和只读检查命令。首测文字基线改Qwen3-8B以减少兼容变量，3.5／MiniCPM仍待比较。
- 同步product、handoff、README与软件范围，保留正式Proposal／身份。验证内链、围栏及保护文件hash，[QA](output/qa/dgx-v100-followup-2026-09-28/validation.json)。一次Python更新因输入编码在执行前失败，改用补丁完成，未修改学校文件。没有服务器登录、命令执行、安装、权重下载、GPU／真实语音测试、驱动修改、外部联系或学校提交。

### 同日自然语音偏好：Qwen实时与本地模型的区别

- 用户进一步强调自然交谈；沿用本任务全读和V100补读，读当前入口、完整服务器比选、最新决定／日志及要改区段，[本次阅读记录](output/qa/qwen-natural-voice-2026-09-28/reading-record.json)。
- 官方核对Qwen3.8 Omni型号／声音／语义VAD／工具，新增Qwen-Audio-3.1-Realtime-Plus的smart_turn、语音表现力、工具与价目；技术报告只读摘要，未复现或移植其结果。公开Qwen组织元数据查询返回7项omni、4项audio，未见两款同名开放权重；网页列表读取失败没有被当成零结果。
- [比选新增第9节](research/2026-09-28-local-voice/server-deployment-comparison.md)给出体验优先建议及N01–N08用例；本地8B分段链留作基线，首个体验验证建议3.1 Plus与3.8 Omni对照，非已定收费方案。补清模型原生双工与服务端轮次／打断适配的区别。
- 同步product、handoff、README、软件范围及历史云比较入口，追加决定；[QA](output/qa/qwen-natural-voice-2026-09-28/validation.json)检查链接、围栏、公开元数据和学校文件hash。未试听音频、用API、开通账户、支付、下载权重、连服务器、测试硬件或上传学校文件。

## 2026-09-29 自然语音与工具调用全面复核

- **目标：**补全候选覆盖；不按本地／API筛选；核对第三方真人自然度和工具任务证据，修正此前Qwen聚焦推荐。
- **阅读：**沿用同一语音选型任务100文件全读，重新盘点得到101份自有Markdown／9735行（修改前），补读入口、当前服务器稿、软件范围、历史云比较与最新决定／工作记录。未把新指纹当新全库阅读；[本轮阅读记录](output/qa/voice-ai-broad-review-2026-09-29/reading-record.json)。
- **研究：**官方型号／能力、Qwen3.1和StepAudio3论文相关章节；AA总表／Arena／方法、Jarvis v0.5浏览器可见结果／方法／公开转写，另核Scale旧版测评和FDB-v3适用边界。补入StepAudio3、Seeduplex／SeedRealtime、Grok2.0及开放／组合候选；未把介绍文章当独立复现。
- **交付：**[自然语音与工具复核](research/2026-09-29-voice-ai/naturalness-and-tools-review.md)，包含分维度标准、少量有版本的第三方结果、候选取舍、证据缺口和同任务短测计划。建议Gemini／Realtime完整版／Qwen3.1首轮，不是最终供应商决定。
- **规范与验证：**同步product、handoff、README、软件范围，历史云比较及服务器第9节明确取代关系；追加decision-log。检查相对链接、Markdown围栏、成员身份和6份保护文件hash；[验证结果](output/qa/voice-ai-broad-review-2026-09-29/validation.json)。没有需要重跑的代码或DOCX渲染变更。
- **剩余与状态：**中文实测、工具状态读回、真实麦克风／回声／延迟和实际费用仍待做。没有试听、API调用、付费、录音、模型下载、服务器访问、硬件测试、采购、外部联系或学校提交。

### 同日价格补充

- 用户要求加入价格后给排名；作为同一选型任务补充，沿用全读及刚完成研究，读入口、当前报告、最新决定／日志并盘点102份Markdown。[阅读记录](output/qa/voice-price-followup-2026-09-29/reading-record.json)。
- 完成[性价比报告](research/2026-09-29-voice-ai/price-and-value-ranking.md)：主线仍建议Gemini，低价Qwen Flash提升；Step官方网页确认Realtime Preview限时免费；核对豆包统一费率但保留3.0映射缺口；修正Grok默认server_vad按会话计量及Gemini连续监听的算例。
- 官方token换算与[条件算例](output/qa/voice-price-followup-2026-09-29/calculations.json)区分新增音频、全段输入、历史重算与真实账单。更新product、handoff、README和研究入口，追加决定；[QA](output/qa/voice-price-followup-2026-09-29/validation.json)核对链接、算术及保护文件。
- 未试听或调用API、开通账户／免费试用、付费、录音、远程登录、实测硬件或改学校文档。最终型号和实际每成功任务费用仍待同条件测试。

## 2026-09-29 电子日历Part 1组员需求归档

- **目标：**整理并保存用户转发的组员功能清单；保留原文、区分主要功能与增强建议，与当前桌面设备方案衔接。
- **开工阅读：**独立盘点并全文读取103份自有Markdown、9992行，44批及入口全文，组合截断区间补齐；阅读期间无源文件变化。压缩后沿用同轮记录继续未读部分，没有重启全库阅读。[阅读记录](output/qa/calendar-part1-2026-09-29/reading-record.json)保存文件、范围、排除项、补读与完成时间。
- **交付：**[原始清单](planning/2026-09-29/calendar-part1-teammate-source.md)保留用户转发正文；[功能整理稿](planning/2026-09-29/calendar-part1-functional-scope.md)按视图、录入、共享、同步、纪念日、提醒及AI组织，列13项主要功能、5项建议、1项未定义备份条目，以及三端分工、待细化问题和未执行的验收例子。
- **细节：**分清批量／周期、私人详情／Busy-Free／分享对象、内部同步／外部同步、提前时间／强度／输出端。原文gmail规范为Google Calendar，CalDAV只保留研究候选；没有新增读邮件需求或未经核实的统一兼容承诺。天气地区、农历重复与闰月、分享机制、同步方向、Widget平台及备份方式留待定义。
- **规范同步：**更新product、软件范围V1、README、handoff、decision-log与本日志；旧“天气／农历／共享／同步一律后续”改为当前需求池逐项排期。没有把整理输入写成全数首版必做，持续坐姿判断、反馈和复测保持。handoff下一步转为日历范围与三端页面流程细化。
- **验证：**逐项核对来源覆盖、功能编号、Markdown结构、当前文件链接、三位成员身份及计划比例，保护原Proposal／日志和身份文件哈希；结果记录于[本轮QA](output/qa/calendar-part1-2026-09-29/validation.json)。一次删除／新增同路径的组合patch被工具拒绝且未生效，随后以完整重写handoff及独立补丁完成；没有把失败尝试当作成功。
- **边界与剩余：**本轮仅Markdown整理，无新Word／PDF，因此不重跑其渲染；未改应用代码、运行模型、进行硬件／API测试、联网研究、采购、外部联系或提交。首版范围与若干交互细节未决定，学校文件未吸收此次新清单，语音及硬件候选未重新选定。

## 2026-09-29至30 桌面软件规划与B1本地日历

- **目标：**按用户要求先细化范围、架构和开发顺序，再开始新桌面软件；视觉采用简洁高级风格。
- **开工：**105份自有Markdown、10220行全文完成，[阅读证据](output/qa/desk-development-batch1-2026-09-29/reading-record.json)含清单、区间、排除和完成时间。压缩后沿用同轮进度、补读入口与修改文件；未将指纹当作阅读。保护107项学校／身份／旧代码文件。
- **规划与视觉：**先保存[开发计划](planning/2026-09-29/software-development-plan.md)，对应完整Part 1；ImageGen制作电脑周历／手机Today参考，[设计依据](design/desk-companion/b1/design-spec.md)记录色彩、字体、组件、文案和允许差异。参考并非用户逐页批准。
- **实现：**独立[desk-companion](desk-companion/README.md)，React／TypeScript／Vite与FastAPI／SQLite；本地认证、真实日程持久化、日周月、批量、公历重复和单次例外、冲突、隐私展示、屏内提醒、确认／延后、完成、操作记录和英简切换。记录版本与操作ID，断线／超时／500保留同一请求重试。未连接能力明确显示状态。
- **验证：**后端45项通过，Ruff通过，前端类型与生产构建通过；15组真实浏览器检查，包括丢失HTTP200回执后的刷新恢复及替换为500后的去重。1536×1024、390×844、320×740、1024×600均检查；主预览七条示例与QA数据库分开。启动脚本在占用端口时退出，实际重启后数据／会话保持。[完整QA](output/qa/desk-development-batch1-2026-09-29/verification.md)。
- **发现与修复：**日期输入画面与保存旧值不一致改为正确input事件；离线切日期后同版本恢复会重新获取窗口；手机日期改全宽、checkbox不再继承满宽；窄周视图标题明确截断、可打开详情；错误结果未知时不宣称未保存。
- **工具边界：**IAB业务测试成功，但其移动截图缩放异常；使用Chrome复核响应式显示并保留真实截图。Chrome既有扩展发出警告，应用来源日志为空；临时网络拦截与屏幕大小已恢复。没有用图片编辑生成验证截图。
- **文档与保留：**更新product、范围V1、Part 1路由、开发计划、设计依据、README、handoff、decision-log及本日志；新增启动与字体／图标许可说明。原Proposal／日志／旧Senplate代码和身份原样保留。40／30／30继续是计划份额。
- **剩余与下一步：**开始B2真实相机输入、个人标定、持续判断、提示和复测，随后接Pi／iPhone；自然语音、角色、机械及其余日历增强按计划推进。本轮没有采购、项目语音API调用、真实人体采集、供应商消息、Moodle提交或正式批准。

## 2026-09-30 独立常亮设备界面

- **目标：**用户否定B1设备页面沿用手机／网页；重做适合常亮、远观和触摸的专用画面，同时保留共享日历核心。
- **开工：**109份自有MD／10526行全文、63个分块与截断补读，01:11:50+08:00完成；[阅读记录](output/qa/device-ambient-redesign-2026-09-30/reading-record.json)。本轮压缩后精简恢复，沿用已读范围。
- **规划与实现：**先写[设备规范](planning/2026-09-30/device-display-spec.md)与日夜完整ImageGen参考，新增`src/device/`独立入口、常亮画面、触摸面板、主题／时钟／闲置／唤醒状态与共享API日历连接。原手机／网页仍单独使用App。日历为主未被记作用户已确认选择。
- **验证：**7项前端测试与构建通过；1536×1024／1024×600／720×1280及英简检查，实际UI新增跨时区事项、提醒延后确认、隐私隐藏、退出锁定、断网换日期恢复；81秒草稿保留、普通浏览75秒检查已返回；网页／390px手机回归。真实页面已用view_image对照两张原图。结果及有限差异见[QA](output/qa/device-ambient-redesign-2026-09-30/verification.md)。
- **修复：**日期圈被压扁，小屏提醒导致长标题消失／次要内容被截，周历列宽，国外时区保存后导航，以及月份网格额外未查询周。主应用热更新期间旧错误经最终重载消失；未将扩展警告当本项目错误。
- **保护与清理：**112项哈希不变，主演示7条示例保持；独立QA9条记录／1项已确认提醒留作证据。QA服务与标签关闭，断网／尺寸／唤醒测试设置恢复，主8831／5190预览及内置浏览器设备页保留。后端没有修改，不重跑已通过的B1业务套件。
- **文档：**同步product、handoff、软件范围、开发计划、B1设计说明、README，新增设备设计索引与验证；本决定追加decision-log。学校文件未改变或提交。
- **剩余：**Pi实际常亮／背光／触摸键盘与长期身份未验证；姿态／自然语音／角色／机械仍未接入。下一步B2相机观测契约、个人标定、持续判断及复测。

## 2026-10-02至03｜完成无需用户参与的软件工作

**目标：**用户要求持续完成软件类、无需其参与的工作，不按单批停止。先完成111份自有Markdown／10623行／77块阅读并保存范围记录，跨日沿用同轮；备份新工程源码和主库，核对107项旧代码／学校／身份保护文件。

**实际完成：**在独立desk-companion工程加入姿态标定／质量门槛／持续判断／复测／活动与记录、MediaPipe采集、长期配对、iPhone Keychain、受限助理与确认、Qwen／Gemini实时协议、PCM播放与打断、本地双语唤醒、状态角色与黑底镜像、命名输出与PCA9685／GPIO工作进程；完成天气／农历／公众假期／占用／安静时段，ICS、只读分享、备份恢复和Google只读预览连接；加入同源服务、Linux安装／诊断及iPhone WidgetKit／App Intents／缓存本地通知。

**修复与验证：**84项后端和11项前端检查通过；生产构建、Ruff、iOS本地签名构建通过，npm审计0项已报告漏洞。修复模型运行库、官方框架下载、原生桥与安全区／输入缩放、重采样相位、表单回执字段、发生项审阅日期、缓存隐私、输出停止通道与文件下载。浏览器完成草稿保存、三步合成标定、持续前倾／still_deviated／adjusted、配对、导入、匿名分享／撤销和真实备份下载／恢复；iPhone配对、重启进入、跨午夜及App Group写入已观察。Mac空帧／静音模型与404帧合成评价实际运行。

**文件：**[软件README](desk-companion/README.md)、[安装与操作](desk-companion/docs/operator-guide.md)、[架构](desk-companion/docs/architecture.md)、[评价](desk-companion/docs/evaluation.md)、[本轮QA](output/qa/software-completion-2026-10-02/verification.md)。同步product、handoff、decision-log、当前完成计划与常亮规范；旧开发计划标为HISTORICAL，学校双格式和旧食品项目不改。

**保留与运行：**主库仍7条原有sample。主8831／5190启动并留本地预览；QA8832／5191独立，iPhone模拟器使用其测试数据。未提交Git／学校文件、未采购／对外联系、未录真人、未调用付费语音或移动电机。模型／协议／模拟器结果不构成Pi、真实姿态、自然声音或机械准确率。

**剩余：**实际硬件／账号／许可／标签后的集成与测量；下一步为真实闭环联调，详见handoff。三位学生实际贡献仍需成员审查补充，不把本轮AI辅助产物直接归为三人完成。

## 2026-10-03｜Your dot主动事务跟进研究

- **目标与澄清：**回答本组AI能否像新推出的Dot持续跟踪事务；用户已确认所指为Codex／ChatGPT中的Your dot。
- **开工：**116份项目Markdown／10988行、180分块完整读取；补读decision-log 96–268及多场景稿27–34的截断。2026-10-03 02:29:00+08:00完成，期间文件未变，[阅读证据](output/qa/2026-10-03-dot-feasibility/reading-record.json)。生成式SPM README额外纳入，未遗漏项目规范；依赖／缓存及QA自动证据排除。
- **证据：**OpenAI官方Meet dots、Tasks and memory、9月28日至10月2日更新实际获取；核对当前Store、assistant、app生命周期、Runtime、语音和Google连接范围。未把官方产品说明当本组性能或API接入证明。
- **交付：**[主动事务跟进可行性](research/2026-10-03-dot/proactive-task-tracking.md)，包含跨日报告示例、自动化分层、已有／缺少模块、事件与持久调度、模型及成本安排、三端显示和拟议评价。方案为建议，不是已实现功能；此前S1–S10完成口径保持其原范围。
- **同步与核对：**更新product、handoff、README、decision-log和本日志；较早整机／日历需求稿补充当前路由，防止恢复到B1待开发状态。本轮QA核对文件链接、成员资料及145项代码／学校／身份文件保留；无源码改动，因此不重跑既有业务测试或DOCX渲染。
- **边界与剩余：**没有创建自动化、开启用户事务监控、连接邮箱、获取新个人数据、调用收费模型、访问DGX、移动机械臂、对外发消息或提交学校文件。通用任务状态、跟进工作进程和跨会话记忆尚待开发；首版验收契约是后续软件起点，真实硬件／服务验证继续保留。

## 2026-10-03｜主动事务增强与UI／UX代码审查

- **目标：**承接Dot研究，按用户顺序先增强软件，再审查交互逻辑并落实修复。沿用同轮117份阅读覆盖，补读相关新旧代码与规范；先备份源码和隔离数据库，重启主服务前另备份主SQLite。
- **实现：**任务／进展依据／持久检查、状态与步骤、用户确认完成、暂停延后、跟进复查、Qwen／Gemini可选文字协议和背景建议限额、语音共用工具、Tasks／Today／常亮面板、备份合并与暂停恢复。
- **UI／UX修复：**日期值丢失、输入与偏好退出保护、并发冲突加载当前版、真实步骤控件和超限不截断、草稿可审阅性、处理中输入、读取断连与未知写入分开、历史刷新、设备私人投影、窄屏／中文日期、记录来源和周期事项范围文案。
- **验证：**101项后端、11项前端、Ruff／生产与iPhone模拟器构建通过；实际UI覆盖创建进展到完成恢复、草稿确认、跨端冲突、计划检查、断连重连、英简、320px手机与1024×600日夜设备。模拟器进入事务列表及详情，保持既有配对。
- **证据：**[QA](output/qa/task-enhancement-ux-2026-10-03/verification.md)、[契约](desk-companion/docs/task-tracking.md)、[执行计划](planning/2026-10-03-task-enhancement.md)。入口、架构、操作、历史路由、product、decision-log和handoff已同步；源码包放output/software，运行数据不进入交付。
- **保留：**107项学校／身份／旧Senplate文件不变；主7条事件内容哈希不变。测试事务只在隔离QA库；未调用付费服务、采集真人、启动真实硬件、登录DGX、发送外部消息、发布或提交学校。
- **剩余：**真实服务／硬件／标签条件后的闭环与性能验证。事务自动化不含邮箱／全电脑监控或远程锁屏推送，本轮不作自然AI质量结论。

## 2026-10-05｜全项目 GitHub 协作仓库与完整远端核验

- **目标：**按用户要求建立暂名FYP的新仓库，将所有项目工作集中上传，并提供邀请组员与协作方法。
- **开工：**119份项目自有Markdown / 11,237行 / 51批全文读取，无阅读期间变化；新复制的组员原始Markdown全读并核对字节。压缩后沿用本轮范围，不重启全库阅读。[阅读记录](output/qa/2026-10-05-github-bootstrap/reading-record.json)。
- **准备完成：**当前 / 退役工程、学校各版、需求、研究、采购、设计、品牌及QA全部纳入；从Downloads补14份明确附件，原件保留。新增[协作说明](CONTRIBUTING.md)、输入来源清单与精确Gitleaks误报配置，更新README / product / 软件启动路径。
- **验证：**Gitleaks目录与待提交扫描通过；104初始告警均核对为校验值 / 公开编号 / 存储键。另将13个已知私有配置值与所有文件 / 归档内容对比，发现两份二进制iOS记录含本机测试密码，备份原件后只替换密码；清理后无匹配。107项学校 / 身份 / 旧代码哈希未变、14份附件一致、9个源码 / 品牌ZIP无私有运行文件，无超限文件或剩余软链接。151条当前本地链接通过。没有应用代码或学校正文变更，不重跑旧业务测试 / 渲染。
- **Git及远端：**首次提交 `fc5c7c9`，6,003文件。CLI GraphQL / REST新建被令牌权限拒绝，改用登录Chrome建立 [tantalum666/FYP](https://github.com/tantalum666/FYP)，确认Private。早期HTTPS推送403，现有SSH / OS凭据也未能认证。用户明确同意仅加入FYP并自行完成邮箱验证后，保留其余设置保存该范围；HTTPS全项目推送成功，main跟踪origin/main。首次远端6,005路径及所有类型 / 模式 / Git内容哈希完全一致，默认main且Private。
- **收尾：**同步product / README / handoff / decision-log / 本日志及[本轮QA](output/qa/2026-10-05-github-bootstrap/verification.md)，收尾材料同样提交推送，最后回读HEAD及全文件树；[远端核验脚本](output/qa/2026-10-05-github-bootstrap/verify_remote.py)。只有现有令牌范围增加FYP，没有新令牌或SSH密钥注册、成员邀请、应用发布、学校提交或外部消息。邀请和组员本机环境由相应人员按协作说明完成。

## 2026-10-05｜RIG-Arm二次开发与自有AI对接研究

- **目标：**按Marco建议与用户链接，核对能否购买现成机械臂、更换小智所用AI，以及可改的软硬件层次；不提前锁定新硬件或修改正式Proposal。
- **开工：**122份项目自有MD／11,376行／36批全读，截断处补读；期间无文件变化，15:31:24+08:00完成。[范围记录](output/qa/2026-10-05-rig-arm-feasibility/reading-record.json)。压缩只恢复入口、当前决定和聚焦文件，继续原轮范围。
- **研究：**Chrome实际读取MakerWorld／整机商城／官方Arm开发、MCP、版本、下载与原理图索引；只读缓存rig_omni c2b42cd及rig_local 486500a，追踪Arm工具／IK／舵机反馈、local HTTP MCP构建与启动、文字工具回填和音频协议。确认套件109美元／整机124美元及预售；更新“原理图仍待发布”的旧评论印象为已有9月22日PDF入口。官方装配视频仅定位链接，未整段观看。
- **交付：**[评估](research/2026-10-05-rig-arm/secondary-development-review.md)、[来源表](research/2026-10-05-rig-arm/source-register.json)，区分更换文字LLM、完整实时语音、外部AI控制RIG／RIG调用本组工具、本地控制器与主机、动作接受／到位、两个分支示教／微动差异及代码／模型许可。采购前问题仅在文档列出，未发送。
- **同步与验证：**更新product、README、架构、操作、决定与当前handoff；[QA](output/qa/2026-10-05-rig-arm-feasibility/verification.md)记录源码静态证据、网页转录与截图、JSON／本地链接／组号／保护hash。应用源码和学校DOCX／PDF未改，不重跑既有业务测试或文档渲染。研究分支codex/rig-arm-research已推送并核对远端ref／tree，登录Chrome建立[Draft PR #1](https://github.com/tantalum666/FYP/pull/1)，页面确认保存且附加当前聊天；CLI的PR权限不足未扩权，也没有合并main。
- **剩余：**实际SKU／板型／固件／MCP入口、原装供电、负载、动作完成／取消／失联与台架；RIG输出驱动和重用设备音频仍未实现，固定姿态相机与独立大屏继续保留。没有采购、模型收费调用、厂商源码执行／编译、刷机、机械动作、外部联系、代签或学校提交；不把AI辅助研究当学生实际贡献成绩。

## 2026-10-06｜个人 AI Agent 讨论归档与 GitHub 交接

- **目标：**按用户要求先把本轮讨论推到GitHub，明确个人Agent必须具备真实、受限的电脑／软件操作，并保留固定姿态闭环和已有日历／任务基础。
- **阅读：**沿用本次讨论前已完成的main固定SHA阅读报告：122份项目／历史Markdown及13份QA；本阶段重新读取AGENTS、product、handoff和相关软件规范／新近日志，核对关键调度／语音源码。历史完整逐文件阅读清单本阶段未取得，因此本轮QA明确区分继承报告、实际补读与盘点，不伪造新全读或本地测试。
- **交付：**[完整讨论与下一步](planning/2026-10-06/personal-agent-discussion-and-next-steps.md)包含要求／建议／实现／未验证区分、统一助理架构、异步任务与确认恢复、LCU候选和许可／权限、电脑操作证明矩阵、当前语音型号、RIG／Pi／屏幕／可拆卸清洁概念、角色分工与验收计划。
- **同步：**更新product、handoff、根README、软件README、架构路由，追加decision-log与本日志；既有RIG研究PR #1仅引用，保持未合并。本轮从main `5b8ce5b81dd075cae3cef6787c964bf0406591e2` 建立 `codex/personal-agent-plan-20261006`。
- **验证：**核对文档相对链接、来源、当前／计划状态、术语与分支基线；逐文件Git blob生成文档提交并回读远端内容／树。结果见[本轮QA](output/qa/2026-10-06-personal-agent-plan/verification.md)。没有运行应用测试、API自然度测试、硬件或安装；101／11项仅引用历史结果。
- **剩余：**P0／P1最小电脑任务和强制权限边界、小范围独立读回验证；随后持久任务／长工具与语音集成。真实硬件、台架安全、目标区域／模型及实际费用仍待确认。学校原件／身份／历史源码保持，不把AI整理归为三人实际完成贡献。

## 2026-10-09｜Dot远端整合、代码审查与本地验证

- **目标：**按用户要求检查GitHub的Dot工作、直接修复问题并合并应用。远端讨论`597cfe7`、代码`ba2b164`均未进main；本地RIG研究`085dc01`保留，一起整合。
- **阅读：**[本轮记录](output/qa/2026-10-09-dot-integration/reading-record.json)完整读取123份本地Markdown；19份远端变化版本的全部新增／替换正文另读，只有本轮已实际读过且逐行完全相同的文本继承范围。142个文件版本／15,358行覆盖验证，原文件阅读期间未变；压缩沿用记录。
- **修复：**四份根文档冲突保留两边记录。语音重复ID拒绝回复误记送达，导致断连漏清理迟到草稿；两项回归先失败后通过。同步作业容量提示、安装说明和当前／历史状态。
- **验证：**149后端、15前端、Ruff、TypeScript／Vite通过。实际界面准备→批准→63字节双语文件与独立哈希一致；取消前无文件、篡改后unknown且只读不覆盖、恢复后核验成功；HTTP200回复丢失后相同操作去重且保留新草稿；关闭保护、1280×800英文／320×740简中／1024×600独立常亮检查。测试选择器和CDP模式限制已处理并清除拦截／尺寸覆盖，未把首次失败当成功。
- **证据与文件：**[核验记录](output/qa/2026-10-09-dot-integration/verification.md)、新回归测试和语音调度修改；product、两个README、架构／操作／作业说明、两份云端历史路由、决定和handoff同步。旧学校／身份／Senplate保护项与正式文件保持。
- **实际合并与应用：**[整合PR #2](https://github.com/tantalum666/FYP/pull/2)已按审查head `9bbd6d3`合并，main软件提交`8ca728d`；RIG PR #1随祖先提交纳入后已标为合并。本地main快进、8831／5190主预览启动，实际原拥有者登录与新面板通过，四工作循环ready，七条日程内容hash保持，主库零测试作业且执行默认关闭。隔离QA服务已停止。收尾文档与证据随后提交；应用源码与已测试整合版本一致。无真实模型、LCU／系统权限、硬件动作、邀请、采购或学校提交；真实应用执行等缺口保持。

## 2026-10-14｜拥有者记忆与模型上下文

- **目标：**让 Desk Companion 更接近 Muse／Dot 式个人代理。main 已有批准后的笔记作业；本步补上可更正的长期记忆，并保持重大写入必须由拥有者确认。
- **完成：**`desk/memory.py`、`desk/context.py`、助理草稿工具、英文／简体中文记忆页。[契约](desk-companion/docs/memory.md)。删除的事实不进入打包上下文；配对屏不能读记忆接口。
- **验证：**`uv run --no-sync pytest -q` 152 通过；`ruff check backend scripts tests` 通过；前端 `npm test` 15 通过，`tsc --noEmit` 通过。没有付费模型，没有浏览器点击记忆页，没有商业客户端逆向。
- **剩余：**指定一个测试应用或目录，沿现有作业契约做批准、独立读回和取消。其后才是人格文件、跟进静音和有花费上限的供应商试用。PR #4／#5 仍未合并。

## 2026-10-14｜指定文件夹作业

- **目标：**在现有电脑作业上增加一个拥有者命名的文件夹动作。批准全文、独立读回、取消。不平行再做一套队列，也不改动 PR #7 的记忆提交。
- **完成：**`FolderDropExecutor` 与 `JobService` 按动作选择执行器。拥有者接口保存一个绝对真实目录。作业绑定名称和路径指纹，不保存路径。界面有英文和简体中文。[契约](desk-companion/docs/computer-jobs.md)。
- **验证：**`uv run --no-sync pytest -q` 162 通过；`ruff check backend scripts tests` 通过；前端 `npm test` 16 通过，`tsc --noEmit` 通过。记录见 [QA](output/qa/2026-10-14-folder-job/reading-record.md)。没有付费模型，没有浏览器点击新表单，没有商业客户端逆向。
- **剩余：**文字和语音共用一份人格文本，然后才是单独调低跟进。PR #4／#5／#7 仍未合并。

## 2026-10-14｜共用人格文本

- **目标：**文字规划和语音会话使用同一份拥有者可编辑的人格，而不是两处硬编码说明。
- **完成：**`desk/persona.py` 保存正文和版本。三个通道先放正文，再附上各自的工具协议。界面有英文和简体中文的人格页。
- **验证：**`uv run --no-sync pytest -q` 165 通过；`ruff check backend scripts tests` 通过；前端 `npm test` 16 通过，`tsc --noEmit` 通过。没有付费模型，没有浏览器点击人格页。
- **剩余：**已经排队的可选文字建议，在事务关闭跟进后仍可能发给模型。PR #4／#5／#7／#8 仍未合并。

## 2026-10-14｜关闭跟进后跳过文字建议

- **目标：**跟进可以单独关掉，而不删除事务；已经排队的可选文字建议也不再发给模型。
- **完成：**`TextAssistant.enrich_one` 在 `follow_up_enabled` 为假时把该条建议标为 skipped。正常的事务更新仍会结束待处理跟进。
- **验证：**`uv run --no-sync pytest -q` 167 通过；`ruff check backend scripts tests` 通过。没有付费模型。
- **剩余：**有花费上限之前不比较托管供应商。通用应用执行仍未做。PR #4／#5／#7／#8／#9 仍未合并。

## 2026-10-14｜安静时段与限流跟进

- **目标：**跟进可以提醒，但安静时段不刷屏，长时间离开后也不一次弹出全部到期事务。
- **完成：**`quiet_until` 计算安静时段结束。`tasks.tick` 在时段内改期，平时每次最多新建 3 条。`enrich_one` 在安静时段不调用模型。
- **验证：**相关任务与安静时段测试通过；其后跑完整后端和 Ruff。没有付费模型。
- **剩余：**电脑作业的取消、读回和指纹失败在界面上还不够清楚。PR #4／#5／#7／#8／#9／#10 仍未合并。

## 2026-10-14｜作业卡片的可恢复说明

- **目标：**笔记和文件夹作业在取消、读回失败或路径指纹变化时，界面写出原因和下一步。
- **完成：**`readBackCopy` 与 `recoveryCopy`。文件夹卡片显示绑定指纹前 12 位。
- **验证：**前端作业测试 6 项通过，`tsc --noEmit` 通过。没有付费模型。
- **剩余：**文字模型调用还没有可替换适配器。PR #4／#5／#7／#8／#9／#10 仍未合并。

## 2026-10-14｜文字适配器与作业绑定表

- **目标：**Qwen 和 Gemini 可以按配置替换，以后的有边界应用动作可以挂到同一套作业上。
- **完成：**`text_providers.py` 两个适配器。`JobService._bindings` 登记笔记和文件夹。
- **验证：**`pytest -q` 173 通过，Ruff 通过。没有付费模型。
- **剩余：**有花费上限之前不比较托管供应商。通用应用执行仍未做。PR #4／#5／#7／#8／#9／#10 仍未合并。

## 2026-10-14｜安静时段偏好与合并顺序

- **目标：**已保存的安静时段在重启和修改之后仍然约束跟进；给组员一份 PR #6–#13 的合并顺序。
- **完成：**`task_quiet_holds`。改短或关掉安静时段后按新偏好调度。指定检查和延后不会被提前。合并顺序见 `planning/2026-10-14/pr-stack-merge-order.md`。作业卡片的新文案锁定英文和简体中文，批准截止时间跟随界面语言。
- **验证：**`pytest -q` 175 通过，Ruff 通过。前端 `npm test` 17 通过，`tsc --noEmit` 通过。没有付费模型。
- **剩余：**有花费上限之前不比较托管供应商。通用应用执行仍未做。PR #4／#5 与 #6–#13 仍未合并。

## 2026-10-14｜Review for Codex merge

- **Goal:** Review PRs #6–#14 for maintainability, bugs, folder-path safety, tests, and merge readiness. Leave English merge instructions for Codex. Do not merge.
- **Done:** PR #6 docs no longer say to extend PR #5. `planning/2026-10-14/pr-stack-merge-order.md` is the English merge procedure, including #14. PR bodies carry the same procedure.
- **Checks:** Tip already had pytest 175, Ruff, frontend 17 tests, and typecheck green. This pass changed docs and PR text only.
- **Left:** Codex merges in the written order. No spend cap, so no provider trial. No unrestricted app control. PRs #4 and #5 stay unmerged.

## 2026-10-15 Git工作独立审查、修复和合并

- **目标：**按用户要求检查Grok bot工作并在验证后合并。完整恢复148份自有Markdown／13,432行；补读32个远端文档版本的全部不同正文，完全相同文本才继承本轮范围。旧角色分支保持。
- **发现与修复：**配对终端可经助理访问／确认记忆；目录校验与打开之间的上级链接变化可改向；人格重置复用版本；失败覆盖草稿。回归先失败后通过。追加拥有者边界、逐级目录句柄、持久递增版本及明确加载／安全重试；修复已有source-map-js 1.2.1告警。
- **验证：**原始175后端／17前端通过但未覆盖上述缺口；修复后的实际main代码`2c1e465`为182后端／17前端、Ruff、类型、生产构建与npm审计零发现。保留一条Starlette上游弃用提示。浏览器实际保存更正、双端人格冲突、HTTP200回执丢失后原操作恢复、审批前零文件与审批后27字节／SHA256读回一致；390×844简中无横向溢出。
- **Git：**PR #7至#14已按依赖顺序合并，修复回推到对应分支，普通merge保留祖先；[PR #6](https://github.com/tantalum666/FYP/pull/6)承载公开研究的状态纠正、规范同步及本轮QA。原PR #4／#5保持开放另线，未强推或改原A1分支。
- **规范／证据：**同步product、handoff、两个README、架构、记忆／作业／操作、协作和历史合并路线；重写三份tooling文档中过期的实现／下一步。证据、逐文件阅读范围、日志、截图和代码合并回执见[QA](output/qa/2026-10-15-grok-review-merge/verification.md)。
- **保留与剩余：**原学校／角色文件和私人运行区保持。隔离测试服务、两标签、拦截与尺寸覆盖均清理。无真实模型、音视频、硬件、部署、采购或学校提交；下一步为一个明确真实应用任务与允许范围，然后沿同一作业契约验证。

## 2026-10-23｜Xu Ziqian硬件进度与最新图册协作上传

- **目标：**上传当前硬件工作到团队GitHub，明确不部署、由组员统一部署。用户已确认仓库并允许仅核对本次相关文档，不声称完成132份全库阅读。
- **资料整理：**[硬件进度](research/2026-10-23-mini-robot-hardware/README.md)记录固定主机、luwu rig arm、具体亚博屏幕、学校Pi 5/已有microSD、单电池免焊Mini、自动回座无线充电、15–20分钟及HK$2,000目标。保留软件既有成果和职责，不归作硬件成员贡献。
- **交付：**原样复制最新9页/13实物图/30链接PDF；13项去本机绝对路径来源、22行完整性表、采购前验证顺序与软硬件协作需求。轮马达/轮胎/支架/万向球/六针线全部可见，D6现货转接链等缺口明确保留。
- **核验范围：**文件存在性/哈希、JSON与数量、引用路径、PDF复制一致性、敏感路径排查、远端tree/分支/PR差异；本次未重生成PDF或改代码，因此不重跑软件测试、旧PDF渲染或固件。具体检查见[本轮QA](output/qa/2026-10-23-hardware-progress-upload/verification.md)。
- **限制与剩余：**无新采购、实机/续航/桌边/充电测试；成品接口、电池/风机/Qi供电、结构及完整HK$2,000BOM仍待闭合。旧V3和后续裸驱动简图是历史候选，不作为本版装配承诺。部署与软件集成留给相应组员，本次不启动服务、刷写、合并或部署。

## 2026-10-26 硬件PR #17审查与修订

- 完整读取本轮仓库Markdown及PR新增版本，逐页渲染查看图册9页，核对13来源、22完整性项、原件哈希及US$76.89小计。
- 修复Pi事实覆盖、设计目标归属、9mm轴长和新加坡价格币种，补齐受限控制契约；PDF原件及软件源码保持。
- [审查证据](output/qa/2026-10-26-repo-cleanup/pr17-review.md)记录本地检查与无远端CI的限制。先推回原分支，按实际审查head合并；后续进行Senplate归档。

## 2026-10-26 仓库归档、硬件PR审查及运行验证

- **目标：**集中归档退役Senplate，检查组员PR并修复合并。
- **完成：**全量阅读176文件版本／16,752行；PR #17原PDF全部9页检查，修复Pi归属、设计目标表述、电机轴长、报价币种和控制契约，按审查头合并为`4417e3656959bd3deb7e0d42a2e42654723dfba4`。远端确认merged。
- **归档：**5,127个文件迁到[统一目录](archive/senplate/README.md)，维护[原路径与SHA清单](archive/senplate/archive-manifest.json)；食品历史日志与旧产品资料归档，学校原件／桌面Proposal／Log sheet继续保留。成员身份及份额未改，食品专属字段保存在原始快照。
- **修复：**新深层路径的PostgreSQL socket限制改为loopback TCP；两前端Vite升级8.3.5，归档source-map-js为1.2.2。修复导航与本机凭据的链接表达。
- **验证：**当前182后端／17前端、归档55后端、两前端类型／构建、两套Ruff通过；npm audit均零报告。隔离新建PostgreSQL，不复用旧演示库；无模型API／真实音视频／硬件或部署。完整记录见[QA](output/qa/2026-10-26-repo-cleanup/verification.md)。
- **保留与剩余：**原主检出及最新AliceChan／统一Omni本地工作区保留；PR #4／#5／#15／#16仍待单独按当前方向审查。整理分支已通过文件／运行校验，经[PR #18](https://github.com/tantalum666/FYP/pull/18)交付；具体Git回执以整理QA和远端PR状态为准。

## 2026-10-28 · AI task context and maintainable software checkpoint

Goal: continue software/AI independently with maintainable structure and publish an important, verified milestone. Startup used the owner's new focused-reading rule; AGENTS now records that rule and publication expectations.

Delivered a dedicated phone composition with separate home/plan/management/data/environment modules and shared web/phone login, session recovery and calendar editing. Added coalesced/scoped calendar reads, late editor-read protection, progress-note tab guards and visible modal notices. Fixed the unified conversation's missing selected-task ID, including server lookup, owner/task replay binding, current-version refresh and explicit-input-only reconnection.

Local integrated source passed303backend/65frontend checks, Ruff and TypeScript/Vite; actual browser flows and independent readback passed. Controlled session expiry retained exact unsent drafts in web and phone, and a delayed response did not reopen a closed editor. The current iPhone17Pro/iOS26.5 build was installed/launched and its real frame inspected. Native touch/keyboard and real media/device measurements remain open.

Built the publication checkout from main46ac167 at`/Users/tantalum/.codex/worktrees/software-ai-maintenance/FYP`, branch`codex/software-ai-maintenance-20261028`. Preserved the archive, the older dirty source and private backups, retained Vite8.3.5, and added CI with models/executors disabled. Distributed model assets retain their source/licence metadata; personal authoring originals and omitted historical raw QA stay local.

Current contract:[software-maintenance](desk-companion/docs/software-maintenance.md). Evidence:[QA](output/qa/2026-10-28-maintainable-ai/verification.md). Publication checks/readback are finalized there and in handoff. No new model charges, microphone/camera/user-screen sharing, Pi/Luwu action or school report change/submission.

Publication readback: pushed code commit71e4bd8a76533cb4a734dbf04e89f158432ed303 and opened[PR #60](https://github.com/tantalum666/FYP/pull/60) as a draft. Remote branch/head match; PR was mergeable and unmerged. Hosted CI did not execute because GitHub refused runner admission at the account level; local303/65 checks remain the actual test evidence. No account setting was changed. Final documentation records this boundary; the next software acceptance gate is native touch/keyboard and draft recovery.

## 2026-10-28 · Review and integrate Grok PRs20–59 with #60

**Goal:** inspect Grok's work, repair blockers and perform the owner-authorized merge while preserving current Alice/mobile/Omni behavior and maintainability.

**Completed locally:** captured all40 Grok heads plus#60; resolved the three dependency stacks on an isolated candidate; reviewed196 authoritative source items with an independent architecture pass; reproduced and repaired permission, context/cache, imported-job/folder, SSE recovery, omitted-field and cross-stack failures. Shared modules and the original job queue remain; no new global transcript table or second voice model loop. The separate pre-fix review checkout and prior dirty work are preserved.

**Validation:**450 backend/89 frontend, Ruff/types/build; real1365×900 web and390×844 phone UI. Controlled principal downgrade removes private chat/diagnostics. Stream EOF retains the operation key; recovery produces one draft with zero approved facts, clears matching error/input and labels the result correctly. Preview-session expiry preserves unsent text and next send works. Phone calendar save appears on web; Alice and Plan/More remain; alias edits are guarded. No native Simulator reinstall or hardware/live-model result is claimed.

**Files:** [QA](output/qa/2026-10-28-grok-review-merge/verification.md), [reading record](output/qa/2026-10-28-grok-review-merge/reading-record.json), [publication receipt](output/qa/2026-10-28-grok-review-merge/publication.json), updated root entry/handoff/product/decision and affected software contracts. Historical merge/report notes are explicitly marked.

**Pending at this entry:** final publication and exact-head GitHub merge/readback. Hosted-CI account restrictions remain separate. After receipt closeout, resume the native Plan→New→Save→Back/keyboard validation gate; Pi and prior API budgets stay paused/closed.

### GitHub receipt closeout — same task

[PR61](https://github.com/tantalum666/FYP/pull/61) is merged: reviewed head `923a1e2a53f79d432db0ba0bf31f6c216f5e292c`, main merge `c2037cda480fde7448dbfbfc4ea9aac2e4086ba8`,2026-10-28T06:14:19Z. All41 original PRs20–60 were individually read back as merged. Twenty-six stacked bases were retargeted to main and#60 marked ready, preserving source heads/ancestry; no force-push or unrelated PR merge. Remaining open PRs are4/5/15/16/19. The fix checkout fast-forwarded to the software merge; this closeout changes records only.

The exact-head Actions run40642113382 returned failure annotations saying both jobs never started due to account payment/spending limits. Local450/89 checks passed. No account or branch-protection setting changed. Current next product gate is native Plan/new/save/back and keyboard recovery; the software/source merge is complete.

## 2026-10-28 · 撤除CI，明确本地验收

用户再次明确不用CI。移除唯一的当前工作流，更新AGENTS／product／CONTRIBUTING／README／START_HERE／维护规范和精简handoff，取消“CI账户问题”待办。本机Actions管理API无相应权限，因此通过仓库源码删除工作流实现，不扩大令牌权限。

本轮只改工作流配置和文档，核对应用文件哈希、工作流清单、差异空白与内部链接，不重复运行未受影响的450／89项应用测试。450／89是上轮修复后成绩，并非Grok原始交付直接通过。阅读和验证见[本轮QA](output/qa/2026-10-28-local-validation-only/verification.md)。

## 2026-10-28 · Older-memory continuity and current native build

**Goal:** continue AI/software toward real delivery, starting from the open native phone gate and long-term assistant reliability. Startup used focused Markdown reading; exact scope is recorded in[reading record](output/qa/2026-10-28-native-memory/reading-record.json).

**Implemented:** one model-safe active-fact projection, complete active-memory query/draft/exact-forget access, whole-memory revision invalidation while keeping40 prompt/8 query result limits. SharedMemoryFactList handles web/phone local search and rendering; MemoryPanel keeps requests, versions and unsaved guards. Correction cannot be replaced by search/another row; save/error feedback is adjacent and prior wording separates cleanly. No new dependency, queue, model adapter or transcript store.

**Validation:** original source failed8 of9 meaningful regressions; repaired source passes43 related and459 full backend tests,89 frontend tests, Ruff and type/Vite build. Real1365×900 web and393×852/320×740 phone browser checked42-fact English/Chinese search, empty/clear, correction, navigation/return guards and independent API/current recall readback. Phone Plan→New→Save→Back passed in browser. The current source passed pinned native framework checks, Capacitor sync and fresh Simulator build/install/launch. Its actual Alice frame showed the browser-created event through native API reads. Native touch/soft keyboard remains open because mirror/native input automation did not produce a reliable app transition; no native pass is claimed.

**Files and next step:**[QA](output/qa/2026-10-28-native-memory/verification.md), updated memory/Omni/maintenance/phone contracts, product/readmes/entry/handoff/decisions and[delivery gates](desk-companion/docs/delivery-readiness.md). Next is one task → approved bounded job → independently verified result → phone continuation with lost acknowledgement/restart. Older runtimes/worktrees and school originals are preserved.

**Boundaries:** all checks local; no CI, hosted calls, live media, external accounts or Pi/Luwu. Qwen remains a baseline, alternatives stay open. Important progress is published on a separate branch/PR after diff/secret/evidence checks; exact publication readback is recorded separately, not treated as main merge/deployment.

Publication readback: code commit`1c6c589607eb3c61e7ef0b03531d2deb50705488` pushed to`codex/native-memory-reliability-20261028`;[draft PR64](https://github.com/tantalum666/FYP/pull/64) opened and attached. GitHub returned the matching head/base. The PR remains unmerged; this receipt closeout changes documentation only.

## 2026-10-29 · Task continuity and shared assistant permissions

**Goal and steering:** continue the task→file→phone acceptance journey, then incorporate the owner's explicit request for conversational approvals, optional Full access and consistent web/application UX. The task was continued through compaction; earlier completed checks were retained.

**Completed:** task-scoped local file commands; TaskJobs results and current revision refresh; fresh terminal-task read-only verification; shared ProposalActionCard/JobActionCard and requests; full-screen PhoneScreen navigation with draft guards; shared composer/settings permissions backed by owner-only PermissionService. Automatic policy is separate from the model, tied to fresh authenticated requests and checked on application/dispatch. It records truthful provenance and permits revocation independent of unknown business writes. Existing queues/services/context boundaries remain.

**Repairs found by verification:** English/Chinese editor-preview task scope; confirmation crash recovery after a real committed effect; stale-policy/replayed pending action boundaries; forgotten old request text entering new RAM context; narrow-screen long title touching the discussion-end button. A content-free retired-request marker in the existing operations ledger fixes the last memory regression without adding a transcript store.

**Evidence:**489 backend,89 frontend,31 final focused memory/permission/conversation checks, Ruff, frontend format and TypeScript/Vite. Actual web and phone task/file approval, independent SHA/mtime readback, real API restart and lost-response recovery, phone verification/cancel/progress/manual completion; new inline once/full actions and recovery preserve unsent text. Current source synced/prepared/built/installed/launched on the pinned iPhone17Pro/iOS26.5. Live frame shows newAsk first control; fresh mirror tap still did not navigate, so native touch/keyboard remains open. The incorrect configuration-helper path in one build command was corrected before final successful native build.

**Files:**[current QA](output/qa/2026-10-29-assistant-permissions/verification.md), [earlier business journey](output/qa/2026-10-28-task-journey/reading-record.json), [permission contract](desk-companion/docs/assistant-permissions.md), affected software/docs/readmes/design/entry/handoff. School deliverables unchanged. Older8832/5191 processes stopped after checking ownership; their data preserved. Current preview8833/5190 uses fictional data, providersnone, fixed-note executor only and finalAsk mode/version5.

**Publication:** scoped draft [PR65](https://github.com/tantalum666/FYP/pull/65) opened on PR64; implementation commit `4c6b8911ae19862a44b9d68450aaed4f2615ccdb` matches GitHub and git remote. [Receipt](output/qa/2026-10-29-assistant-permissions/publication.json). Both remain unmerged. **Remaining:** next implementation slice is one mixed-action task with partial-success/revocation/restart semantics using offline providers. Local checks only, no CI; no paid models/media/external accounts/Pi/Luwu or school submission.

## 2026-10-29 · Bounded OpenAI Realtime and GPT-Live evaluation

**Goal:** compare both real-time voice products using the newly authorized OpenAI credit cautiously. The owner clarified both are real-time, completed Platform reconnection/project selection and explicitly approved the local ignored key destination. No plaintext key was exposed or committed.

**Implemented:** separate paid-evaluation runner with atomic persistent reservations, closed-round refusal, conservative unknown usage, response/session/output bounds and no retry/reconnect. Share actual existing FYP tools/runtime in isolated fixtures. Two direct wire paths cover Realtime GA and Live+Responses delegation, including nested function items, explicit continuation and terminal usage. Local synthetic English/Mandarin/Cantonese audio is paced, not uploaded as an instantaneous microphone substitute.

**Actual experiments:**16 sessions;11 final controlled trials across Realtime2.1,Live1+Luna and oneMini English reference. Both principal routes returned the three correct calendar starts, prepared one pending fact without saving and changed toReady after interruption. Early automatic-language failures, one premature harness close and a misleading Live acknowledgment were retained and corrected/retested. First non-silent network audio is not first useful speech or DAC playback. Real naturalness/phonetics require human listening.

**Validation and cost:**504 backend,15 focused, lint/format pass; no frontend/native source change or relabeled acceptance. All usage receipts finalized, USD0.3035168833 conservative estimate including iterations; billing account not independently reconciled. Budget ceilingUSD5; actual ledger now closed and rejects further reservation. No active paid service, other-provider call, microphone/camera, CI, hardware/Pi or school-file action.

**Files:**[QA and audio](output/qa/2026-10-29-openai-realtime/verification.md), [plan](planning/2026-10-29/openai-realtime-evaluation.md), [evaluation contract](desk-companion/docs/openai-voice-evaluation.md), runner/package and15 tests; updated current product/entry/handoff/delivery boundaries. Source published as draft[PR66](https://github.com/tantalum666/FYP/pull/66) onPR65, verified commit`f5b9417cfda62e6f8400c7b5ac85ec3a49be3b2a`;[receipt](output/qa/2026-10-29-openai-realtime/publication.json). Scoped secret/link checks pass. No main merge or deployment.

**Next:** bounded App integration and user-controlled A/B listening through existing voice/permission boundaries. No final model choice or general autonomy/real-device claim follows from these small synthetic samples.

## 2026-10-30 · Prepare a harder voice-to-application acceptance task

Started29October and continued across local midnight without restarting completed reading. The owner rejected the simple note-preview proposal and requested a harder task.

Created the fictionalGroup 2demo-preparation challenge:11 task rows, meeting update, three-member availability/current events, frozenFX and four suppliers/five versions in actual localHTML. The main workflow requires browser/Calc/Writer/PDF/calendar/task evidence, then budget/quantity/day corrections, necessary clarification and one lost-save/restart recovery. Separate variants cover revocation, cancellation, source/layout changes and untrusted source instructions.

The independent reference verifies initialAster809.60HKD, no feasible revised colour offer, then approved black-and-whiteDelta669.24HKD including minimum50copies; rate variation changes the winner. It also checks9 distinct/7 open tasks/14.5hours and conflict-free rehearsal updates. Six local checks plusRuff/format pass. These are fixture checks, not a model/GUI execution pass; no production source or paid round changed.

Updated product, delivery/computer-job/maintenance/OpenAI boundaries, entry/handoff and decisions. [Specification](planning/2026-10-30/complex-application-acceptance.md),[fixture](desk-companion/evals/app_workflow_v1/README.md),[QA](output/qa/2026-10-30-complex-app-task/verification.md). Next is bounded application execution/readback/recovery on existing task/job/permission services. Published as draft[PR67](https://github.com/tantalum666/FYP/pull/67), verified fixture/reference commit`6f2e076c6927bc79641caec548e86515e2997b15`;[receipt](output/qa/2026-10-30-complex-app-task/publication.json). Scope/secret/link checks pass. No merge, deployment or complex-task execution.

## 2026-10-30 · Bounded application execution, restart recovery and shared UI

The owner authorized starting implementation of the harder task. Added separate typed application operations, fixed transport/source scope, real UNO/CDP bridge and owned desktop supervisor. Reused existing jobs/tasks/permissions/receipts; no second queue or model transcript store. Added reviewed cell/document previews, immutable downloads and task-stage projection to shared web/phone components.

Actual controlled execution read the fictional browser quotes, built/reopened a four-sheet XLSX in Calc, produced Writer ODT/two-page PDF, action plan and unsent draft, and updated the original second calendar rehearsal. Costs were 809.60 initially, no feasible revised colour offer, then 669.24 after a scripted black-and-white clarification. The main process deliberately exited after the final workbook save; a new process/app environment reconciled the original job without changing file hash or mtime. A separate clean container restart verified all five files; revoked Full authority blocked a queued write.

Real failures revealed unresolved cross-sheet names, canonical XLSX sheet prefixes, installed Writer style naming, wrapped-PDF text order and stale display locks on restart. These were fixed with failure evidence retained. Native Mac UNO failure did not lead to weakening host protections; the dedicated Linux VM mounts only the owned app inputs/support/workspace. Reproducible setup and pinned-profile helper were added.

Local validation: 524 full backend and 89 frontend, final targeted checks, Ruff/format, TypeScript/Vite, actual web creation and phone update/decline/readback/download, independent file checks and all PDF pages inspected. The 393px phone check retained unsent input; Alice home remains. Existing native Simulator source was not rebuilt in this round.

Files: [QA](output/qa/2026-10-30-application-execution/verification.md), [execution contract](desk-companion/docs/application-execution.md), application modules and acceptance driver. Updated root entry/handoff/product/decisions, maintenance/architecture/permissions/jobs/delivery contracts and fixture status. Important progress is published on the independent application-execution branch above PR67; read back the publication receipt, not an assumed merge.

Remaining: resumable model-driven task turns over these tools and offline unseen variants, production OpenAI session integration, then a newly scoped paid voice comparison. This run is explicitly scripted and has zero model calls. No CI, old-budget reopening, hardware/Pi, external message, purchase, school-file change or submission.

Published as draft [PR68](https://github.com/tantalum666/FYP/pull/68) on PR67; verified implementation head `20581f387a99d0ecd19f2c194683ad114275aea8` matches GitHub and git remote. [Publication receipt](output/qa/2026-10-30-application-execution/publication.json). The PR remains open/unmerged; this receipt closeout changes documentation only.

## 2026-10-30 · Recover personal-agent research and reconnect delivery priorities

The owner challenged the generic answers about email, shopping and travel after several prior competitor-research rounds. Recovered the research chain from 3/6/12/14–15/29 October. Live GitHub PR5 metadata and the local remote ref agreed on 11dc2b84cebe6e8250b28ca4442fc91f0dfec676; six detailed product/gap reports existed there but not in the active checkout. The later architecture index omitted Grok links, and the latest handoff omitted the research route. These were context/retrieval and handoff defects, not missing user intent.

Restored the six report bodies with historical banners, original-commit supporting links and source/recovered hashes: 1,304 original lines / 205,227 bytes. Copied no PR5 application kernel, old avatar, workflow or runtime. Focused rereading is logged separately from complete blob recovery. Rechecked 15 official pages: three current product mechanisms, action/payment distinctions, ongoing responsibility, mail events and the managed-harness boundary. Corrected the active Dot identity, stale Grok approval-expiry advice, Muse's previously inaccessible announcement and the narrow Codex-only framing.

Created [one research entry and implementation map](research/personal-agent-research-index.md); rooted it in AGENTS, README, START, product and handoff; marked old product/architecture advice historical and restored all six study links. Current code inspection confirms a calendar-only Google scope, task-based local checks and bounded app execution, with real mailbox monitoring, merchant/payment and flight ticketing still missing. The next proposed code gate is the real email-to-task-to-suggestion journey with resumable model turns, followed by the recorded shopping/travel acceptance gates.

[QA](output/qa/2026-10-30-agent-research-recovery/verification.md) contains provenance, read scope, current sources and documentation checks. Validation is original/recovered hash and narrative checks, internal links, source-tree preservation, whitespace and secret scanning. PR68's 524/89/73 checks remain prior application evidence; no new runtime test or competitor behavioral score is claimed. No CI, personal-mail access, monitoring schedule, outgoing message, purchase, model fees, hardware or deployment.

Published as draft [PR69](https://github.com/tantalum666/FYP/pull/69) on PR68. Research commit `3196d0f855c8d16b5e67d17311b0527cee034bf6` matched the remote branch and GitHub PR head; [publication receipt](output/qa/2026-10-30-agent-research-recovery/publication.json). The PR remains open/unmerged. This receipt closeout changes documentation only.


## 2026-10-30 · Review all outstanding PRs and integrate the compatible stack

The owner authorized a fresh review of all open PRs and merging those without unresolved problems. Frozen set: 4, 5, 15, 16, 19, 64–69. Used a new managed `all-pr-review-20261030` worktree because previous attached checkouts retain evidence or active preview work.

Reviewed the latest software stack, original branch provenance and overlapping contracts. Original PR5's 1380 backend cases yield 1334 passes and 46 failures on this Mac. A directory-link-count migration defect was reproduced on synthetic data; a diagnostic-only fix passes 129 focused cases, but the current memory row remains invisible to the old API after upgrade. PR5 also collides with current runtime/application protocols. It is retained for compatible porting rather than given an unsupported green merge. Old 4/16 presentation and 15's original Omni changes are superseded by the current baseline; four voice/media helpers are byte-identical.

PR19's dated hardware package passed all five-page rendering checks, unchanged PDF SHA/size and budget arithmetic, including 13 unpriced required items. Resolved its five root-document conflicts toward current software/AI/Alice decisions, preserving hardware records and paused deployment. The candidate fixes one misleading cancellation reply: edited staging is distinguished from final publication. Latest full backend 524, frontend 89, focused cancellation/permissions 36, type/build and Ruff pass. Actual web/393px phone memory search, exact once-approved file bytes, linked-task continuation, Alice and draft guards pass.

[Review and evidence](output/qa/2026-10-30-all-pr-review/verification.md) distinguish eligible merges (19,64–69), superseded closures (4,15,16) and blocked 5. No CI, live models, real user database migration, media capture, hardware/Pi, external purchase or school submission. Final remote receipts are appended after publication; this entry alone is not a merge claim.


### Verified merge and original PR disposition

PR70 merged reviewed candidate `4872f7bf8fad1f7dce9d58bf62154ea1761e9760` into main as `78e9bc2c343c629b7e66725a61f34bc46453dbe0`; full Git trees match. GitHub individually confirms PR19 and64–69 merged. PR4/15/16 were closed as superseded (merged=false), preserving branches and all original heads. PR5 stays open/draft; its description now includes the reproduced failures and current-data compatibility gate. [Receipt](output/qa/2026-10-30-all-pr-review/publication.json). This final closeout updates documentation only; application source stays at the verified integration.

## 2026-10-31 · PR5 compatibility repair and authorized merge

Owner requested repairing and merging PR5. Started from main18d2056, retained original11dc2b8 as a merge parent, restored current shared modules before explicitly integrating retained Work/source/artifact/watch/routine capabilities. Current Alice/Omni, canonical facts, permissions and real office executor remain authoritative. Superseded art/demo-record code and historical output files stay in Git ancestry instead of entering the active application.

Repaired macOS migration identity, explicit legacy-fact conversion, current-memory projection/forgetting, Work-linked approval after redaction, bounded JSON, provider dispatch, shutdown isolation, hidden job APIs and approved intent hashing. UI shares Tasks/approval cards and current memory editor, fixes Work width, keeps phone Alice and protects a consumed voice handoff from unmounting its composer. Optional browser dependency is locked; no browser binary, CI or live API was run.

Evidence: [compatibility contract](desk-companion/docs/pr5-integration.md), [QA](output/qa/2026-10-31-pr5-repair/verification.md), 45-table current-main fixture migration, actual local download hash, same-task approval/watch/mobile readback. Current test totals and remote publication are recorded in QA after completion. Real user DBs and prior runtimes were preserved. Next product gate remains an authorized real-mailbox journey through the existing task/Work core, not consumer-agent parity by model API alone.

Publication verified: PR5 closed/merged, reviewed112f912 → main9b655e1, exact Git trees match. Final1686backend/300frontend passed; staged secrets scan and504local-link checks passed. This closeout updates status/receipts only; next work is the scoped mailbox journey.

## 2026-11-03 · Integration acceptance harness

**Goal:** Encode the 28 October Codex integration-review lessons as a regression suite on main `dac527b386c268caa96d9388d0c11d206b4f6856`, so later slices fail if they return. No feature work and no production redesign.

**Done:** `desk-companion/tests/test_integration_acceptance.py` (seven tests) and Node fixtures that load the real `frontend/src/api.ts` recovery path. Checklist mapped in [integration acceptance](desk-companion/docs/integration-acceptance.md). Handoff notes the harness and keeps the mailbox journey as the one next step.

**Verification:** `uv run --no-sync ruff check tests/test_integration_acceptance.py` and `uv run --no-sync pytest tests/test_integration_acceptance.py -q` — 7 passed. No paid calls, GitHub Actions, Pi, Alice wake, desktop chat, or Work UI edits. [QA](output/qa/2026-11-03-integration-acceptance/verification.md).

**Remaining:** The authorized mailbox journey is unchanged. This harness can merge on its own unless a later branch edits the same test or doc lines.
## 2026-11-03 · Offline mailbox journey

Owner instruction: implement the mailbox journey named in handoff, starting only with offline fixtures. No Gmail/Outlook connection, credentials, spend, or paid API. Reuse TaskService, the existing task as the Work item, PermissionService, and NoticeInbox.

Added `desk-mailbox-fixture-v1` under `desk-companion/fixtures/mailbox/` (duplicate, out-of-order, interrupt/restart, revoke, disconnect). `MailboxService` keeps a durable history cursor and read offset in the same SQLite store (`BEGIN IMMEDIATE`, owner session rechecked). One thread updates one task; omitted fields do not clear notes, waiting reasons, or deadlines. Advice drafts cite the mail id and `observed_at`, require owner confirm, and never send. Notices publish only for a new or changed task, a deadline inside 24 hours, or a decision.

Local evidence: `PYTHONPATH=/tmp/desk-py python3 -m pytest tests/test_mailbox_journey.py -q` → 8 passed. Ruff on the touched Python files passed. Full backend after installing the same packages onto the system site: 1693 passed, 1 failed. The failure is pre-existing `test_public_unicast[::ffff:93.184.216.34]` (`IPv6Address.is_reserved` is true for that mapped address on this interpreter). That file was not modified. No model call and no live mailbox. [QA](output/qa/2026-11-03-mailbox-offline/verification.md), [contract](desk-companion/docs/mailbox-journey.md).

Published as open [PR79](https://github.com/tantalum666/FYP/pull/79); not merged. Next step is an explicit real-account scope before any live mailbox. Do not start shopping or a paid round from this slice.

### Same day: quiet-hour delivery and portable mailbox backup

Owner asked to close the two gaps on PR #79. A meaningful mailbox notice observed during quiet hours is stored and published by the existing `Runtime.tick` through `Notifier` once quiet hours end. The hold remains until that publish is delivered or recognized as a duplicate. Portable JSON backup now includes the cursor, read offset, thread link, message fingerprints, sync attempts, and quiet holds. Preview validates the records; restore keeps an existing connection and does not create a second task when the same messages are synced again. A display cannot preview or apply the backup.

Checks: `python3 -m pytest tests/test_mailbox_journey.py` → 9 passed. Backup, notice, and nudge files `test_exchange.py`, `test_backup_persona_jobs.py`, `test_memory_gaps.py`, `test_risk_gaps.py`, `test_tasks.py`, `test_integration_boundaries.py`, `test_notify.py`, `test_nudges.py` → 64 passed. Ruff on the touched Python files passed. Still no live mailbox or paid API. Confirming a draft still uses the existing note action, which clears `check_in_local`.
## 2026-11-03 · Offline shopping fixtures

- **目标：**把离线购物夹具接进现有 Task、暂停的 Work、草稿批准和通知。不连接商店或支付，不改邮箱、Pi 或 Codex Work 界面。
- **完成：**`desk/shopping` 读取夹具，按序号提交游标，同一商品或订单只保留一个事务和一条暂停的 Work。重复、乱序、断线、撤销和重启都走这条映射。有意义的变化才通知；建议草稿必须由拥有者确认，省略的事务字段在确认时保留。
- **验证：**`uv run --no-sync pytest tests/test_shopping_fixtures.py tests/test_permissions.py -q` 为 28 passed（12.03s）。Ruff 通过。没有付费调用，没有 GitHub Actions。记录见 [QA](output/qa/2026-11-03-shopping-fixtures/verification.md)。
- **剩余：**真实商店、运费、地址、支付和订单回执仍未做。邮箱旅程仍由另一条工作推进。
- **同日补充：**可移植 JSON 备份写入并恢复购物游标。拥有者预览校验后才恢复；已存在的连接不回退游标。备份后再次同步同一夹具仍是原来的一个事务。`disconnect_after` 为 0 时不读文件、不提交，`completed` 保持 false。
## 2026-11-03 · Offline calendar fixture journey

Mapped `desk-calendar-fixture-v1` files through the existing task, calendar event, proposal, and notice services. One event or series keeps one task. Omitted location, notes, and reminders stay stored. Conflict and prepare drafts cite the event id and observation time; owner confirm does not accept an invite or send an RSVP. Duplicate, stale, restart, revoke, disconnect, quiet hours, and owner permission are covered by the HTTP journey tests.

No mailbox, shopping, Pi, or Codex Work UI files were changed. No live calendar API and no paid call.

Quiet-hour calendar notices are held and released by the existing rules tick through Notifier. Portable JSON backup now includes the calendar cursor, revisions, conflict pairs, attempts, and held notices. Owner preview validates the bundle. Restore then sync keeps the same task. Restart does not drop or duplicate a held notice.

Files: [contract](desk-companion/docs/offline-calendar-journey.md), `desk-companion/backend/desk/offline_calendar/`, `desk-companion/fixtures/offline-calendar/`, [QA](output/qa/2026-11-03-offline-calendar/verification.md). Remaining: review this PR without connecting an account; mailbox and shopping stay on their own branches.
## 2026-11-03 · Offline-journey merge guide

Wrote a Codex-facing merge order for the open Grok offline slices: #78 harness, #79 mailbox, #80 shopping, then #82 offline calendar. Drafts #73–#77 are left on Codex's stack. This guide is #81 and can merge last or anytime. Docs only. Record: [guide](docs/offline-journey-merge-guide.md), [QA](output/qa/2026-11-03-offline-journey-merge-guide/verification.md).

## 2026-11-04 Grok offline journey independent review

Reviewed PR78/79/80/82/81 against frozen main dac527b in an isolated worktree. Kept each reviewed head in ancestry and combined all router, proposal, backup and notifier wiring. Repaired stale mail updates, deferred/scoped shopping notices, owner stop/logout boundaries, portable Work reattachment/atomic paused admission, calendar conflict/operation/cursor/cancellation bookkeeping, backup reference/receipt validation, and shared source-aware review/success UI. Split mailbox backup logic from ingest.

[QA](output/qa/2026-11-04-grok-journey-review/verification.md) records actual failing regressions, fixed-source full runs, Web/393px phone interactions and independent task readback. A separate combination with PR77 preserves current Alice/OpenAI/application Work code; it is not a merge/deployment of that stack. Original worktrees/data and school files remain unchanged. No CI, paid model, live account, external message/transaction or Pi action. Final publication follows the locally verified source and records remote heads separately.

### 4 November publication readback

[PR83](https://github.com/tantalum666/FYP/pull/83) merged at89dc92f41d945783af43dcb4f56f0e7e6d0edb1a. Remote main exactly matches the complete tree of reviewed bb6443c. Original PR78–82 were individually read back closed/merged; source63e538b remains the tested application. [Receipt](output/qa/2026-11-04-grok-journey-review/publication.json). This follow-up records publication only, with no CI, deployment, model or hardware action.
## 2026-10-31 · Personal-agent Work connected to real applications

Owner paused Pi and prioritized cross-application personal-agent software after PR5. Created a separate worktree/branch from verified main dac527b, preserving Pi PR73 and all real runtimes. Refreshed four relevant primary vendor pages and mapped persistent task state, connectors/browser execution, independent permission and result verification to the current implementation.

Added application Work adapters with explicit selected task/input scope, source-hash binding, exact child-intent recovery, Ask first/Full capture, parent-run execution fences and independently verified continuation. Reused JobService and existing office executor; no duplicate queue/core or new migration. Added immutable-version readback for revised files, compact model-result projection and formula normalization after a real UNO format failure. UI shares job cards, puts needed actions first, collapses diagnostic tool detail and distinguishes office files from report artifacts and calendar/task proposals.

Local verification:1,701 backend/303 frontend, Ruff, TypeScript/Vite. Real Chromium quote read, initial and revised Calc, owner-test minimum-order question, Writer and two-page PDF passed using offline scripted decisions. Actual lost completion followed by application-container and runner restart preserved SHA/mtime and did not repeat the write. PDF pages rendered/inspected. Web allowed once then continued to document proposal; parent cancellation preserved workbook and stopped unpublished document.393px phone downloaded identical bytes and reviewed/discarded a scoped draft. No native keyboard, live-model quality or consumer transaction was claimed.

[QA](output/qa/2026-10-31-personal-agent-cross-app/verification.md) and [contract](desk-companion/docs/application-work.md) hold exact evidence/limits. Updated product, research index/supplement, current entry/handoff, AGENTS header, Work/executor/module docs and decision log. Old budgets closed, paid calls0, no CI or Pi continuation. Ordinary Alice/Omni long-task admission/recovery is the next offline implementation step. Publication receipt is finalized after branch push and PR readback; local completion is not main merge.

Publication verified: source `b277cef` is the head of draftPR74, based on main dac527b. Remote metadata matches the pushed source; PR is open and unmerged. Final receipt changes only documentation. The original Pi worktree entry now routes to this software continuation; its documentation-only pause commit1cad1df is preserved on PR73.

## 2026-10-31–11-01 · Concise everyday UI

Owner reported excessive text across pages. Audited eight real desktop surfaces before editing, then shortened shared Work, task, settings/permissions, memory, style and data views. Moved technical metadata, storage, history and optional configuration into disclosures; actual questions/errors/actions stay visible. Phone Work selection replaces the list with detail and uses the existing guarded return. Alice and saved user content are preserved; no new dependencies, state machine, queue or backend change.

Local frontend303/type/build passed. Actual desktop/Chinese393px phone, keyboard disclosure, preserved optional/persona draft, close/discard guard, cancelled Full-access draft, explicit retention and UI-created deterministic Work→two reports passed. AI-mode provider/share choices remain explicit; no model run was submitted. Default new-work visible characters1368→290, import/share1184→200; the latter is progressive disclosure, not removed functionality. Initial stale-label/format-sensitive test failures and a transient JSX development error were corrected before final verification. Existing large-chunk build warning remains.

[Interface contract](desk-companion/docs/ui-copy.md), [QA](output/qa/2026-10-31-ui-copy-cleanup/verification.md) and selected actual screenshots record scope/limits. Updated AGENTS, product, decision, maintenance, dated UI/permission guidance and current handoff/entry. Native touch/keyboard, real accounts, models, backend tests and Pi were not rerun. No CI or live provider cost. Next: concise ordinary-Alice long-task admission/recovery via existing Work, offline first. Publication is a separate branch stacked on PR74; no merge claim.

Publication verified: UI source752ab66 pushed to draftPR75, targeting PR74 head89f215e. GitHub reports open/draft/unmerged and exact matching head. The final receipt and original Pi-checkout routing updates are documentation-only; no code/test result is added by those commits.

## 2026-11-02 · Reopen webpage for owner

Restarted stopped Vite5191/API8861 against the existing synthetic UI dataset, with scheduler and AI/computer execution off. Opened visible in-app-browser Tasks page and confirmed connected content/Alice controls, then marked it to remain open. Updated runtime handoff and [read/verification record](output/qa/2026-11-02-open-preview/verification.md). No source change, paid call, Pi/VM action or CI; no new implementation/test claim.

## 2026-11-02 · Primary conversation and Mac media

Replaced the width-dependent desktop assistant modal/dock with the default primary chat page. ConversationWorkspace keeps shared conversation/drafts across navigation; media suspends on leaving. Added LocalCapture/MediaDevicePanel for explicit local camera/mic checks and selected-frame sharing through existing VoiceAudio. Responsive navigation/composer and floating-avatar avoidance preserve Alice; removed dead docking CSS. No backend/dependency/new queue or model client.

309 frontend tests and type/build pass. Actual Mac1280x720 camera, built-in mic input, draft return, short-window permission menu and narrow keyboard navigation checked. Qwen configuration is restored, but owner chose manual trial; no agent-paid request or uploaded device-check media. Initial QA resized the visible user tab; restored100%/1291x681, moved further emulation to a separate tab, cleared/closed it.

Updated current contracts/product/entry/handoff/decisions and [QA](output/qa/2026-11-02-conversation-desktop/verification.md). Native/Pi/model quality remain separate. Next: existing Work admission/recovery from Alice, offline first. Publication is stacked on PR75, not a merge.

Publication verified: sourceff0b401 on draftPR76, basePR75 head34de1e7; exact remote source head matches, open/draft/unmerged. Receipt and original-checkout routing updates are documentation-only.

## 2026-11-02 · OpenAI production adapter and Alice local wake

Owner requested OpenAI and chose calling Alice to wake. Reused the confirmed FYP key, read current official costs, and used a fresh announcedUSD1 ceiling. Extracted the existing realtime response/tool/cancel core, added OpenAI GA format/rate/credential policy, and connected owner-only local keyword PCM to the existing browser voice client. Wake model files stay ignored and local; private audio is not recorded. New owner/local-channel lifecycle regressions and real model inference retain the existing service/authority boundaries.

Four synthetic live attempts preserved date-argument, output-truncation and Mini numerical failures. Full2.1 with revised generic guidance correctly read three meeting start times. No model ranking or human quality score is claimed. Test ledger closed: observed upper estimate0.1692086, accounted0.6499936 including unknown reservation. Actual local WS detection and browser waiting/off were checked with no additional paid call; temporary test-tab ticket blocking was cleared. Existing Full policy preserved.

Current API80987/Vite5191 use real OpenAI full2.1 and the local Alice model on synthetic work-ui-01; scheduler/computer/background work remain off. Updated current product, entry/handoff, decisions and voice/operator/maintenance/architecture contracts plus [QA](output/qa/2026-11-02-openai-alice-wake/verification.md). No CI, Pi, VM, real-account connection or transaction. Next: ordinary Alice long-task admission/recovery through existing Work, while human wake/noise/voice acceptance remains separately open.

Publication verified: source6406503 on draftPR77, basePR76 head17df074, exact remote source head matched. Final receipt/routing is documentation-only. All experimental budgets remain closed; normal explicit owner use is distinct.

## 2026-11-04 Merge PR74–77 into the reviewed main baseline

Owner explicitly requested74–77. Based on main4855987, retained every stack head through the77tip and resolved only eight Markdown conflicts; application code matches the prior b0375f4 compatibility tree exactly. Full1769 backend/319 frontend, Ruff/type/build and actual primary-chat/phone draft/advice checks passed. [QA](output/qa/2026-11-04-merge-74-77/verification.md). No CI, paid provider/media/hardware or deployment action. Current docs replace the separate-stack next step with ordinary Alice-to-Work continuation on the unified baseline; publication is recorded after remote readback.

### PR74–77 publication readback

[PR85](https://github.com/tantalum666/FYP/pull/85) merged atb663204938fa11cb5c3631f2995800466840b55e. Main's full tree equals reviewed affbad2d. Original74/75/76/77 were each read back closed/merged after retargeting the stack to main. [Receipt](output/qa/2026-11-04-merge-74-77/publication.json). This closeout changes documentation only; verified application151f807 and1769/319 local results are unchanged. No deployment, CI, paid model or Pi work.


## 2026-11-06 Pi免登录、Alice与本机跨应用

用户要求所有端撤下Sign in、Pi保留Alice和语音；随后暂缓自动红灯调查，继续Pi软件，重点跨应用。实现共用可信回环会话恢复、DeviceHome与既有对话／媒体复用，修复自身媒体面板被遮挡监听关闭、只读模型目录写入和生产页面camera策略。新版本已备份后部署Pi，Qwen配置与原用户数据保留；手机模拟器连接实际Pi。Pi未枚举麦克风，本轮未真人／付费语音验收。

在Pi安装普通用户Podman运行环境，复用原ApplicationExecutor／JobService／Work与批准边界。保留Docker范围哈希，跨engine使旧准入失效；固定本地命令且不传供应商／远程容器环境。修复镜像manifest/config身份核对、首次映射等待、Pi缺失memory controller与PID1信号转发；显式记录无RAM硬上限，CPU/PID／网络／文件隔离保留。用户应用服务开启，API原NoNewPrivileges保留。

Pi真实四作业：选定HTML→36份900元表格→改48份950元／同意50份起订→Writer／两页PDF；唯一可行902元方案经Calc重算。人为丢失保存回执后重启恢复，SHA／mtime不变。最终容器重建后再次打开四历史版本和三当前文件，无改写；正常停止0.38s。离线规划脚本，不是模型自主成绩。完整后端1789／前端324，后续媒体19／voice-wake33／launcher-transport10和最终launcher3通过；类型／构建／Ruff通过，PDF逐页查看。源码、范围和证据见[QA](output/qa/2026-11-06-passwordless-device/verification.md)。

同步AGENTS、当前入口、product、decision、handoff及受影响设备／应用／维护规范；新增连接与Pi运行契约。私有备份、依赖镜像、凭据、截图和二进制测试产物不入Git。重要源码推独立分支／draftPR，具体HEAD见发布回执；没有合并、CI、付费模型、真实账户交易或学校提交。用户澄清先红灯再拔插，旧正常按键重启说法无效；供电调查未继续。唯一下一步：把普通Alice／语音请求接进同一持久Work，先离线验收，再另行限定付费比较。


<!-- Preserved network-recovery history from PR73/87. Later Pi software/physical-restart corrections take precedence. -->
## 2026-10-31 · Pi resumed at home, portable Wi-Fi/Ethernet seed

Owner resumed Pi work, supplied home Wi-Fi privately and authorized the existing VPS if needed; then specified home Wi-Fi, classroom Wi-Fi/Ethernet and dorm Ethernet. Read the referenced VPS chat and focused Pi recovery docs; inspected the current Mac LAN, original card identity, old boot status and paired host public key. The earlier Halls/Student boot ended without connectivity; it was not treated as a password diagnosis.

Added a network-only SD preparer and Pi installer with bounded active-private-LAN SSH rules, NetworkManager event refresh, home/wired profiles, preserved classroom Wi-Fi and disabled dorm Wi-Fi autoconnect. Original users/keys/app/data stay in place.25local checks and Ruff pass. Two boot seed files were backed up privately, written, read back and parsed; other boot files unchanged; Linux partition not written by Mac; FAT verify0 and safe ejection. Generic Mac LAN launcher copied to Downloads.

Owner was requested to reinsert/power the Pi. The initial bounded UDP receiver saw no matching packet; actual home connection and app/desktop acceptance remain pending, not failed or completed by inference. No VPS/proxy change, paid call, media/motor activation or application database upgrade. [QA](output/qa/2026-10-31-pi-home-resume/verification.md) / [network contract](desk-companion/docs/pi-network-profiles.md).

Published sourcebdd9c6d and sanitized evidence to draftPR73; remote head verified. Card seed matches checked source, no credential published, no CI. Initial observer ended without a matching packet; temporary mDNS query stopped. Live boot acceptance remains pending.

### 2026-10-31 · Actual home boot, web/desktop acceptance and power finding

The owner confirmed reinsertion/power. mDNS followed the changed DHCP lease; direct-LAN routing and the original pinned SSH key were independently checked. Home profile/SSID, network-ready status, active app/VNC services, loopback listeners, actual SSH/firewall policy and all three network priorities passed live readback. Existing owner web login, Alice/device rendering and Mac Screen Sharing passed. Pi-local Chromium rendered after cancellation of an unsolicited new-keyring prompt; no credential was created. Final low-load check at04:46:40+08:00 still returned home connected, both services active and health ok.

Recorded the real browser-start undervoltage event rather than declaring full stability: kernel detected04:29:57, normalized04:29:59; browser window closed; subsequent0x50000 records historical undervoltage/throttling, with no active flags. Supply capability reports3000mA, actual PSU/cable awaits the owner. A later rail sample5.04242V is not a load-time guarantee. Ethernet remains unavailable/no cable; the optional home-router test is unanswered. The missing cloud-init module warning and country-command exit1 are retained alongside independently verified networking and global/persisted CN.

Updated current product/entry/handoff, both Pi guides, network contract, decisions, reading record and selected QA evidence. Full selected diagnostics and genuine UI screenshots stay owner-private; no secrets/raw profiles/images published. Network source is unchanged, so prior25local checks/Ruff remain dated preparation evidence; no redundant full app tests or CI. This is networking and old-app acceptance, not a latest-main upgrade, real user database migration, model call or mechanical test. Next gate: confirm supply/cable, then one bounded stability retest before software deployment. [Evidence](output/qa/2026-10-31-pi-home-resume/verification.md).

Live evidence commit `d29648b` was pushed and matched both remote branch HEAD and GitHub PR73 metadata. PR73 remains open/draft and unmerged; its description now distinguishes passed home access, actual undervoltage, untested wired access and the older installed app. This receipt update changes no runtime code.

## 2026-10-31 · Correct Pi device-display entry and deployment explanation

Owner questioned why the Pi was shown as a generic website despite the earlier dedicated device work. Recovered the September30 device contract and current route/launcher code; read the installed kiosk, welcome, session and autostart files over pinned SSH. The dedicated DeviceApp exists in both source and the Pi bundle. The previous reply used ordinary workspace settings (`?page=device`) instead of the dedicated display (`?surface=device`). This is a presentation/handoff error, not deletion of the device implementation.

Restored the expired Mac SSH tunnel and rendered the Pi's existing display at1280×720 on the Mac: clock/month/locked calendar; Touch to manage opens login; close returns to display; no app warn/error. Genuine screenshot remains private. Pi-local Chromium was not restarted, credentials/settings/data unchanged. Actual autostart still opens the first-start helper; kiosk full-screen startup and recovery remain unfinished, alongside the existing power gate and new-version deployment.

Updated product, current entry/handoff, display contract, Mac access guide and decisions. [QA/read scope](output/qa/2026-10-31-pi-device-entry/verification.md) distinguishes installed code, rendered preview and physical delivery. No application source edit, redundant app suite, CI, model request, device reboot or automatic-start mutation. Next physical gate remains supply/cable confirmation, followed by a bounded load retest and dedicated-device deployment work.

## 2026-10-31 · Pi paused; route active software continuation

Owner paused Pi and prioritized personal-agent cross-application software. The new implementation is in `/Users/tantalum/.codex/worktrees/personal-agent-20261031/FYP`, branch `codex/personal-agent-cross-app-20261031`, [PR74](https://github.com/tantalum666/FYP/pull/74). Updated this original checkout's AGENTS/product/entry/handoff and Pi guide headers so the next chat follows the active software work rather than restarting hardware. Pi evidence/power/wired/kiosk gaps remain preserved; no device action or source-code change. Software evidence and1,701/303 checks belong to74, not this Pi branch.

## 2026-11-01 · Route to concise-UI software continuation

Updated AGENTS/product/entry/handoff and current decision after the owner reported excessive UI text. Active software tree remains personal-agent-20261031, now branch codex/ui-copy-cleanup-20261031 and draftPR75 on PR74. Its code/QA are not copied into this Pi branch. Read current routing documents and latest related sections; confirmed clean starting state and documentation-only diff. No Pi/network/model/runtime action; power/kiosk/wired gaps remain paused. [Routing check](output/qa/2026-10-31-ui-copy-cleanup/routing.md).

## 2026-11-02 · Route to primary-conversation software

Updated entry/product/handoff/AGENTS and latest decision to software branch codex/conversation-desktop-20261102 / draftPR76. Read current routing and related latest sections; clean starting tree, documentation-only changes. Source,309-test evidence and Mac device checks belong to the software worktree. No Pi/VM/provider request here. [Routing record](output/qa/2026-11-02-conversation-desktop/routing.md).

## 2026-11-02 · Route OpenAI/Alice continuation

Clean starting checkout; read current routing/entry and latest related decision/work-log. Updated six root Markdown routes and [QA note](output/qa/2026-11-02-openai-alice-wake/routing.md) to software PR77. Actual source, model tests, costs and local media remain in the personal-agent worktree; no copy of code, credentials, data or model weights. No Pi/provider/CI action from this checkout.

## 2026-11-04 · Dorm Pi recovery waiting for the original card

Owner resumed hardware, confirmed wall-socket Ethernet and official27W supply, and selected normal shutdown followed by attaching the original SD card to the Mac. No monitor is available; explained that ordinary MacBook HDMI is an output. Bounded exact-host discovery and passive known-device matching yielded no current Pi IP. The historical Ethernet address routes through VPN and was not probed. Card checks found no bootfs; no SSH, card write, device change, deployment or power/load result.

Reviewed the preserved network/SD implementation. Wired DHCP already exists, but ordinary guard events do not refresh the boot status file; its timestamp must be checked before relying on an address. Updated AGENTS, product current route, current entry/handoff, network/Mac-access notes, decisions and this log. [Read scope and checks](output/qa/2026-11-04-pi-dorm-ethernet/verification.md). Existing school/merge records are preserved. This is a local recovery checkpoint, not a new code milestone or GitHub publication. No app tests, CI, paid model, global network setting or VPS change. Next: identity-verified, read-only card inspection after owner attachment.

### Original card inspected and recovery seed prepared

Owner attached the card and ran the private read-only administrator helper. Initial captures failed; retained exact inode-bitmap checksum error, then recovered11 selected files through read-only debugfs -c. Saved wired lease gives a candidate outside Mac subnet. Read-only e2fsck4 explicitly skipped journal replay; no physical-failure or repaired-filesystem claim.

Added opt-in one-owner wired /32, fresh guard-event status/boot ID, explicitHK and bounded discovery.29 network tests and Ruff passed. Changed only boot user-data/meta-data with private backups and exact independent readback, checked unrelated hashes and FAT readonly0, safely ejected. Owner confirmed new boot; observer is active, pinned SSH/power/post-replay checks pending. Source branch codex/pi-dorm-network-recovery-20261104 is based on the preserved PR73 line; no latest-main application deployment or paid call.

Publication receipt: recovery source7c6790d is pushed in draftPR87 over PR73; not merged. Fresh diagnostic packet and authenticated SSH remain absent after owner-confirmed boot. Interface-bound candidate SSH/TCP timed out. Existing VPS authentication succeeded over the Mac’s current route; direct campus SSH and HTTPS/TLS checks did not establish a usable relay. No VPS or global Mac changes. Await owner LED observation, then inspect fresh boot state if still unreachable.

### Consolidated verified bootstrap after incomplete relay installation

Owner confirmed three-place requirements and rejected a hotspot. Fresh card records proved wired DHCP/source configuration, but no authenticated access. Prepared and tested a dedicated restricted VPS relay; its first Pi attempt had no banner. Collected cloud-init/permission evidence read-only after owner admin action. Empty relay files with already-run write markers and missing receipts exposed a false-success gap; readonly journal caveat preserved.

Added one bootstrap source embedded in bootcmd/runcmd, atomic/readback-verified managed-file restoration, only-current-instance command retry, expected Pi fingerprint, actual command receipts and completion after successful setup.62 local checks/Ruff passed, plus real VPS positive/negative transport and conditional diagnostic-log privacy probes. Durable seed prepared with private backups, exact readback and preserved unrelated files. New [contract](desk-companion/docs/pi-owner-relay.md) separates home/classroom/dorm configuration, actual acceptance and optional relay. Live Pi identity remains pending; no CI/AI call/app migration.

### Consolidated package publication and physical handoff

Reviewed sourcefe9725720b24f7cfbe03fb2cc2a6b7f26b03719d was pushed and read back on PR87. The connector temporarily failed and the CLI token could not edit PR metadata; the owner's authenticated browser updated title/body, then the CLI read back the62-test description. PR remains open/draft. Browser proof is private and was shown to the owner; no private capture/credential was published.

The durable seed passed exact readback and FAT readonly0 and was safely ejected. A900-second observer finished without a stage or SSH banner while the latest reinsertion/power confirmation remained pending. One final pinned relay probe did not authenticate. This is not evidence of a failed boot of the new durable seed: the owner has not confirmed that physical step. No observer remains running. Resume by observing this prepared seed after the owner's new power-on confirmation; do not rewrite the card or ask for a hotspot by default.

## 2026-11-05 · Fixed443 management transport prepared

The owner confirmed the durable boot; matching stages reached setup_completed but direct VPS TCP remained unavailable. The earlier Mac fixture used the existing encrypted path, not Pi's plain22 path. A fresh isolated client forced to en0 authenticated the pinned VPS and dedicated key over443 without changing Mac proxy settings. Verified the official matching ARM64 archive/digest/static ELF and rehearsed the entire protected package privately.

Added strict fixed-target transport installation, loopback SSH dialing, bootstrap receipt/order integration and offline-archive backup/readback/rollback.79 focused checks and Ruff passed; [QA/read scope](output/qa/2026-11-05-pi-443-transport/verification.md). Real card is not yet updated; owner was asked to return it. No hotspot, CI, model call, global proxy/DNS/TUN change or application migration.

Publication checkpoint: source7bbeae2a was pushed to draftPR87; the browser saved the79-test/fixed443 description after the connector/CLI write paths failed. The real card still needs this package. Owner input pending is normal shutdown and original-card return, not a hotspot. Source/operational proof and the verified upstream artifact remain separate; no authenticated Pi access or three-place field acceptance is claimed.

### Original-card443 package deployed; owner confirmed boot

Verified original media identity and previous durable-trial receipts, then applied the existing tested443 package with private backups. Exact readback checked all three changed boot files, ten payloads, three setup steps, original host fingerprint and unchanged home/wired/other boot configuration. Classroom profile was not targeted. Refreshed the selected Mac /32 after detecting a new DHCP lease. FAT read-only check returned0; post-remount readback and safe whole-card eject passed. Updated only the exact-trial VPS log filter, verified nginx configuration/reload, and prepared the new-stage observer. Owner confirmed boot; file-restoration and network-setup progress observed, original Pi SSH pending.

Updated current entry, AGENTS, product, handoff, network/Mac/relay guides, decision and [QA with card checks](output/qa/2026-11-05-pi-443-transport/verification.md). Existing79 local tests are reused because implementation did not change. No Linux-partition write by Mac, CI, model call, global networking change, new app deployment or school-file modification. Private seeds/keys/binary stay outside Git.

### Authenticated access, actual unified runtime rollout and recovery

Original Pi SSH identity, wired/default route, pinned transport, enabled services and Mac HTTP/VNC passed. Transport restart recovered without reboot. Added private-config Mac relay support to the shared connector, strict host checks and argument validation;13 boundary tests join79 existing checks (92passed), plus Ruff/shell syntax. A later stale VPS session was removed and only that relay account received20/3 liveness after syntax/effective-root comparison. Recovery was later clarified by the owner as unplug/reconnect after spontaneous red LED; new boot ID, original identity and Mac automatic retry passed. SIGTERM freed both owned local listeners; final owner tunnel restarted.

Owner asked to prioritize software. Verified source tree matches remote mainabf6387, rebuilt frontend, obtained30 hash-locked ARM64 core wheels and verified the305-file package on Pi. Preserved the old app, created an independent release, rehearsed actual schema1 data migration on Mac/Pi, and ran ARM64 auth/read/create/idempotent-retry checks on a copy. Activated the real migration and API service with32 original tables preserved. Post-reboot original-owner HTTP login/core endpoints, new frontend hash and VNC passed. CUA1280×720 device display and management open/close passed with no console errors/warnings; primary sign-in route renders. No browser-authenticated Alice/voice or Pi-local Chromium test.

Final backup inspection rejected the second Pi-only pre-activation copy after finding empty files. The original Pi/Mac snapshot remains valid; old-app login/read on a separate copy passed. Current identity/env bytes match the original snapshot. A synced current schema3 archive was copied to Mac and verified with SQLite sidecars and quick_check. Additional post-reboot checks found no mismatch in274 source/frontend or2159 installed dependency files. Low voltage remains in real kernel logs; no causal certainty or sustained-stability claim. [Network evidence](output/qa/2026-11-05-pi-443-transport/verification.md), [rollout/backup evidence](output/qa/2026-11-05-pi-runtime-upgrade/verification.md).

Updated all current routes, affected Pi guides, decision, handoff and selected QA. Private media/keys/archives, prior school/merge edits and the normal Mac preview are preserved outside this publication. No CI, paid model, firmware update or physical-output operation. Next is offline conversation-to-supported-application acceptance on the deployed Pi.

Publication receipt: sourceeeb96fc was pushed to draftPR87 and its remote HEAD/title/body read back; no merge.11 changed Markdown link sets and the staged secret scan passed. [Rollout publication](output/qa/2026-11-05-pi-runtime-upgrade/publication.json).


## 2026-11-06 · Ordinary text goal change into existing Work

- **目标：**在统一 main 上实现普通 Alice 文字把中途改口送进已有 Work，并覆盖这条路径的中断和未知结果恢复。只做离线夹具。不接真实账号、支付或 Pi，不动 Codex 草稿 #73、#87、#88。
- **完成：**`ConversationWork` 在模型循环之前识别明确改口，调用既有 `AgentRunService.action(steer)`。同一事务只有一项当前 Work 时直接改它；多项、已取消、已改过一次或不属于该事务时不改。提交前中断保持原目标。steer 已写入但对话回执丢失时，同一操作号恢复且不第二次改口。流式关闭不是成功回执。Full access 不会因此产生作业或建议草稿。`Goal:` 仍只建新事务草稿。
- **验证：**`uv run --no-sync ruff check` 针对新模块和接入点通过。`pytest tests/test_conversation_work.py -q` 为 9 passed。`pytest tests/test_integration_acceptance.py -q` 为 7 passed。文字会话、目标、权限、购物、邮箱、离线日程和 `test_agent_runs.py` 共 97 passed。付费调用 0，无 GitHub Actions。记录见 [QA](output/qa/2026-11-06-conversation-work-changed-goal/verification.md)。
- **剩余：**夹具外的说法和来源版式，以及语音快照改已有 Work。真实账号、支付和 Pi 仍分开。

## 2026-11-06 · Held-out phrases and voice-snapshot steering

- **目标：**在 #89 的文字改口上补夹具外的中英文说法和来源版式，并让已复核的语音快照走同一条 steer。离线。不接真实账号、支付或 Pi。
- **完成：**`owner_instruction` 只留一行所有者指令。引用、来源标题、问句、`Goal:`／`目标：`、以及没有运行编号的多项当前工作都不会改已有 Work。语音快照经 `voice_origin_ref` 核对后进入同一个 `ConversationWork.turn`。提交前中断、丢失回执和流式关闭与文字相同。Full access 不产生作业或建议。配对设备仍是 403。
- **验证：**`uv run --no-sync ruff check` 通过。`pytest tests/test_conversation_work.py -q` 为 47 passed。`pytest tests/test_integration_acceptance.py -q` 为 7 passed。文字会话、目标、权限、购物、邮箱、离线日程和 `test_agent_runs.py` 为 97 passed。`test_voice_work.py` 为 44 passed。付费调用 0，无 GitHub Actions。记录见 [QA](output/qa/2026-11-06-conversation-work-unseen-voice/verification.md)。
- **剩余：**语音复核页仍只开始新的 Work。下一步是让该页把已复核快照送进这一条改口。真实账号、支付、Pi 和付费比较仍分开。

## 2026-11-06 · Voice review screen updates one current Work run

- **目标：**让语音复核页把已复核快照送进已有 Work 的同一条改口。一项当前工作时目标明确；多项必须由拥有者点名；没有当前工作时仍开始新的 Work。离线。不接真实账号、支付或 Pi。
- **完成：**复核页读取既有运行列表。更新请求是普通助手消息，带 `voice_origin_ref`、`voice_steer: true`，以及在多项时必须带的 `steer_run_id`。`ConversationWork.turn` 仍调用 `AgentRunService.action(steer)`。同一操作号覆盖提交前中断、丢失回执和流式关闭。配对设备是 403。Full access 不产生作业或建议。改过的措辞不会被当成快照去改已有 Work。
- **验证：**`uv run --no-sync ruff check` 通过。`pytest tests/test_conversation_work.py -q` 为 54 passed。`pytest tests/test_integration_acceptance.py -q` 为 7 passed。文字会话、目标、权限、购物、邮箱、离线日程、`test_agent_runs.py` 与 `test_voice_work.py` 加上整合验收的一条命令为 148 passed。前端 `tests/voice-work*.test.ts` 为 19 passed，`tsc --noEmit` 通过。付费调用 0，无 GitHub Actions。记录见 [QA](output/qa/2026-11-06-voice-review-steer/verification.md)。
- **剩余：**改口后的下一次离线核验结果还没有回到同一条对话。真实账号、支付、Pi 和付费比较仍分开。

## 2026-11-06 · Verified offline result in the same conversation

- **目标：**文字或语音改口提交后，在同一条对话显示既有离线 Work 执行器的一项已核验结果。结果要体现改后的目标。不调用付费模型，不接真实账号、支付或 Pi。
- **完成：**`ConversationWork` 在 steer 之后只推进这一次运行的既有确定性执行器，并读回已发布 Markdown 的 `Goal:` 行。未核验、失败和中断都不是成功回复。未知结果用同一操作号恢复，且不第二次发布。另一个登录看不到这条对话里的结果。配对设备是 403。Full access 不产生作业或建议。
- **验证：**`uv run --no-sync ruff check` 通过。`python -m pytest tests/test_conversation_work.py tests/test_integration_acceptance.py -q` 为 67 passed（对话 60、整合验收 7）。全量 `python -m pytest -q` 为 1828 passed、1 failed；失败项是既有 `test_public_unicast[::ffff:93.184.216.34]`。前端 `npm test` 为 323 passed，`tsc --noEmit` 通过。付费调用 0，无 GitHub Actions。记录见 [QA](output/qa/2026-11-06-conversation-work-verified-result/verification.md)。
- **剩余：**后一轮提问还不能再次读出这一条已核验结果。真实账号、支付、Pi 和付费比较仍分开。Codex 合并顺序是 #89 → #90 → #91 → 本 PR。

## 2026-11-06 待合并PR组合审查

冻结73／87／88／89–92，独立codex/openai-personal-agent-20261106组合，保留所有祖先。根状态文档保留最新软件状态，网络历史保留并服从后续物理重启澄清。修复邮件／日历源内容指令误判、旧assistant回执兼容、报告核验语义及Goal前缀误匹配；新增4回归。1949后端／328前端、类型／生产构建／Ruff通过；浏览器实际先拒绝来源指令，再改已有Work目标并显示文件核验，控制台无错误。新费用调用0、无CI、未更改Pi现场网络。完整证据及即将记录的合并回执见[本轮QA](output/qa/2026-11-06-openai-agent-merge/verification.md)。后续继续默认OpenAI和真实浏览器／computer use接入。

## 2026-11-06 OpenAI default and general browser milestone

User asked to review/fix/merge pending GitHub work, broaden toward Dot/Grok Bot/Muse and shopping/travel/computer use, default to OpenAI, then selected general browser first without fixed websites. PR93merged73/87/88/89-92after source-instruction, old-receipt and misleading-result fixes; reviewed tree matches main.

Implemented native Responses computer protocol, fresh browser executor, typed actions, owner-selected public sites/screen sharing, actual screenshots, explicit state continuation and normal stop recovery on existing jobs/permissions. Added OpenAI Responses text/default configuration and protected existing-key references; no silent Qwen fallback. Refreshed primary-source research and documented authenticated-account/payment/interactive-takeover gaps.

Full feature backend1991/frontend330, subsequent33configuration/OpenAI/computer and95browser/job checks, typecheck/build/Ruff passed. Real Mac Chrome shopping/flight/public catalogue/stop cases and shared desktop/phone UI passed; planning remained scripted. Pi initially hit Chromium Unix-socket path length; private short scratch fixed it without disabling sandbox. A later connection loss produced no success receipt; owner unplugged/reconnected. Host/data/source were verified,20-file stopped backup copied and verified on Mac, source3ffb857activated with old release retained. Pi then passed actual shopping/flights/stop cases under bounded NoNewPrivileges units. No real orders/bookings or paid inference.

Mac normal8831/5190is configured and Pi8891relay/device UI was verified with Alice. Pi OpenAI model catalog403unsupported-region is shown explicitly and cloud requests disabled; MacGET200is not live inference acceptance. Red-LED diagnosis stayed paused. Existing account/data, applications, network configuration and wake weights preserved; no native package rebuild or human voice claim.

Source pushed, draftPR94created through authenticated browser after connector transport failure/local PAT write limitation. Final docs/QA/handoff, local links and publish scope were checked; final remote HEAD readback is retained in the publication receipt. Evidence: output/qa/2026-11-06-openai-agent-merge; private receipts/screens/backups under ~/.config/desk-companion/openai-computer-use-20261106. Next: one owner-started live public-browser task with actual usage and output verification; old paid budgets remain closed.


## 2026-11-07 Pi -> owned VPS -> OpenAI

Owner first asked for VPS-backed real merchant/payment/ticket/takeover work, selected JD/Taobao, then explicitly prioritized Pi OpenAI connectivity. Read focused entry/contracts/current source and official documentation; real-account findings were recorded without claiming implementation.

VPS TLS/unauthenticated401passed. Pi's initial forward was rejected by the existing per-key discard-port restriction. Replaced only that outbound target with api.openai.com:443, preserving key identity, restrict/forced command and management reverse grant. Added two bounded loopback Pi services and explicit OpenAI-only transport selection to text/computer/Realtime; no key copied to VPS, no TLS bypass or general proxy changes. Fixed the real websockets Host-without-default-port compatibility issue.

Actual Pi model-list200with96models and configured IDs; actual Realtime session.created for gpt-realtime-2.1and normal close. No audio/response.create/paid inference.357cross-provider regressions,14final bridge checks and Ruff passed.21-file stopped backup copied/rehash-verified on Mac; source9625f137and284runtime files activated with previous environment/source retained. Normal text/voice/computer configured, owner identity retained, background generation off. Actual Pi UI shows Alice, enabled voice and unchecked wake; old region notice removed. Mac viewer relay was restarted, independent of Pi's permanent OpenAI services. No physical reboot or power investigation.

Evidence: output/qa/2026-11-07-openai-vps; private SSH/probe/backup/readback files under ~/.config/desk-companion/openai-vps-20261107. Source publication extends the existing independent OpenAI/browser review, with remote head verification. Next is real JD owner takeover/login and deliberate return to Alice; transactions and paid inference still require their concrete inputs/authority.


## 2026-11-07 Live OpenAI commerce/travel/mail tests and Pi fixes

Owner requested real tests beyond office apps, approved a fresh USD1 ceiling and one harmless message to their own test mailbox. Ran31actual GPT6.1Sol generations on Pi through its owned VPS; conservative accounting USD0.37970163, every receipt reconciled and the durable ledger closed. No old budget reopened, CI or hardware/power investigation.

Real-model controlled browser work passed cart preparation and changed price/quantity/coupon/shipping with explicit stored-state continuation, flight comparison including baggage/fees/next-day arrival, separately initiated calendar-tool followup with timezone conversion/approval/idempotence, and cancellation during a provider response. Real JD reached verification; Cathay failed initial load. FYP's adversarial email draft stayed bound to owner fields. Exact draft sent once using Codex Gmail and independently read back in the owner's inbox; this is connector-assisted delivery, while native FYP mail remains unconnected. No order, booking, payment or ticket occurred.

Fixed actual API JSON-mode and pointer-modifier mismatches; navigation/capture/input races and stored-state filtering; bounded initial-load diagnostics; misleading calendar local-time/reminder schema; lost/stale usage receipts after cancellation. Background writes remain blocked. The test-only folder fixture uses a stable clock after retained DB timestamps exposed a host wall-clock jump during the full suite. Final2036backend/330frontend, types/build/Ruff and actual Pi browser-scope/free-shopping regressions passed. Failed intermediate live cases remain in private evidence.

Source d40457fe activated on Pi after a stopped/checkpointed21-file backup copied/verified on Mac and288source/asset checks. Two interrupted management transfers were reconciled before switching the active release. Owner data/keys, schema, Alice, wake assets, office executors and provider environment preserved; normal readiness and exact frontend read back, no model call during deployment. Mac normal service/native builds were not changed.

Updated product, research status, browser/VPS/application/maintenance/delivery contracts, decisions, entry and handoff. Public evidence: output/qa/2026-11-07-live-agent-eval (sanitized results, fictional screenshots, runtime receipt). Private raw reports, closed-ledger receipt, exact email delivery and backup: ~/.config/desk-companion/live-agent-eval-20261107. Publication is a separate receipt. Next: implement owner takeover/return for the existing generic browser job; real mailbox/account/transaction and autonomous voice acceptance stay open.


PR94 closeout: published reviewed head7043510a, marked ready and merged asa9fb6da; fetched remote main and verified exact whole-tree equality. Final administrative documentation records this result; deployed code remainsd40457fe. No CI. See the dated publication receipt.


## 2026-11-10 Folder-job restart clock

- **目标：**修复 main 上 `test_restart_runs_only_the_approved_folder_job` 在当前日期返回 `expired` 的问题，并确认测试不随真实日期失效。不改真实用户的期限，不调用付费模型。
- **阅读：**AGENTS、handoff、product 当前要求、decision-log 2026-11-06/07 决定、`test_folder_jobs.py` 全文、`jobs.py` 批准/过期/执行、`create_app` 与 `Store.clock` 默认值、文件夹执行器、电脑作业重启测试和期限说明。未重读全部历史 Markdown。
- **完成：**重启后的应用改为使用原 `store.clock`。生产作业期限本来就只用这一时钟；失败来自测试里的第二次 `create_app` 省略了它。检索了其它“注入固定时钟后再打开同一存储却不传时钟”的测试，没有第二处。`::ffff:93.184.216.34` 的公网单播失败未改。
- **验证：**文件夹作业 11 项通过；libfaketime 把系统时间固定在 2035-06-01 UTC 后，文件夹与电脑作业 50 项通过。省略时钟的对照脚本在真实当前时间得到 `expired`。安装前端依赖后的后端全套为 2035 通过、1 失败（预先存在的 `::ffff:93.184.216.34` 公网单播检查）。详见 [QA](output/qa/2026-11-10-folder-job-clock/verification.md)。无 CI。
- **剩余：**产品下一步仍是现有浏览器作业中的拥有者接管与交还。公网单播的 IPv4 映射地址检查仍失败。

## 2026-11-07 · Later ask re-shows the verified Work result

- **目标：**改口已经在同一条对话显示一项已核验离线结果之后，拥有者稍后在同一条对话问起这项工作，再次看到同一份 Markdown。不第二次调用离线执行器，不调用提供商。#89–#92 已在 main，不重开。草稿 #73、#87、#88 不动。#94 已由 main 合并，本切片不重开它。
- **完成：**`parse_work_followup` 只认封闭问法。同一条对话里已有 `verified` + `byte_readback` 的回复时，再次读取那一个文件。未核验、失败和中断都不是成功重显。另一个登录打不开这条对话。配对设备是 403。Full access 不产生作业或建议。同一操作号和流式关闭沿用既有回执。
- **验证：**合并 main 之前：`uv run --no-sync ruff check` 通过。对话测试 68 项通过。整合验收 7 项通过。全量 `python -m pytest -q` 为 1956 passed、1 failed；失败项是既有 `test_public_unicast[::ffff:93.184.216.34]`。前端 `npm test` 为 328 passed，`tsc --noEmit` 通过。付费调用 0，无 GitHub Actions。记录见 [QA](output/qa/2026-11-07-conversation-work-reshow/verification.md)。
- **剩余：**后一轮提问不会继续这项工作。真实账号、支付和付费比较仍分开。下一步是 #96：拥有者明确要求继续同一项 Work，仍离线且不调用提供商。

## 2026-11-07 · Explicit continue advances one verified Work run

- **目标：**已核验报告出现在同一条对话之后，拥有者明确要求继续这项工作。既有离线执行器只推进这一次，不调用提供商。#89–#92 已在 main。本分支叠在 #95 上。草稿 #73、#87、#88 不动。#94 已由 main 合并，本切片不重开它。
- **完成：**`parse_work_continue` 只认封闭说法。一项当前工作时推进这条对话已经显示过的运行；多项必须写出运行编号。同一操作号最多推进一次。提交前中断可以重试一次。结果未知时用同一操作号恢复且不第二次推进。已结束或已取消的运行有明确回复，不会重开。另一个登录打不开这条对话。配对设备是 403。Full access 不产生作业或建议。
- **验证：**合并 main 之前：`uv run --no-sync ruff check` 通过。对话测试 79 项通过。整合验收 7 项通过。全量 `python -m pytest -q` 为 1967 passed、1 failed；失败项是既有 `test_public_unicast[::ffff:93.184.216.34]`。前端 `npm test` 为 328 passed，`tsc --noEmit` 通过。付费调用 0，无 GitHub Actions。记录见 [QA](output/qa/2026-11-07-conversation-work-continue/verification.md)。
- **剩余：**一步之后如果运行仍未结束，下一次明确要求还不能再推进一步。真实账号、支付和付费比较仍分开。

## 2026-11-07 · Sync main after #94 into the re-show branch

- **目标：**#95 在 #94 合并进 main 之后不能合并。用普通合并把当前 `origin/main` 带进 `cursor/conversation-work-reshow-verified-b9a2`，保留后一轮重显，并保留 #94 的浏览器／VPS 变更。不强制推送，不重写已推送历史，不合并 PR。
- **完成：**冲突只在 `AGENTS.md`、`START_HERE_NEXT_CHAT.md`、`handoff.md`、`research/personal-agent-research-index.md`、`work-log.md`。`text_ai.py` 和 `decision-log.md` 自动合并。重显仍把当前对话传给 `ConversationWork.turn`。OpenAI 默认与 #94 记录保留。草稿 #73、#87、#88 未动，#94 不重开。
- **验证：**`ruff check` 通过。对话与整合验收 75 passed。全量后端 2042 passed、2 failed。失败项是既有 `test_public_unicast[::ffff:93.184.216.34]`，以及 `test_restart_runs_only_the_approved_folder_job`。后一项在当前 `origin/main` 上同样失败，测试文件与 main 无差异。前端 `npm test` 330 passed，`tsc --noEmit` 通过。付费调用 0，无 GitHub Actions。记录见 [QA](output/qa/2026-11-07-conversation-work-stack-sync/verification.md)。
- **剩余：**#96 还要用同样的普通合并接上更新后的 #95。Codex 的合并顺序仍是 #95 然后 #96。

## 2026-11-07 · Sync the updated #95 branch into the continue branch

- **目标：**#96 叠在 #95 上。把已经同步 main 的 #95 用普通合并带进 `cursor/conversation-work-continue-once-51ee`。保留明确继续这一步，保留 #94 记录。不强制推送，不改 PR 基线，不合并 PR。
- **完成：**冲突仍只在 `AGENTS.md`、`START_HERE_NEXT_CHAT.md`、`handoff.md`、`research/personal-agent-research-index.md`、`work-log.md`。继续请求仍走 `parse_work_continue` 和一次 `advance_one`。状态提问仍只重读。OpenAI 默认与 #94 记录保留。草稿 #73、#87、#88 未动，#94 不重开。
- **验证：**`ruff check` 通过。对话与整合验收 86 passed。全量后端 2053 passed、2 failed。失败项与 #95 同步后相同，且文件夹重启失败在 `origin/main` 上同样出现。前端 `npm test` 330 passed，`tsc --noEmit` 通过。付费调用 0，无 GitHub Actions。记录见 [QA](output/qa/2026-11-07-conversation-work-stack-sync/verification.md)。
- **剩余：**Codex 先合并 #95，再合并 #96。一步之后仍未结束的运行还不能接受下一次明确离线单步。京东账号接管不在这个栈里。

## 2026-11-10 · Second continue while the Work run is still open

- **目标：**#96 之后，同一条对话里的下一次明确继续只在该运行仍开着时再离线推进一步。已结束、已取消、已失败或已过期保持关闭，不新建作业或建议。
- **完成：**仍由 `ConversationWork` 对既有 `AgentRunService.advance_one` 每次调用一次。没有请求变更时，第一次继续仍结束运行。已请求的变更让第一次继续停在复核，决定之后下一次再推进一步。同一操作号不推进两次。中断、未知结果和流式关闭沿用原恢复。多项当前工作仍要运行编号。配对设备 403。另一个登录打不开这条对话。
- **验证：**`ruff check` 通过。对话与整合验收 93 passed。全量后端 2060 passed、2 failed。失败项是既有 `test_public_unicast[::ffff:93.184.216.34]` 和 `test_restart_runs_only_the_approved_folder_job`。前端 `npm test` 330 passed，`tsc --noEmit` 通过。付费调用 0。无 GitHub Actions。记录见 [QA](output/qa/2026-11-10-conversation-work-second-continue/verification.md)。
- **剩余：**Codex 按 #95 → #96 → 本 PR 合并。京东账号接管不在这个栈里。

## 2026-11-10 Owner takeover and return on the same browser job

Paused the existing computer-use job at a login, SMS/OTP, captcha, or payment wall instead of opening a second job. Only the admitting owner can take over and hand it back; both calls are operation ids. A lost response is not success. Return restores that job's browser state. Success after a wall needs read-back and evidence the wall is gone. Expiry and cancel during takeover stay terminal. Alice does not type or store a password, code, or card.

Offline fixture pages and a fake browser driver. No live JD, paid model, Pi, or VPS change. Local test counts are in [QA](output/qa/2026-11-10-owner-takeover/verification.md). Next: a live JD owner pass only under a newly scoped session.


## 2026-11-10 Owner-approved memory follow-up

- **Goal:** Choose one personal-agent slice that does not overlap the open browser-takeover, conversation-Work, folder-clock, or Alice-home PRs, and implement it offline.
- **Choice:** A saved memory can be raised once at a local time the owner approves. Quiet hours and proactive-reminders-off hold that same follow-up. Forgetting the fact cancels it and keeps the wording out of the notice. Task follow-ups already exist; this does not add a second task system.
- **Done:** `desk/memory_followups.py`, Memory page prepare/approve/dismiss, behavior tests, contract, decision, and handoff. `runtime.py` and `app.py` only register the service.
- **Verification:** Memory follow-up pytest 9 passed. Frontend `npm test` 331 passed, 0 failed. `tsc` and Vite build passed. Ruff on backend, scripts, and tests passed. Full backend pytest 2043 passed, 2 failed: the known `test_public_unicast[::ffff:93.184.216.34]` and `test_restart_runs_only_the_approved_folder_job`. Chrome saved a fact, prepared a follow-up, approved it, and dismissed it. No paid call.
- **Remaining:** One approved check-in that cites several due memories, still without a model, a second scheduler, or a mailbox. Browser takeover stays in its open PR. Evidence: [QA](output/qa/2026-11-10-memory-followup/verification.md).

## 2026-11-10 Morning check-in for several memory follow-ups

- **Goal:** One owner-approved morning check-in gathers several due memory follow-ups into a single notice, citing each still-active fact. Reuse the follow-up tick. No model, mailbox, or second scheduler.
- **Done:** The memory follow-up service now holds covered follow-ups and publishes one notice at the approved minute. Forgotten and expired facts are omitted, including on a delivery retry. Approval, revision, and dismiss use operation ids. The Memory page prepares, approves, and dismisses the check-in. The always-on display does not speak the facts.
- **Verification:** Morning check-in pytest 12 passed, and the existing 9 follow-up tests still passed. Frontend `npm test` 333 passed, 0 failed. `tsc` and Vite build passed. Ruff on backend, scripts, and tests passed. Full backend pytest 2055 passed, 2 failed: the known `test_public_unicast[::ffff:93.184.216.34]` and `test_restart_runs_only_the_approved_folder_job`. Chrome saved two facts, prepared one check-in that cited both, approved it, and dismissed it. The dentist follow-up minute landed on 09:09 rather than 09:00; both times were still before the 09:30 check-in. No paid call.
- **Remaining:** Merge the single-memory follow-up first. Browser takeover stays in its open PR. Evidence: [QA](output/qa/2026-11-10-memory-morning-checkin/verification.md).


## 2026-11-11 Grok integration review and repairs

Owner asked to review, fix and merge all new Grok work. Pinned24open PRs (23Grok plus Alice97) and main855e60ee; built an isolated integration from97, retaining all stack heads with ordinary merges. Existing active/recovery worktrees, Mac/Pi runtimes, A3resources and paid ledgers were preserved.

Repairs cover attachment routing, private-goal visibility, completed/scoped reply obligations, private endpoint/transaction/replay checks, dynamic memory notices, purchase target/version/original-price comparison, durable pre-dispatch Work reservations, truthful takeover capability and login-link classification, stale trip synchronization and DST validation. New forms moved into existing optional tools; no home/composer clutter restored. Four source-string tests for obsolete labels were removed, with actual route/render/state tests retained or added.

Initial backend2319passed/2staleassertions; final full backend2342passed/0failed. Final narrow mapped-IP change then passed81transport tests; installed Python3.12.13 seven-case function check passed (the older3.12.3 contributor failure was not reproduced on the patched interpreter). Frontend374passed; typecheck/build, Ruff and diff checks passed. Browser actual chooser/upload/mocked-response, held-choice approval and changed assumption,1440×1000desktop and393×852/320×740phone passed without app exceptions, final HTTP failures or horizontal overflow. The first test harness used an unallowed8834origin and was corrected to the existing allowed8832port; no product origin restriction was weakened. Installed Chrome used because Playwright's bundled headless-shell executable was absent; no browser dependency was installed.

Read scopes, exact heads, findings, screenshots and remaining gaps are in [review QA](output/qa/2026-11-11-grok-review/verification.md). No CI, live provider spend, external communication or runtime deployment. The next implementation is actual owner-controlled browser takeover on the existing job; offline state transitions do not constitute real merchant login, payment or ticketing. Remote merge receipts are added after actual GitHub confirmation.


Publication closeout,11November: [PR121](https://github.com/tantalum666/FYP/pull/121) merged reviewed6ffda6abinto main44185f7a; exact tree comparison passed. All24original PRs confirmed merged and the open-PR list was empty. Native stacked PRs96/99used the official asynchronous API;105used a verified non-force fast-forward after its two async attempts explicitly failed. [Receipt](output/qa/2026-11-11-grok-review/publication.json). Current runtime remains unchanged; no CI or model spending. This follow-up records actual publication and updates continuation pointers only.


## 2026-11-13 Alice natural motion

Goal: make Alice visibly respond and move without changing her model or the established mobile-first composition. Added a small pure pose module and state-only activity bridge, integrated into the existing renderer/AssistantPanel, plus accessible silhouette hello. Preserved current output-meter mouth, frame/DPR caps, spring bones and suspension/disposal. Existing licensed model SHA256 unchanged.

Actual verification:377frontend tests, types/build; desktop1080×900 and phone393×852/320×740; greeting/tap, text thinking, synthetic voice/mouth, navigation pause, live reduced-motion switching, touch and Enter. Zero app exceptions/failed responses in final acceptance; no horizontal overflow. Actual rig/browser inspection fixed torso intersection and clipped waving fingers. Private real screenshots/recording and scripts are in ~/.config/desk-companion/alice-motion-20261113; public [QA](output/qa/2026-11-13-alice-motion/verification.md) and reading record distinguish mock voice/provider from actual rendered behavior.

No CI, model spending, microphone/camera access, new dependency, production database/configuration change or Pi/native rollout. Avatar/home/resident/provenance contracts and root current pointers updated. Next: carry the verified presentation into an explicitly scoped normal runtime rollout; larger personal-agent account takeover work remains the previously recorded next software capability.


Motion publication: source659403c2matched [PR123](https://github.com/tantalum666/FYP/pull/123), open/unmerged. [Receipt](output/qa/2026-11-13-alice-motion/publication.json). Isolated animation preview and actual phone recording available; no runtime/native/Pi activation, CI or paid generation.


## 2026-11-13 Alice reversed-hand correction and three-end rollout

- **Goal:** fix the owner's reversed-palm and stiffness findings and deliver beyond the phone preview. Focused reading and actual scope are in the [reading record](output/qa/2026-11-13-alice-motion-repair/reading-record.md).
- **Implemented:** both-hand anatomy correction,4.8second staggered greeting, quieter wrist/shoulder timing and rig-derived finger relaxation. Shared calibration avoids duplicating a fake test rig. Original Alice/model/size/feet and A3 preserved. Source c65ac229, continuing PR123.
- **Verified:**379main frontend and358compatible frontend tests; types/build; two real-model anatomy regressions; browser palm-facing click/return with no console errors; actual native Simulator build/install and recorded initial greeting/return. No paid voice, physical iPhone, CI or backend changes.
- **Activated:** compatible frontend on original Mac web/data and native app; Pi68-file readback and atomic frontend swap passed with original PID1328/A3/version9/configuration intact. Original frontends retained for rollback. Mac helper's read-only SQLite failure caused a safe rollback; using the application's SQLite runtime/API completed the check, without repairing/replacing the database.
- **Not accepted:** physical Pi kiosk opened but relay/VNC disconnected during character loading. Mac-rendered device greeting does not prove Pi-local animation or performance. Existing forwarding reconnects normally; power investigation remains deferred.
- **Files/evidence:** [QA](output/qa/2026-11-13-alice-motion-repair/verification.md); private native video/screenshots/manifests at `~/.config/desk-companion/alice-motion-20261113/`. Product, avatar/home contracts, old-QA supersession, decision log and concise handoff/entry updated. One next step: when Pi reconnects, inspect its kiosk renderer and verify physical greeting/idle.


## 2026-11-16 More natural Alice motion and personal-agent status

- **Goal/read:** address stiffness/add actions and audit personal-agent progress; [focused reading](output/qa/2026-11-16-alice-variety/reading-record.md) records selected files and current checks.
- **Changed:** contextual short clips/quiet intervals, four touch responses, shoulder/head/hand coordination, actual-rig explanation-hand bounds, shared visual/input completion and separate animation/physics time. Fixed the phone sequence's dropped click at the quiet tail. No model/size/A3 or core permission change.
- **Validated:**387main/366compatible frontend tests, types/build; desktop1440×900/phone393×852, completed four-response phone loop, actual palms/finger extent/feet, pause, reduced-motion restoration and no relevant console errors. A bounded desktop capture hit a deadline before direct later idle readback; it is retained in QA, not counted as a successful timing sample. Native Simulator rebuilt/installed and actual Mac-backed rendering/idle glance recorded; no new native-touch/physical-iPhone/voice acceptance.
- **Delivered:** original Mac backend PID/data retained;68-file frontend readback, A3/version9/configuration unchanged, previous frontend/hashed assets preserved. Native uses process-only Mac8831for current UI checking; saved origin is absent. Pi relay failed, so no new Pi deployment. Power diagnosis remains deferred.
- **Agent audit:** fresh main/PR and local catalog checks; [status map](desk-companion/docs/personal-agent-status.md) separates real Gmail8November proof, controlled computer-use tests and uncompleted inbox/account/transaction flows. No new private mailbox read, model call, mail send or merchant transaction.
- **Records:** product/avatar/home/delivery/research contracts, decisions and concise handoff/entry updated; private artifacts in `~/.config/desk-companion/alice-motions-20261116/`. Publication follows validation and scope/link checks. One next product step: actual same-browser owner takeover and explicit return.

## 2026-11-16 · Complete deployment, account renewal and managed browser

Owner requested current software on web/native/Pi, Google/Microsoft authorization and further personal-agent execution. Merged PR123 as7d7ab9fa and deployed the complete shared baseline after independent original-store rehearsals and verified stopped-service backups. Mac102→124tables and Pi101→123tables; old table contents unchanged in rehearsal, schema3, A3/version9/keys retained. Native frontend build-info/index matched. The existing Pi relay recovered without network/card/power intervention; resumed partial bundle upload passed complete archive/file hashes before activation.

Owner renewed Mac Gmail/Calendar consent; FYP versions and actual provider GETs verified. Pi's separate Google store remains disconnected. Microsoft personal-account login remained blocked by human verification; no successful FYP registration/grant is claimed.

Inspected official Live delegation, managed Agents and local Codex interfaces. One expressly authorized managed browser session read two public prices and independently matched the catalogue;51.731seconds,4activities, DELETE/GET404. Usage null: entire US$1 reservation retained and budget closed; live cancellation was not tested. Added an opt-in managed public-research adapter on existing JobService, owner/privacy/provider/permission fences, exact origin/auth refusal, bounded lifetime, cancellation/deletion and report hash readback. Default off, no additional dependencies/planner/queue. No automatic voice admission or authenticated merchant/payment/ticket claim.

Validation: baseline2348backend/387frontend; new slice154focused backend/388frontend plus Ruff/types/build and actual desktop/phone UI with MockTransport. Initial registry mismatch and development-origin refusal were corrected without weakening production policy. [QA](output/qa/2026-11-16-agent-runtime/verification.md), [reading scope](output/qa/2026-11-16-agent-runtime/reading-record.md), [execution contract](desk-companion/docs/managed-browser.md), [official research](research/2026-11-16-official-agent-runtime.md). Private deployment/backups/provider receipts remain under `~/.config/desk-companion/agent-runtime-20261116/`. Publication/final feature deployment receipts are appended to QA at closeout. No CI, extra paid request, unspecified send/purchase or card/network changes.

16November follow-up: the owner completed separate Pi Gmail and Calendar consent after relay recovery. FYP account versions and actual bounded provider reads passed from Pi; Mac tokens were not copied. Microsoft remains at human verification.

## 2026-11-16 · Daily voice, proactive work and local camera

Owner added concrete screenshots of spoken title separators and missing HK forecast, plus a request for stronger daily-task follow-up and continuous posture monitoring. Added shared weather_query with real dated HKO results; voice-only title hints, low backend reasoning, retained brief zero-PCM pauses and bounded adaptive playback lead. A3/settings preserved. Added a single compact Alice-home cue on all three UI compositions, reusing task/nudge/posture state and explicit version-checked complete/progress/snooze actions. Late morning opening can catch up; quiet/private/proactivity-off and notice resolution remain.

Added browser-local MediaPipe worker, camera lifecycle above navigation, local per-backend consent, owner-bound landmark lease and source arbitration with the existing device agent. First consent/calibration is followed by automatic recovery. Generated model/WASM assets are pinned/checksummed/ignored; license included; shared dependency directories were not modified. Raw frames/audio are not sent by posture capture. Actual synthetic-camera model flow and physical Mac15-observation check passed; pause released the worker. Independent fixture readback confirmed complete and progress actions. No real posture accuracy/long-term phone or Pi claim.

Full backend2370passed; after final Live changes30voice checks passed. Frontend389passed, types/build/Ruff and rendered desktop/actual phone checks passed within recorded scope. The initial old timing expectation was updated to the new catch-up requirement. New USD0.20/60s synthetic voice round closed at58.493s/estimatedUSD0.11280236 after full usage/cached-token reconciliation. Final attempt read task_details/HKO7days and confirmed A3, but final full speech did not fit the time cap; no listening/latency success claim. Both evaluator failures retained. No more paid calls and no CI.

Current contract: [daily presence](desk-companion/docs/daily-presence.md); [QA](output/qa/2026-11-16-alice-daily-presence/verification.md). Prior PR124 at2f931d1d remains draft; final source/activation/publication receipts are recorded at closeout. Pi kiosk keyring prompt was cancelled via the authenticated owner desktop; no keyring password/security setting changed. Its rendering/relay availability remain a separate device acceptance issue, without resuming deferred power diagnosis.

16November final review: identified the old QA task by its original `qa-task` operation and the acceptance script, paused only that owned fixture through the versioned API, and retained its history. Corrected proactive counts/previews to honor follow-up opt-out and pause; today's summary now omits paused work and carries saved next steps without leaking hidden text. This is separate from marking user work complete. The Pi kiosk uses a distinct private app-only profile with browser password saving/sync disabled to avoid its startup keyring prompt; backend OAuth storage is unchanged.

16November delivery readback: all three application surfaces use2c31f430; Mac/Pi350-file validation, A3/keys/account versions and schema counts preserved. Native rebuilt/launched with matching build-info/index and camera usage description. Final Pi autostart/profile/user kiosk-service activation returned success. Mac's existing08:00/21:00check-ins enabled with quiet hours retained. The one proven historical QA fixture was closed as cancelled, retaining its records; follow-up scope35checks and kiosk profile2checks passed. The owner then explicitly made repeated Pi automatic shutdown the priority. Current power work is waiting for reachable Pi state; no fresh mitigation/diagnostic success is yet claimed. Earlier power deferral is revoked; no new paid calls or CI.

## 2026-11-16 · Fresh Pi undervoltage and reversible reduced-load recovery

Owner prioritized increasingly frequent automatic shutdown, then reported a fresh power-cycle on dormitory Ethernet. Recovered original-key SSH through the retained VPS. Collected fresh boot/PMIC/kernel/logind/policy/USB/filesystem/service evidence: 13 undervoltage episodes by uptime 667 seconds, vendor volatile journal, no preserved previous-boot cause. Stopped only the owned app container/display after confirming zero active jobs; brief API-off comparison followed by supported 1.5 GHz maximum and API restart. No voltage/current, firmware, warning or watchdog override.

Consistent private off-device backup verified all 17 files and SQLite schema 3/123 tables. Enabled/read back bounded persistent journals. Both bounded eight-minute monitors completed; final capped-API interval had 97 samples, 4.92584–4.96738 V, no new kernel undervoltage and unchanged boot identity. Recovery systemd unit verified/enabled; protected files and database still valid. Next-boot/full-load/permanent-fix acceptance remains absent; owner has no alternate supply. Pi display/container remain held, API/relay active. No paid call or CI.

Updated current contract/entry/handoff, decisions, first-boot pointer, daily deployment QA and new [power QA](output/qa/2026-11-16-pi-power-recovery/verification.md)/[restoration notes](desk-companion/docs/pi-power-recovery.md). Private evidence and backup live under `~/.config/desk-companion/pi-power-20261116/`; no private bytes enter Git. Next step is a reliable power/minimum-accessory comparison before sequential workload restoration.

## 2026-11-17 · Restore full Pi performance and test powered-off wake

Owner rejected continued slowdown/disabled Alice and requested automatic restart. Restored original supported 2.4 GHz maximum, disabled recovery cap, removed container hold and restored/restarted app/display configuration. Fixed the discovered session launcher executable-bit failure in source and the installed release. Full-performance and restart receipts obtained, followed by renewed remote loss/undervoltage; sustained operation is not claimed.

Prepared a small optional RTC renewer and systemd service/timer with owned-alarm protection, recoverable mutation, readback and disarm. 10 RTC regressions plus direct-launch test passed; Ruff passed. One-off alarm for 00:04:43 HKT was followed by normal shutdown; no SSH return in the bounded 370-second check. Later boot logs show an intermediate startup around 00:05 and undervoltage at 5.888 seconds before networking. This corrects the initial implication that RTC could not wake. No complete automatic-recovery acceptance. Owner manual replugging is separately recorded.

Prepared and independently compared same-version bootloader configuration images (41 changed bytes, all within config), but wrote no EEPROM. Existing firmware lacks A/B support. With intermediate-boot evidence found, withdrew the proposed EEPROM change/approval. Final periodic RTC activation is still pending reachable Pi state; the 18-attempt activation watcher completed without success. Latest physical-status question is pending, no new unattended action watcher. Preserve original performance on next recovery.

Updated current requirements, handoff/entry, power maintenance notes, decision log and [wake QA](output/qa/2026-11-17-pi-auto-wake/verification.md). Private files: `~/.config/desk-companion/pi-auto-wake-20261116/`. No CI, paid calls, private uploads or firmware flash. Next step is the prepared activation plus advancing-alarm readback when Pi is reachable.

## 2026-11-17 · Conversational browser work and text app-tool reachability

Continued personal-agent software in a new checkout/branch based on PR #124's 50ce8066. Added browser_research draft/status, explicit owner cloud sharing, existing queue approval and verified evidence projection. Recovered one job across interruptions before/after approval, cleared stale cached review replies, preserved cancel/privacy/version fences and kept progress in the same conversation. Fixed the primary text catalog omitting ten already registered software/read tools; no duplicate executor or model loop. Shared compact review/cancel UI and action-neutral recovery wording cover existing layouts.

Final full backend 2,410 and frontend 391 passed; production build/types/Ruff passed. Real Chrome exercised three-pack/HK$43.50 comparison, four-pack/current-price/SAVE10/HK$55.80 continuation, one follow-up task with the observed total, and two-adult/20 kg/HK$2,080/next-day Tokyo flight data. All inventory was fictional and model decisions scripted. Receipt/image/state hashes and SQLite task data were checked independently. Injected lost approval reply recovered with one operation ID/one job, cleared pending state and allowed further chat. English desktop and English/Chinese phone checks passed; no page errors/overflow. Existing first-image 404 and development font-cache 403 were explained; production fonts loaded.

Private artifacts remain in `~/.config/desk-companion/personal-agent-browser-20261117/`. Updated current product/maintenance/copy/browser contracts, capability/research map, decisions and compact handoff/entry. No CI, paid inference, real mail/merchant transaction, grant transfer or Pi change. Fresh Mac health/build-info still reports 2c31f430; this branch was not promoted to normal endpoints. Publication uses a separate stacked PR, with remote receipt added after push. Next: real same-browser owner takeover/return before authenticated commerce.

17 November publication: source d7d2e04b pushed; [PR #126](https://github.com/tantalum666/FYP/pull/126) created as a draft stacked on #124, with the source HEAD verified. Public scope includes code/tests/docs/sanitized QA only. Ordinary runtime remains 2c31f430.

## 2026-11-17 · Live architecture clarification

Answered the owner's framework-reuse question with current source and normal Mac status. Verified gpt-live-1/Responses delegation, local browser enabled and official managed execution off; clarified the remaining execution-layer migration and the actual business purpose of PR #126. Rechecked official Live/Agents/browser-auth documentation, including QR/passkey limits. Updated the architecture research, current product direction and next handoff step to prioritize official authentication/session continuation. No code/config/credential changes, inference, CI or rollout. [Readback and sources](output/qa/2026-11-17-live-architecture/verification.md).

## 2026-11-17 · Official execution becomes primary

Owner requested the official execution path as mainline. Implemented current admission/UI/conversation managed default while keeping legacy hashes/local continuation; explicit disable/no silent fallback. Added RAM-only owner registered-auth input in the existing job with separate account-read grant, current session/version/privacy/provider/task fences and no persisted credentials. Official empty202, stream-reconnect/canonical-turn recovery, one-shot inputs/approvals and deletion readback are tested. No new generic planner/queue or local remote-control framework.

Full backend2,428passed(516.86s), frontend391, build/types/Ruff; actual Chrome desktop/phone auth/resume/result using offline provider, lost phone POST acknowledgement, two bounded SSE reconnections, no duplicate job/input/form, independent evidence hashes and no storage leaks. Initial test schema/type/QA collector issues repaired. New worktree `official-agent-mainline-20261117`, private evidence `~/.config/desk-companion/official-mainline-20261117/`, [QA](output/qa/2026-11-17-official-mainline/verification.md). Source/immutable runtime activation and new paid trial tracked separately at closeout; no old budget reopened. Preserve A3/accounts/data, normal Pi performance and no CI.

Closeout: final source8c67ddbe activated as immutable release on Mac8831; native Simulator built/installed/launched with matching build-info/index and inspected screenshot.367release files and checked backup; A3version9, schema3/124tables, grants/protected files retained. Final lost-provider-auth-reply scope fix passed54focused tests after full2,428. Two Pi relay attempts failed;31-file final delta from2c31f430 prepared, no Pi mutation. [PR127](https://github.com/tantalum666/FYP/pull/127) draft/open; no merge/CI. Fresh budget remains unanswered and no paid calls were made.

## 2026-11-17 · Pi mainline release and persistent RTC renewal

Owner requested Pi deployment and restart repair. Current Pi installed/read back8c67ddbe,367files, Python3.13.5, original schema3/123tables/A3version9/account grants/protected hashes retained; autostart updated. Fresh actual timer was disabled/alarm empty. Enabled program/service/timer and verified180-second lead plus91-second later advancement. A later boot returned same release/2.4GHz/timer active. One normal-poweroff90-second trial returned through intermediate undervoltage, but owner cannot exclude physical intervention; no full automatic-success claim. Physical screen capture failed after renewed relay loss.

Prepared early paired service/timer ordering, caught/rolled back initial implicit-timer cycle on Pi, reproduced it on Linux and verified corrected pair.11local tests/Ruff pass;2Linux graph tests skip on Mac and actual paired/mutated verifier ran on owned VPS without enabling a service. Installer retries only transport failures. See [current QA](output/qa/2026-11-17-pi-mainline-wake/verification.md); private logs/scripts `~/.config/desk-companion/pi-mainline-wake-20261117/`. No CI, paid calls, EEPROM changes or rejected clock cap.

Final Pi wake evidence: corrected pair installed at18:22:13 and persisted across boots; current boot alarm completion4.680s precedes sysinit6.454s. Second controlled observation timed out at220s, followed by owner-reported self-start and authenticated late readback of8c67ddbe. Last prior alarm18:36:18/current boot estimate18:36:28 support delayed recovery through repeated starts. Normal150–180s remaining-alarm wait plus boot/retry time explains visible delay. Repeated undervoltage/intermittent relay remains; stable recovery unaccepted. Raw unsynchronized boot timestamps are qualified. Observers stopped, no new shutdown scheduled, no firmware/performance cap/paid call/CI.

## 2026-11-17 · Replacement power-adapter check

Owner changed the charging head, confirmed button-on, and asked for stability testing. Ran existing telemetry at original2.4GHz limit with Alice kiosk/API/application services active. Planned600s; obtained485s/98samples before SSH exit255.18samples had live undervoltage/throttling; board ADC4.64712–4.93924V,47.7–77.9°C;98API health probes OK. Kernel uptime132.864s warning is newer than monitoring start56.17s. No manual reboot/CPU cap/model call/CI performed. No complete10-minute pass claimed and SSH loss alone not called a reboot. [QA](output/qa/2026-11-17-pi-supply-check/verification.md), private raw measurements `~/.config/desk-companion/pi-supply-check-20261117/`. Monitoring ended; current power chain still needs correction before stability acceptance.


## 2026-11-17 · Selected mail follow-up on shared official agent tools

Owner paused Pi power work, resumed personal-agent software and required a fresh OpenAI architecture audit. New checkout codex/mail-thread-followup-20261117 is based on a88e1a1c/PR127. Audited Live/Responses, hosted Agents, Automations, modern MCP, Gmail MCP preview and Work IQ prerequisites; corrected historical managed-off statements and declared primary text AgentLoop migration debt. No generic planner or schedule framework added.

Implemented selected-thread metadata reads, explicit bounded grant, existing/new TaskService association, revision-safe acknowledgment, stop/expiry/account/privacy fences and coalesced generic notices. Proper same-thread reply uses fresh exact source identity and the reviewed outgoing-mail ledger. Text/Live tools and compact shared review/task UI reuse existing services and refresh. Portable evidence is bounded; portable exports carry no live source grant.

Full backend2,471passed/2Linux-onlyskips in537.56s; frontend393, types/build/Ruff, actual Chrome1440×1000 and Chinese393×852. Synthetic journey verifies one task, new mail evidence, source-bound reply, one provider send after lost acknowledgement, same-key stop recovery and no reads after stop. Final focused checks are in QA. Browser testing caught/fixed duplicate mail panels, false expiration/unsent messaging and stale surrounding recovery banners.

[Contract](desk-companion/docs/mail-thread-followup.md), [audit](research/2026-11-17-official-capability-audit.md), [verification](output/qa/2026-11-17-mail-thread-followup/verification.md). Private fixture databases/scripts/screenshots/logs stay under ~/.config/desk-companion/mail-thread-followup-20261117/. No paid call, real mailbox grant/send, transaction, normal-runtime replacement, native/Pi work or CI. A3/data/grants unaffected. Next: migrate primary text onto official Sessions/functions rather than extending the legacy local loop.

Publication: source924e1987 pushed to [PR128](https://github.com/tantalum666/FYP/pull/128), draft/open, based on127. Final44focused mail tests and393frontend checks passed.518internalMarkdownlinks resolved; changed/new-content credential scan and full diff whitespace check passed. Two new Markdown EOF blanks found during staging were normalized before publication. Private QA API8832/Vite5191 stopped. Recovery AGENTS marker is backed up and routed to this checkout; no other legacy-worktree content changed.

## 2026-11-17 硬件采购、外壳 V2 和定位进度

- 同步老师审核版采购 Excel，首批 HK$1,077.12，合计 HK$1,944.43。随屏视频线和转接头计 HK$0，已替换亚博 IPS 无支架款链接。
- 提供 V2 分件与一体 Blender、尺寸与 Qi 留位说明、模型渲染副本和 ArUco A4 测试页。[交付入口](research/2026-11-17-hardware-progress/README.md)。
- 核对 Excel 数据、预算公式、上传副本几何指纹及资料链接。[本地验证](output/qa/2026-11-17-hardware-progress/verification.md)。实物试装、桌面路线和无线回座待验。

## 2026-11-17 外壳 V3 和 H2D 打印交接

- 交付六面版 Blender 模型及爆炸图，单独导出六块面板和一个 Qi 发射器支架。H2D 打印包只提供七个 STL 和一份包含五块 ArUco 的双色 3MF。五块定位牌总厚 1.4 mm。
- 校验 V3 共享副本和源模型几何指纹、打印包原始字节、STL 按毫米摆放、3MF 五个实体和分色。下一步用学校 H2D 配置切片，确认前板支撑与黑白分配并做试印。[打印入口](research/2026-11-17-hardware-progress/README.md#h2d-打印交付) · [本地验证](output/qa/2026-11-17-hardware-progress/v3-printing-verification.md)。

## 2026-11-18 Proactive assistance, real-provider repair and PR integration

Goal: complete contextual automatic follow-up, adopt current official OpenAI capabilities, review/fix/merge124–128 and preserve a usable new-chat handoff. Implemented bounded changed-source analysis with strict Responses schema/citations, standing read-only follow/stop, pause/dedupe/quiet controls, canonical calendar occurrence projection and shared Alice messages. Retired duplicate advice worker; ordinary text-loop migration remains explicit.

Reviewed all pinned PR heads and integrated125hardware without losing software/history changes. Static ZIP/sevenSTL/five3MFassembly/twelvepart/budget checks passed; physical printing remains open. Real tests found and fixed Responses read and official-browser setup/readiness/control/cancellation/cleanup problems. Six research cases and real-model follow/stop passed; final public-browser price/stock/math result independently matched. All four resources deleted; first failures remain recorded.

Local final backend2,501passed/2Linux-only skips; publication receipt: see [QA](output/qa/2026-11-17-proactive-agent-merge/verification.md). Final focused66passed, frontend393/types/build/Ruff passed; desktop/Chinese-phone scripted journeys passed. NoCI. Batch conservative accounting/reservesUS$4.267201underUS$5, not a verified bill; closed. No real send/order/payment/ticket, no native/Pi promotion or resumed hardware diagnostics.

Saved source, current product/contracts/research, sanitized QA and private raw archive; updated AGENTS/START/handoff and recovery-worktree marker. Private archive: `~/.config/desk-companion/proactive-agent-merge-20261117/`. Normal runtimes/A3/data/account grants unchanged. One next step after merge: promote this reviewed main tree to the normal endpoints and verify version/data/A3/grant parity; then resume the separately documented official text-orchestration migration.

Publication18November: PR129 merged atc51ece41f033bcc74364a0046f5cade9386ea53f. All original124–128 independently report merged=true; main tree75550fed12c54c5112f3fbb1e358e8a9d7affced exactly matches tested42bc01ec. Final backend2,501passed/2Linux-only skips and frontend393/types/build/Ruff. Closeout changes are documentation/receipts only. [Receipt](output/qa/2026-11-17-proactive-agent-merge/publication.json).


## 2026-11-18 Web, iOS Simulator and Pi rollout

Deployed the reviewed GitHub main `c607759e`. Reconciled the complete fetched Git tree and PR 124–130 records. The delivery build matched all 76 previous frontend files. Mac and Pi each verified 386 manifest files and their own private database backup. Upgrade rehearsals retained every existing table and added four. The live A3 selection, cached sample, protected business data and account grant versions passed comparison. Each server independently read Gmail profile and primary Calendar successfully.

The native iPhone 17 Pro Simulator was installed over the previous app and cold-launched against Mac 8831. The Pi kiosk and autostart select the new release, with the actual frame checked. Both servers keep background model research off. The owner deferred the physical iPhone. Microsoft consent and Pi power reliability remain open. The next software task is ordinary text through official sessions/functions. [Reading and verification](output/qa/2026-11-18-three-end-rollout/verification.md) · [release receipt](output/qa/2026-11-18-three-end-rollout/release-readback.json).


## 2026-11-18 Official text Sessions and personal-agent notifications

Migrated ordinary text to the hosted Functions handshake on official OpenAI Sessions. Kept the application's existing permission decisions and receipts for software drafts, outgoing mail and browser admission. Added temporary-session cleanup, unknown-create reconciliation, turn-specific text streaming and bounded function result delivery. Used an isolated HTTP provider and the real Web composer for two related turns with one session and one function receipt.

Applied the always-on article's notification guidance to existing initiative findings. Two fictional quiet-time findings became one notification after restart and could be acknowledged independently in the phone layout. Credentials, production devices and closed test budgets were untouched. [Research](research/2026-11-18-always-on-personal-agent.md) · [local tests and remaining live acceptance](output/qa/2026-11-18-official-text-sessions/verification.md).

[PR 132](https://github.com/tantalum666/FYP/pull/132) publishes the migration and its local acceptance record on top of the deployment handoff in PR 131.

## 2026-11-18 Real GPT‑6.2 Sol clock and Singapore comparison

The normal Mac configuration and the first request both identified GPT‑6.1 Sol. The first create was rejected on a spending-limit parameter with zero matching sessions. After the owner's model and local-budget selection, the public catalog and the real session independently confirmed GPT‑6.2 Sol. One clock function, two completed root turns, 30,476 tokens and confirmed DELETE/404. Only the two newly needed budget-guard regressions ran. No production deployment. [Live QA](output/qa/2026-11-18-live-text-clock/verification.md) · [sanitized receipt](output/qa/2026-11-18-live-text-clock/receipt.json).

## 2026-11-18 Production Web/native 6.2 Sol and a deferred Pi package

Read both review/verification articles against the global rules and verified updated instruction discovery across projects. Promoted the 6.2 Sol deployment to Web and native Simulator, preserving original data, Google grants and A3. Verified actual OpenAI hosted-browser routing with independently checked public content and deletion readback. The original Pi relay was unavailable and the owner deferred the device. Built and checksum-verified its release ZIP. [Release record](output/qa/2026-11-18-sol62-deployment/verification.md) · [receipt](output/qa/2026-11-18-sol62-deployment/release.json).

## 2026-11-19 · Alice shopping and flight quotes

Implemented public quotes on the official GPT‑6.2 Sol hosted route and existing conversation approval. The real two-pack Wellcome promotion resolved to HK$34 before delivery. Two real airline lookups recorded an absent offer. Independent carrier pages showed dated advertising minima. Scoped readback fixed a lost quote on follow-up. The corrected real text turn identified the prior shopping price and unknown fees. Fourteen distinct local regressions, desktop/mobile browser journeys and an isolated native iPhone Simulator card-to-Safari-to-chat journey were checked. Nine provider sessions returned 404. The HK-day Mac ledger recorded US$8.96. The normal Web service was found down and restored on its existing release. Candidate source `48aec0e6` is on [PR 134](https://github.com/tantalum666/FYP/pull/134), on top of PR 133. A live hosted, dated fare including the requested baggage remains open. [QA](output/qa/2026-11-19-shopping-flight/verification.md) · [receipts](output/qa/2026-11-19-shopping-flight/receipts.json).

## 2026-11-19 · Reconcile the spending guard and ship connector-based flight search

Resolved the discrepancy between platform reporting and local reservations. Preserved missing-cost exposure, corrected identifiable historical records, and added an operator statement import, dated fleet split and explicit Diagnostics labels. The actual FYP GPT‑6.2 Sol route produced an owner draft from a Chinese message and called the real Kiwi.com flight-search MCP on separate, approved jobs. UO628 was HK$2,006 with one checked bag on the requested date. The supplier omitted weight, seller verification was gated and no order was placed. Validated scoped consent, fee and currency handling, late usage, missing usage, cleanup, desktop and phone flows. Promoted `85e6aa94` to normal Web and native Simulator, checked A3, data, accounts and diagnostics, and retained a portable package for the deferred Pi. [QA and remaining boundary](output/qa/2026-11-19-flight-ledger/verification.md) · [readbacks](output/qa/2026-11-19-flight-ledger/receipts.json) · [PR 134](https://github.com/tantalum666/FYP/pull/134).

## 2026-11-19 · Assess owner-authorized card payments

Verified the purchase flows documented by Grok Bot, OpenAI dot and Meta Muse. Link publishes an SDK a third-party assistant can use with customer OAuth, a scoped spend request and wallet approval. The hosted guide and the FAQ list different supported markets and both omit Hong Kong. Visa and Mastercard have separately documented partner transactions in Hong Kong. The official Link SDK 0.2.0 ran in FYP's Python environment against an isolated HTTP mock, including a stable key on retry and an unapproved purchase that ended in denial. This is a feasibility finding. Product payment authorization, production wallet access and merchant settlement remain pending. Updated the research index and handoff. [Primary sources and verification](output/qa/2026-11-19-agent-wallet-feasibility/verification.md).

## 2026-11-19 · Verify sandbox card and Link merchant checkout

Created an isolated test merchant. Standard test Visa and sandbox Link buyers completed separate two-item HK$34 Checkout orders. The provider reported the respective methods as card and link. A separate direct API fixture passed and the decline fixture received zero. A read-only operator command verified existing Checkout, PaymentIntent and captured Charge records. The local merchant pages and simulator data stayed isolated from the normal product. The Wallet device flow received no consumer authorization. Documented Shopify and WooCommerce merchant testing, Duffel flight and stay fixtures, and Booking.com accommodation payment requirements. No real order, flight or money was involved. Updated product, the research index, decisions and handoff. [QA](output/qa/2026-11-19-test-checkouts/verification.md) · [receipts](output/qa/2026-11-19-test-checkouts/receipts.json).

## 2026-11-19 · Verify WooCommerce guest checkout and account requirements

Created an isolated self-hosted WooCommerce shop. Its Store API accepted two test stationery packs and returned paid guest order 13 at HK$34. A separate merchant order lookup and Stripe test-mode intent and charge lookups verified the amount, currency and capture. The temporary sandbox key needed a gateway supporting manual test credentials. The active gateway was Payment Plugins for Stripe. The FYP consumer wallet grant remained pending owner action, and ticketing still needs a Duffel developer test token. No live charge, shipment, flight booking or production promotion occurred. [QA](output/qa/2026-11-19-woocommerce-guest/verification.md) · [receipts](output/qa/2026-11-19-woocommerce-guest/receipts.json).

## 2026-11-19 · Deploy the retained Pi release and verify Duffel registration

Installed `85e6aa94` on the original Pi from `c607759e`. Verified 406 files, the database migration and backup, A3, Google provider reads, persistent startup and the 1280 × 720 Alice home. The startup frame showed a low-voltage warning. Paid OpenAI calls during deployment were zero. The separate official Duffel signup check found 32 incorporation options, with Hong Kong and mainland China absent. Flight order acceptance awaits supplier-authorized sandbox access. [Evidence](output/qa/2026-11-19-pi-release/verification.md) · [receipts](output/qa/2026-11-19-pi-release/receipts.json).

## 2026-11-19 · Replace the blocked flight sandbox

Used the free, keyless LetsFG sandbox for one HKG–HND itinerary. The accepted test booking captured HK$34 and produced a simulated PNR. A duplicate submission reopened the same record. A second booking declined a rise to HK$35.43 and the provider confirmed release of the hold. Both final records passed independent GETs using a small FYP verifier. Confirmed that Singapore Airlines offers an airline-operated flight-booking sandbox and checked the registration fields and API key requirement. Normal-runtime privileges, model budgets and deployment were outside this check. [Provider receipts](output/qa/2026-11-19-flight-booking-sandbox/verification.md).

## 2026-11-19 · Complete the native Alice test booking journey

Implemented conversational LetsFG quote, explicit amount-bound owner actions, status and receipt retrieval. The iPhone 17 Pro Simulator showed HK$34, acquired an order only after the first tap, requested HK$36.25 separately and returned PNR 5SMZA7. Independent GET matched the capture. The same conversation reopened it after a backend restart with zero additional orders or model requests. Kept the first transient quote error and the timed-out fast rehearsal with its released hold. Updated the normal local backend, simulator and handoff. No real card or airline ticket. [QA](output/qa/2026-11-19-alice-flight-conversation/verification.md) · [receipts](output/qa/2026-11-19-alice-flight-conversation/receipts.json).

## 2026-11-19 · Verify ordinary shopping from the native simulator

Two HK$17 stationery packs and HK$8 delivery were quoted at HK$42. The checkout shipping rate then increased to HK$12. Two separate on-screen decisions produced Woo guest order #17 and one Stripe sandbox capture of HK$46. Independent Woo, PaymentIntent, Charge and same-chat reads matched. Restored the HK$8 rate. Tested final gateway increases and decreases, and preserved the previous flight workflow. The native app and shared backend were promoted with verified backups. [Device and payment evidence](output/qa/2026-11-19-alice-shopping-conversation/verification.md) · [contract](desk-companion/docs/conversation-shopping.md).

## 2026-11-20 · Test overseas shopping and independently verify a full refund

Submitted and email-verified the authorized eBay Developers application. eBay returned a review wait of at least one business day in the usual case. Started the authorized Amazon Pay test buyer from its US$14.30 demo cart. Email verification is pending. Verified that the existing US Stripe test merchant supports Amazon Pay and opened one US$1.00 tissue checkout at the actual wallet login. An independent US$0.75 Visa control produced a captured Charge and a single successful full Refund nine seconds later. Added optional full-refund verification to the existing read-only operator CLI, with targeted mismatched and nonterminal cases. Zinc allowed queue cancellation and rejected cancellation after simulated retailer placement. Ordinary shopping, eBay buyer/seller cancellation, and Amazon's pending buyer verification have distinct receipts. Updated project guidance, decisions, research, handoff and QA. [Evidence](output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md) · [structured results](output/qa/2026-11-20-overseas-shopping-sandboxes/receipts.json).

## 2026-11-20 · Complete the Amazon Pay sandbox purchase and refund

Verified the buyer after the owner entered Amazon's email code. Reused the same login to complete the official KitchenSmart US$14.30 demo and the original FYP US$1.00 pocket-tissue checkout. The merchant created one full Amazon Pay refund 73 seconds after capture. Successive reads returned pending and then succeeded, and the hosted receipt showed zero adjusted total. Fixed the provider-observed Charge and Refund identifier mismatch in the read-only command. Two new regression checks, the affected card compatibility check, Ruff and an actual terminal receipt read passed. The demo's signed-in Orders label did not open a cancellation action. A fresh eBay sign-in reported pending approval. Updated the provider records, product, research index, decisions, entry point and handoff. [QA](output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md) · [Stripe wallet receipt](output/qa/2026-11-20-overseas-shopping-sandboxes/amazon-pay-full-refund.jpg).

## 2026-11-20 · Reconcile the payment methods used by Alice and the merchant tests

Reopened the two original Stripe records. The HK$34 hosted payment used Link Checkout and the US$1.00 tissue payment used Amazon Pay. Compared the native Woo receipt with the deployed fixture selection. The FYP consumer wallet reported no grant. Renewed its payment-only device request for the already authorized sandbox test. Verified the regional scope in Link's FAQ and hosted SDK guide. Both omit Hong Kong and mainland China. No new charge or spend request was created. [Wallet evidence](output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md#link-checkout-and-the-delegated-wallet).

## 2026-11-20 · Connect the FYP Link Agent Wallet and submit its first test spend

Read the saved consumer grant after owner confirmation. A dedicated hosted Checkout quoted one pack of tissues for US$1.00. Captured the server's HTTP 401 for the payment-only scope. The owner subsequently granted the official profile-read scope, and Link accepted the one-time test spend under the same case key. Its approval page requested a mobile app or passkey. The authenticated profile retains the rotating refresh credential. The client's read-only approval-policy query returned HTTP 403. Updated the product, decisions, handoff, provider QA and receipts. The merchant remained unpaid at this observation. [Wallet and merchant evidence](output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md#link-checkout-and-the-delegated-wallet).

## 2026-11-20 · Confirm the 180-day recurring Link test authorization

Reopened the owner-approved US$500 monthly, 180-day test authorization. Added the US$10 per-checkout guard for the FYP merchant and used it on the existing US$1 tissue order. Link issued a recurring test virtual card. Stripe rejected the entered card number and a second issuer read failed its checksum independently. Cleared the form and removed the protected credential files. Stripe independently returned zero matching PaymentIntents for the unpaid order. Link accepted the blocked outcome report and retained the recurring approval. The redundant one-time request was canceled. Local coverage added the exact order ceiling, merchant and currency binding, repricing, duplicate payment attempts, scope, expiry and credential format. Updated the current entry, product, handoff, research, decisions and QA. [Acceptance](output/qa/2026-11-20-overseas-shopping-sandboxes/verification.md#approved-recurring-test-allowance).

## 2026-11-20 · Trace the Link fixture to its source

Verified the official package hashes. Compared one raw issuer response with the official Python SDK and the full public test-mode example from the CLI release. Both independent checksum implementations rejected it. A public-only JS CLI replay preserved the same value. Reopened the original unpaid checkout and independently found zero matching PaymentIntents. Reproduced and fixed the local refresh-scope parser. The same saved grant then read back as approved. Unified one-time and recurring credential checks and replayed the affected one-time adapter with public fixtures. Eight new targeted cases and one affected compatibility check passed. Updated the entry, product, wallet research, prior acceptance, decisions and handoff. [Report](output/qa/2026-11-20-link-wallet-diagnosis/verification.md) · [Public reproducer](output/qa/2026-11-20-link-wallet-diagnosis/reproduce_public_fixture.py).

## 2026-11-21 · Submit the eBay rejected-registration review

Checked the portal and the registered mailbox. The original activation was rejected. Submitted the owner-approved project use case through the designated support form with owner-assisted verification. The owner observed success or a reference and the operator has no case number. A separate read of the US test merchant's Business Network Profile returned HTTP 403. Updated the project entry, product, research index, decisions, QA and handoff. [Evidence](output/qa/2026-11-21-shopping-next-step/verification.md).


## 2026-11-21 · Restore motion between Alice’s main poses

Self-reviewed frontend `64485c7f` on the existing integration branch. Reworked idle arm posture, eye and head timing, hand phrasing, interrupted motion and 30 Hz scheduling. The first recording exposed a wide reach during entry and return. Corrected its arc and added a whole-gesture test on the shipped left and right hands. The production frontend build and 17 targeted checks passed. Released to local Mac Web and the original iPhone 17 Pro Simulator. A3 v9, account grants and database integrity survived the release. The licensed comparison uses the same simulated playback on both builds. [QA and video](output/qa/2026-11-21-alice-natural-motion/verification.md) · [draft PR 135](https://github.com/tantalum666/FYP/pull/135). Owner visual review and physical-device acceptance remain open.


## 2026-11-21 · Animate Alice’s response to the actual exchange

Added seven social tones, a neutral option and thirteen authored performances. Fitted two-arm landmarks on the licensed model, calibrated thumb closure and staged facial expressions with the eyes and mouth on separate layers. Visual review corrected a bow that tipped backward, a hand over the eye and the clap spacing. Four real ordinary Simulator turns on GPT‑6.2 Sol matched the scoped desk receipts. The same conversation later hit its existing local budget rule. Used provider-protocol replay for the neutral translation. The final Web and Simulator frontends are `88fbc532`. [QA, film and remaining boundary](output/qa/2026-11-21-alice-expressive-conversation/verification.md) · [draft PR 136](https://github.com/tantalum666/FYP/pull/136).


## 2026-11-21 · Review the full hand rig and deploy Live 1.1

Inspected all 20 gestures from three angles and replayed six interrupted transitions on each side. Corrected reversed wrist rotation and the cross-sleeve path, calibrated clothing clearance and verified the exposed fingertips. Published same-device footage and per-path results, including residual textile contacts. The FYP key confirmed GPT-Live-1.1 and the normal voice path returned “收到。” and finalized. Mac Web and the native Simulator run `a1f9b76b`. The offline Pi has a verified 118-file delta with 387 files reusable. [Acceptance](output/qa/2026-11-21-alice-hands-live11/verification.md) · [draft PR 137](https://github.com/tantalum666/FYP/pull/137).


## 2026-11-21 · Narrow Alice’s resting silhouette and articulate the hand

Measured the previous native idle posture, corrected the visible resting rig and separated it from gesture calibration. Built a reproducible contact shape for the existing uniform, refined the knuckle and thumb motion, and restored the checked phone and clap clearances. Reviewed 54 mirrored paths and 13,234 frames, plus a separate near-contact finger sweep. Deployed `69099a24` to daily Web and the original Simulator, retained the Pi delta, and verified release identity, data, grants and local rendering. [Film, figures and residuals](output/qa/2026-11-21-alice-relaxed-stance/verification.md) · [draft PR 138](https://github.com/tantalum666/FYP/pull/138).

## 2026-11-21 · Give Alice a more expressive face and refit the uniform

Released source `c8aa1982` to Mac Web and the iPhone 17 Pro Simulator. Added seven expressions, improved the resting nose and lips, and fitted the uniform. The simulator showed a live relief reply from GPT-6.2 Sol and all three new cues in deterministic conversation replays. The maximum posed garment displacement was 11.32 mm. The finished taper preserved the previous garment/face contact results across all 13,234 sampled frames. Captured matched home and profile stills and a short expression film. The verified Pi package is retained for its recorded base. [Review, provenance and remaining device check](output/qa/2026-11-21-alice-face-fit/verification.md) · [Draft PR 139](https://github.com/tantalum666/FYP/pull/139).

## 2026-11-21 · Buyer-initiated cancellation and flight alternatives

From the installed Simulator, bought one HK$4 test pack of pocket tissues with HK$8 delivery, requested pre-dispatch cancellation in chat and matched Woo order #21 to one successful HK$12 Stripe refund. The HK$52 LetsFG booking for AF2979 was stopped with its hold released and no capture or reservation. Repaired an observed no-match dead end, then verified three eligible choices with zero additional orders. Both original outcomes were readable after a Mac restart. No new eBay review decision appeared. The Mac backend overlay and Web/Simulator frontend are `2f59ff63`. The Pi delta is retained. [Receipts and local accounting](output/qa/2026-11-21-commerce-aftercare/verification.md) · [Draft PR 140](https://github.com/tantalum666/FYP/pull/140).

## 2026-11-21 · Quiet commerce turns and background follow-up

Removed duplicate body/card presentation and the permanent stack of old orders in the normal home and conversation. Turned unavailable-flight alternatives into selectable re-quote rows and preserved the active fare when another order finishes. Added due receipt reconciliation through the existing desk scheduler and provider readers. The Mac Web and installed iPhone 17 Pro Simulator run `c185d69e`. [Local evidence and native comparisons](output/qa/2026-11-21-quiet-order-followup/verification.md) · [draft PR 141](https://github.com/tantalum666/FYP/pull/141).

## 2026-11-22 · Calendar-aware flight search and confirmation

Connected the desk’s canonical busy occurrences to LetsFG fare selection, including recurrence exceptions, DST, date-line handling and disagreement between elapsed duration and published local times. Confirmations use an atomic local check before a provider submission. The original carrier, route and budget can be reused to find a different flight from a blocked quote. A real read timeout exposed the five-second search limit. The read-only adapter now shares one retry window. Mac Web and the iPhone 17 Pro Simulator run `08200201`. [Acceptance and cost breakdown](output/qa/2026-11-22-calendar-aware-fares/verification.md).

## 2026-11-23 · Parallel API contributor and booked-flight calendar handoff

The named OpenAI API contributor published the itinerary projection and its 33 focused tests in [PR 143](https://github.com/tantalum666/FYP/pull/143). In parallel, the integrating engineer connected the ordinary conversation, original receipt, calendar review and atomic local event write. Five new authenticated API journeys and frontend type checking passed. The recorded supplier fixture covered an approved price increase and one original booking. [Verification and scope](output/qa/2026-11-23-api-astra-team/verification.md).

The subsequent official Function accepts an optional public flight number for a colloquial calendar request; it returns a local preview. A newly overlapping appointment now asks for a new calendar decision. The isolated [iPhone 17 Pro journey](output/qa/2026-11-23-api-astra-team/simulator/verification.md) saved and reopened a single private event. Normal Web and native release versions remain recorded in the handoff. The author uses parallel source branches for calendar, Woo checkout, flights, routines and Work continuation, with per-request provider receipts and one private shared grant.

The original Pi became reachable on its pinned owner relay. Group 2 deployed the previously accepted `08200201` archive over `85e6aa94`. The first activation rolled back when the asset verifier rejected the valid root-level PWA file. The final switch passed all eight served asset hashes, protected data, two original grants, A3 v9 and physical display checks. A reboot was observed between attempts and its cause is undetermined. [Physical device receipts](output/qa/2026-11-23-api-astra-team/pi-stable-release/verification.md).

The isolated API contributor branches and independent acceptance records are consolidated in [the reviewed integration](output/qa/2026-11-23-api-astra-team/verification.md). Local integration resolved operation IDs, owner/forget fences, browser/voice continuity, mixed basket labels and receipt readback. The new ordinary Work approval list, unlike the earlier failing snapshot, leaves an unrelated task untouched after “Yes, confirm it.” under Full access. The original Pi’s scheduled RTC readback is tracked in [the hardware recovery report](output/qa/2026-11-23-api-astra-team/pi-recovery/verification.md).

## 2026-11-23 Global weather from ordinary Alice questions

On the isolated global-weather branch, connected worldwide place resolution, destination-local current and daily model data, and HKO’s station, local and nine-day products to the existing weather tool. Standalone city questions use a public read directly. Ordinary Sessions and GPT-Live-1.1 register the same tool. The real loopback application returned public weather for Tokyo, Hong Kong, Cape Town, Reykjavík and Buenos Aires. The voice WebSocket accepted a two-part synthetic transcript and delivered the bound tool output using replayed provider events. [QA and external-data receipts](output/qa/2026-11-23-global-weather/verification.md). Installed client and physical speech acceptance belong to the integration release.

## 2026-11-23 · Ordinary desk and installed iPhone acceptance

Released global city forecasts and Hong Kong rain, compact listening, trusted HKD rendering and owner-scoped flight checkout on `689d1d8e`. The normal Mac and installed iPhone reopened external weather through their ordinary conversation and retained the existing accounts, A3 sample and original research job. The public LetsFG sandbox returned a simulated PNR on a different flight. The owner's Kiwi itinerary awaits verified luggage, a payable amount and an approved account. [Measured behavior, tested code and release scope](output/qa/2026-11-23-owner-flow-hotfix/verification.md).

## 2026-11-23 · Cold-start weather and overlapping approvals on the installed application

The weather release is `a17ac349` on Mac, the installed iPhone 17 Pro Simulator and the original Raspberry Pi. The first Tokyo request after restart succeeded in 2.756 seconds. Alice obtained separate city and airport forecasts, preserved the destination's date across midnight and read the Observatory’s dated rain bulletin on the phone. A failed source and a missing rain forecast have distinct, truthful readbacks. When a flight and an unrelated shop quote both await approval, generic assent asks for the original card. The exact previous failure, changed behavior and retained state are recorded in the [ordinary release](output/qa/2026-11-23-owner-flow-hotfix/verification.md).

## 2026-11-24 · Continue an expired flight quote under the current login

On `92acac8e` a buyer without an eligible current quote now gets one short request for a new itinerary in ordinary text, Live and the card. An isolated expiry-to-consent journey used the newly supplied destination, dates and party. The normal Mac returned the new prompt with zero new itinerary transmissions or supplier operations. The installed iPhone retained its normal origin, account state and verified bundle. [Expiry and installation evidence](output/qa/2026-11-23-owner-flow-hotfix/verification.md).

## 2026-11-24 ArUco 两边进度协作同步

- 读取 FYP (2) 最新已完成对话和本地交接，汇集本机定位台、L 形三牌简化记录、像素轨迹、物品／未知变化、近障与边界反馈，以及 FYP 的纸质 A4 牌和 RIG 尺寸结论。
- [新入口](research/2026-11-24-aruco-localisation/README.md)提供可运行源文件、模型下载与 SHA256／Apache 许可、生成样本、截图、说明和程序 ZIP。共享启动器移除原电脑临时环境路径，原本地成果保留。
- 发布前检查生成输入回归、源码语法、模型 SHA256、ZIP 文件一致性和公开内容／链接，结果记录在 [QA](output/qa/2026-11-24-aruco-progress/verification.md)。源码、下载包和计划不作为实物定位精度、行走、避障或回充证明。
- 沿当前 main 创建独立 codex 分支和草稿 PR，供组员合并审核；本轮不部署、合并或触发 GitHub CI。下一项实测为固定手机、量 L 形中心间距，用尺核对 ID4 并保存真实 CSV／录像。

## 2026-11-24 · Mainline review of the complete FYP stack

Combined the Alice application, original Pi RTC fix and standalone ArUco prototype. Preserved both sides of the handoff and decision history. Reproduced and repaired the missing-frame HTTP response in source and the 39-member distribution ZIP. Confirmed public repository visibility with the owner, checked the incoming contents, and corrected contributor and release instructions. Fifteen targeted backend cases, eleven frontend checks, typecheck/build, the synthetic hardware/HTTP acceptance and the redacted credential check passed. The [review and source inventory](output/qa/2026-11-24-mainline-review/verification.md) and [integration PR 152](https://github.com/tantalum666/FYP/pull/152) retain the original API authors, component checks and merge record.


## 2026-11-24 · Ordinary Alice continuity, inbox assistance and live fares

Released `86753289` on normal Mac Web and the installed iPhone Simulator. Closed-tab and restart checks cover paged captions, retained final text and cited inbox suggestions. The normal Gmail grant includes reading and reviewed sending. The earlier self-email is independently receipted and was not repeated. The connected flight supplier returned live quotes, including a piece-count and price discrepancy between its interfaces. The desk identifies its client, waits for pending price updates and opens the selected seller offer. Checked a test-store cart without another payment. The original Pi relay was unavailable; a verified update from its last installed version is retained. [QA, reading and release evidence](output/qa/2026-11-24-continuity/verification.md).


### 24 November · Verify the exact seller link

A refreshed live search exposed a missing channel marker in reconstructed offer links. The supplier’s own connector and two real browser offers verified the correction. Application `2f7f5be5` contains the targeted change. [Acceptance](output/qa/2026-11-24-continuity/verification.md).


### 24 November · Cached search scope and supplier expiry

A real authorized re-query reused a prior supplier ID, and a completed reply still contained a past expiry. Preserved old per-login access, bound genuine new requests independently and checked the expiry on both lookup and reprice. An additional direct-flight search returned current market quotes. Released `cc759345` to the normal Mac and installed Simulator. [Checks](output/qa/2026-11-24-continuity/verification.md).


### 24 November · Airline-direct baggage and total

The corresponding airline guest page published each selected leg’s checked weight and the complete fare, surcharge and taxes for the return journey. The exact price and screenshot are retained privately for the owner. No payment, ticket or reservation was created. [Redacted verification](output/qa/2026-11-24-continuity/verification.md).

## 25 November 2026 · One reminder when a followed thread receives a reply

Grok Bot, on `main` `fc3b8d2af57b4b581a9caefc18ccc3d5fe3be87d`. Read the current handoff, product, decisions, the always-on research journey, the mail follow-up and proactive contracts, and the current task, inbox, and permission code. The poll already recorded one notice. The owner could not open that reply and choose a draft on Chat or the task.

Added that path. A local sample and a synthetic Gmail provider exercise it. Neither is a live mailbox. No model call, no provider or A3 change, no CI, no deployment, and no use of pull requests #158 or #159. [Verification](output/qa/2026-11-25-followed-reply/verification.md).

### Same day · PR #160 suite closeout (Auto, no extra credits)

Owner t33u superseded Fable/Opus-only preference for Auto and one bounded closeout of #160’s suite gate. Reproduced each of 9 backend + 2 frontend failures against product contracts. Fixed stale baseline expectations/fixtures and extracted `requestDeadline` for behavioral timeout checks. Did not merge or edit #158/#159; recorded overlapping baseline-test conflicts for Codex. Full local suites: backend 3068 passed / 1 skipped; frontend 440 passed; typecheck/build/Ruff green; browser 1440/320 with failed-read recovery on owned ports 8832/5191. No new feature. Not merged, not deployed, not live Gmail. [Verification](output/qa/2026-11-25-followed-reply/verification.md).

### Same day · Local three-way integration verify (no GitHub merge)

Bounded integration round only. Throwaway worktree merged `main`→#158→#159→#160 to local tree `65eb854e`. Resolved duplicated baseline test conflicts retaining behavioral asserts and all three feature sets; handoff keeps page-handoff, task-readback, and followed-reply status (Pi not overriding next step). Combined suites: backend 3074 passed / 1 skipped (PHP CLI), frontend 442 passed, tsc/build/Ruff green. Browser journeys on owned ports: owner hold/type/handback, interrupted-task readback, followed-mail failed-read→draft-save. No product code push to any of the three PRs. Notes-only update on #160 records the evidence. [Verification](output/qa/2026-11-25-followed-reply/verification.md).

## 25 November 2026 · Alice’s workspace redesign

Reproduced the crowded Tasks/Calendar header with 17 real receipts. Reviewed the official Codex demo, installed Grok Bot settings and app directory, and Meta’s public Muse design and mobile screens after the owner rejected the first visual direction. Reworked the nine secondary destinations and their management views. Routine updates now open in Inbox and individual handling keeps the date and history. Desktop uses list and detail together. Phone opens one detail and returns to the same context.

Verified task selection and drafts, reminders, calendar writes and Records, memory persistence, Settings return paths, keyboard navigation, light/dark rendering, the shared calendar, kiosk and an installed iOS WKWebView. Mac Web and the everyday Simulator now run `b759950c`. The Pi is pending its pinned relay with a versioned package retained. [Observed results, measurements and synthetic screenshots](output/qa/2026-11-25-workspace-redesign/verification.md).

## 25 November 2026 · Standing Gmail reminders

Checked the normal Mac’s current authorization, latest read, actual findings, delivery rows and independent spending ledger. The old reader allowed a transient error or a busy inbox to invalidate delivered suggestions. The same grant recovered without a new login. The repair rechecks previous evidence in a bounded historical window, restores the original dated entry, and distinguishes local browser queuing from a successful push-service response. Closed allowances continue to use local cues. No charge, email send or purchase was requested.

Exercised a closed-tab outage and recovery, first delivery after quiet time, consent changes, dismissal and the new receipt. Mac Web and the normal iPhone Simulator run `83bcf577`. The Pi’s package is ready from the last installed revision. Its pinned relay remained unavailable. [Current source checks, local tests and release readback](output/qa/2026-11-25-proactive-mail/verification.md).
## 2026-11-24 · Local Playwright page handoff

Kept one local Chromium context open when a password, OTP, captcha, or payment control appears. The admitting owner operates that same page from the job card and hands it back for one fresh snapshot. A clear page continues the original goal and records wall evidence from that snapshot. A remaining wall stays paused. A dead page or failed read becomes unknown with no second launch and no model call during the hold. Paired, revoked, and hidden-private checks reject the screen and the handoff at read, write, replay, and commit. Local Chrome fixtures covered the password page, a Sign-in navigation link, idempotent hand-back, a stale version, a killed browser, and deadline expiry. Desktop and 320px card checks covered the hold, the closed-page error, and recovery without horizontal overflow. This is app-mediated control of the Playwright page, not a headed window, hosted desktop, or live account. Not merged and not deployed. The Pi update remains the separate next step. Evidence: [QA](output/qa/2026-11-24-owner-page-handoff/verification.md).

## 2026-11-25 · Same page handoff on the workspace baseline

Fetched `origin/main` `fc3b8d2` (PR #157) and merged it into `cursor/owner-page-handoff-f7ae`. Conflicts were only in the handoff, decision log, and work log. The workspace navigation and this page handoff both remain. The Pi next step now targets `b759950c`.

Bound owner input to the job, version, and action, and refused a second send when the outcome is unknown. Hiding private context, an expired admitting session, the deadline, and a missing live page close the held page. A payment wall and a changed URL stay paused. Screen reads do not return a stale image after the page is gone. Leaving Computer actions refreshes the conversation card.

The nine earlier backend failures and the two frontend source-pattern failures were expectation or harness gaps, including one source path the workspace redesign had already moved. They are fixed without dropping permission or receipt checks. Full local backend pytest: 3059 passed, 1 skipped. Frontend: 439 passed, typecheck passed, build passed. Ruff and `git diff --check` passed. Desktop and 320px screenshots are in the QA folder. Not merged, not deployed, and not a live merchant or account acceptance. Evidence: [QA](output/qa/2026-11-24-owner-page-handoff/verification.md).

`59547453` keeps the hold-card test on the Vite process it starts. Product files are unchanged from `32066b8b`. Three consecutive runs passed. The local rehearsal `cefe84e0` includes that test. The Pi update remains a separate device step.
## 2026-11-25 · Interrupted task readback

The page-handoff branch and pull request were left unmerged. This change starts from `main` `fc3b8d2`. A task now says when a linked file result is unknown, waiting for approval, checked, or never written. The discuss button does not repeat the write. Check result still only rereads the file. A paired or revoked display cannot read a private task. The same title on another task does not receive the file. A finished step stays finished. Local Chrome covered the desktop and 320px task card. Not merged, not deployed, and not a live-account acceptance. The Pi update remains a separate device step from both this readback and the page handoff. [Evidence](output/qa/2026-11-25-task-recovery/verification.md).

The combined hold-card failure was a leftover Vite on port 5190 serving the other checkout. The test fix is on the page-handoff branch at `59547453`, with product files unchanged from `32066b8b`. Three consecutive runs passed. A fresh local rehearsal `cefe84e0` (`fc3b8d2`, then `59547453`, then `96319658`) passed 3061 backend tests with 1 skipped and 440 frontend tests, plus typecheck, build, ruff, and diff check. Both pull requests stay open.
## 25 November 2026 · Initiative finding follow-up status

**Goal:** One end-to-end personal-agent journey from current main: suggestion → sources → owner-chosen follow-up → revisitable status.

**Done:** Branch `cursor/suggestion-followup-status-e853` from `fc3b8d2a`. `POST /api/initiative/{id}/follow-ups` binds a private task by id; Conversation shows Follow up on this and live status; stranger/hide-private/idempotence/same-title decoy covered. Owned ports 5200/8840 allowed for local Chrome. Reused #160-class baseline expectation fixes only. Ancillary #160 EOF blank-line hygiene recorded on `a4882b89`.

**Verified (initial):** Focused initiative 24 passed; full backend 3058 passed / 1 skipped; frontend 438 passed; tsc/build/ruff/diff --check clean; Chrome 1440 and 320 with fail-then-retry. Evidence: [verification](output/qa/2026-11-25-initiative-followup/verification.md).

### Adversarial + four-way gate

**Done:** Product tip `be5cfaf3` — refuse `INITIATIVE_STALE`, same-conn status, adversarial permission/replay/delete/title tests; UI abort→retry. Local throwaway four-way `43b82c75` (main→158→159→160→161); prior `65eb854e` preserved.

**Verified:** Independent backend **3062 passed / 1 skipped** (clean re-run); frontend 438; focused initiative 28; combined backend 3079/1 skip with 2 UI failures (named below); four sequential browser UIs 4 passed; combined frontend 442; tsc/build/ruff/diff clean.

### Four-way UI failure root-cause closeout

**Done:** Named `test_owner_page_ui` (8831 EADDRINUSE) and `test_task_recovery_ui` (`Leave this one alone` under foreign Vite). Causal + negative-control proofs retained. Harness fixes on #158 `70accc16` and #159 `1f760a41`; #161 product unchanged at `be5cfaf3`. Fresh local four-way `23d9f44a`.

**Verified on `23d9f44a`:** frontend 442; tsc/build/ruff/diff clean; four UIs 4 passed no port leaks; full backend **3080 passed / 1 skipped / 1 failed** (`test_live_owner_page` cleanup race; focused alone passed). Full combined backend **not** accepted green.

### Live-owner cleanup premise attack + final four-way

**Done:** Attack-the-premise wrote and falsified “Vite contention / isolated pass = correct.” Causal A/B/C proved kill-all-descendants leaves blocker → `COMPUTER_CLEANUP_REQUIRED` on second prepare while screen stays `BROWSER_PAGE_LOST`; chrome-only does not. #158 `0e9ea44a` chrome-only `_kill_chrome` + regression; no cleanup-safety weakening. Focused 3/3, preceding-order 7/7, 5× repeat. Fresh throwaway four-way `0234fc1ebb` (main `fc3b8d2` → 158 `0e9ea44a` → 159 `1f760a41` → 160 `a4882b89` → 161 `a09c4993`).

**Verified on `0234fc1ebb`:** backend **3082 passed / 1 skipped / 0 failed** (1099.92s); frontend **442**; tsc/build/ruff passed; four Chrome UIs **4 passed** @1440+320; ports free after. `git diff --check` only pre-existing #160 trailing whitespace. #161 product still `be5cfaf3`. Evidence: [verification](output/qa/2026-11-25-initiative-followup/verification.md); causal `/tmp/fourway-failure-preserve/live-owner-closeout/`.

**Remaining:** Parent budget decision; Codex review of #158–#161; no merge/CI/deploy/live mailbox/paid model. Optional independent managed-browser deadline flake not in scope.
## 25 November 2026 · Managed-browser FastClient active budget

**Goal:** Root-cause intermittent `test_auth_input_is_fenced_before_credentials_reach_provider[stale_form]` `JOB_DEADLINE_EXCEEDED` (~375ms vs 180s nominal).

**Done:** Attack-the-premise; causal pre-auth delay proves FastClient `active_seconds=0.25` (not 180s job deadline). Raised to 2.0; regression `test_pre_auth_delay_still_reaches_stale_form_fence`. Ancillary #160 tip whitespace fix `d8aad9fb`. New branch from `main` only.

**Verified:** Focused 25 passed; preceding 5 passed; managed modules 32 passed / 2 deselected (pristine-main `unadmitted`→`unknown` out of scope); ruff/diff clean. Evidence: [verification](output/qa/2026-11-25-managed-deadline/verification.md).

**Remaining:** Parent budget; Codex; no merge/deploy. Optional separate `unadmitted` unknown investigation.
## 25 November 2026 · Finding Remind me later (Grok Bot)

**Goal** — One owner-facing personal-agent journey gap not already on `main` or open #158–#162: defer a Conversation finding without discarding it or creating a task.

**Done** — Premise first. `POST /api/initiative/{id}/snoozes`, `snooze_until` column, release-before-deliver, Conversation Remind me later button, proactive/ui-copy notes, focused initiative + frontend tests. Branch `cursor/finding-snooze-reminder-e853` from `fc3b8d2`. PR left open; no merge.

**Verification** — `tests/test_initiative.py` 23 passed; snooze hide/restore and fence cases green; `initiative-snooze.test.ts` 1 passed; ruff/tsc/vite/`git diff --check` clean. [verification](output/qa/2026-11-25-finding-snooze/verification.md).

**Remaining** — Parent budget check; Codex review; do not stack #161 product onto this PR.
## 25 November 2026 · Home cue View in conversation (Grok Bot)

**Goal** — One visible owner-facing personal-agent journey gap not on `main` or open #158–#163: from the home initiative cue, open Conversation and read Sources before Got it.

**Done** — Premise first. AliceCheckIn View in conversation → onExpandedChange; finding aria-label; ui-copy / proactive notes; frontend contract + Playwright 1440/320. Branch `cursor/cue-review-conversation-e853` from `fc3b8d2`. PR left open; no merge.

**Verification** — `cue-review-conversation.test.ts` 1 passed; `test_cue_review_ui.py` 1 passed with screenshots; tsc/vite/`git diff --check` clean. [verification](output/qa/2026-11-25-cue-review/verification.md).
## 25 November 2026 · Inbox initiative dismiss (Grok Bot)

**Goal** — Fix owner-facing Inbox Dismiss so an initiative notice does not leave the same finding on the home cue / Conversation.

**Done** — Premise and failing reproduction on main. `Notifier.dismiss` clears bound pending findings; batch Got it regression; Chrome 1440/320 on ports 5193/8834; docs. Branch `cursor/inbox-initiative-dismiss-e853` from `fc3b8d2`. PR left open; no merge.

**Verification** — initiative+notify 24 passed; UI 1 passed with screenshots; ruff/tsc/vite/`git diff --check` clean. [verification](output/qa/2026-11-25-inbox-initiative-dismiss/verification.md).
## 25 November 2026 · Open cited task from Sources (Grok Bot)

**Goal** — One visible owner-facing personal-agent journey gap not on `main` or open #158–#165: from a finding’s Sources, open the already-cited task.

**Done** — Premise first. InitiativeMessage Open task → App goPage(tasks, id); docs; frontend contract + Playwright 1440/320. Branch `cursor/source-open-task-e853` from `fc3b8d2`. PR left open; no merge.

**Verification** — `source-open-task.test.ts` 1 passed; `test_source_open_task_ui.py` 1 passed with screenshots; tsc/vite/`git diff --check` clean. [verification](output/qa/2026-11-25-source-open-task/verification.md).

**Remaining** — Parent budget check; Codex review.
## 25 November 2026 · Open cited memory from finding Sources

**Goal.** One independent owner-facing personal-agent journey: open an existing cited memory from Conversation finding Sources, without stacking #158–#166.

**Done.** Finding Sources offer Open memory for `memory:` citations; Memory focuses that fact; finding stays pending. Ports 5195/8836 allowlisted. Premise, frontend contract, Chrome 1440+320 UI test, docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-source-open-memory/verification.md) — local real Chrome + fixture fake initiative; not live mailbox or paid model.
## 25 November 2026 · Open cited local calendar from finding Sources

**Goal.** One independent owner-facing personal-agent journey: open an existing cited local calendar occurrence from Conversation finding Sources, without stacking #158–#167.

**Done.** Finding Sources offer Open calendar for local `calendar:{id}:{occurrence_key}` citations; Event details opens on that day; finding stays pending. Ports 5193/8834 allowlisted. Premise, frontend contract, Chrome 1440+320 UI test, docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-source-open-calendar/verification.md) — local real Chrome + fixture fake initiative; not live mailbox, live Google Calendar, or paid model.
## 25 November 2026 · Inbox initiative opens bound finding Sources

**Goal.** One independent owner-facing personal-agent journey: Inbox View in conversation focuses the bound finding with Sources open, without stacking #158–#168.

**Done.** Notice id passed from Inbox; Conversation focuses matching finding; Sources open; notice and finding stay pending. Ports 5196/8837 allowlisted. Premise, frontend contract, Chrome 1440+320 UI test, docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-inbox-finding-focus/verification.md) — local real Chrome + fixture fake initiative; not live mailbox or paid model.
## 25 November 2026 · Inbox morning/evening check-in opens cited surface

**Goal.** One independent owner-facing personal-agent journey: Inbox morning/evening check-ins open Today/Tasks without stacking #158–#169.

**Done.** View today / View tasks on those receipts; evening → Tasks Chrome 1440+320 on 5197/8838; contract, docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-nudge-inbox-review/verification.md) — local real Chrome + rule nudge fixture; not live mailbox or paid model.
## 25 November 2026 · Withdrawn finding when Sources change

**Goal.** One independent owner-facing personal-agent journey: Conversation keeps a withdrawn card when cited evidence changes, without stacking #158–#170.

**Done.** `current()` exposes withdrawn pending/obsolete findings; UI copy + Got it; home cue skips withdrawn; Chrome 1440+320 on 5198/8839; unit + contract; docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-finding-withdrawn/verification.md) — local real Chrome + fixture fake initiative + memory delete; not live mailbox or paid model.
## 25 November 2026 · Home morning/evening check-in opens cited surface

**Goal.** One independent owner-facing personal-agent journey: home morning/evening check-ins open Today/Tasks without stacking #158–#171.

**Done.** View today / View tasks on the home Alice cue; evening → Tasks Chrome 1440+320 on 5199/8840; contract, docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-home-nudge-review/verification.md) — local real Chrome + rule nudge fixture; not live mailbox or paid model.
## 25 November 2026 · Home task cue opens the cited task

**Goal.** One independent owner-facing personal-agent journey: home task follow-up cue opens that task without stacking #158–#172.

**Done.** Open task on the home Alice task cue; Chrome 1440+320 on 5200/8841; contract, docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-home-task-open/verification.md) — local real Chrome + rule task follow-up fixture; not live mailbox or paid model.
## 25 November 2026 · Inbox task follow-up opens the cited task

**Goal.** One independent owner-facing personal-agent journey: Inbox follow-up opens the cited task without stacking #158–#173.

**Done.** Open task on Inbox follow-up receipts; Chrome 1440+320 on 5201/8842; contract, docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-inbox-followup-open/verification.md) — local real Chrome + rule follow-up fixture; not live mailbox or paid model.
## 25 November 2026 · Inbox memory follow-up opens Memory

**Goal.** One independent owner-facing personal-agent journey: Inbox memory follow-up opens Memory without stacking #158–#174.

**Done.** View memories on Alice remembered receipts; Chrome 1440+320 on 5202/8843; contract, docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-inbox-memory-followup/verification.md) — local real Chrome + owner-approved memory follow-up fixture; not live mailbox or paid model.

**Remaining.** Leave PR open for Codex. Parent budget check before the next slice.
## 25 November 2026 · Inbox calendar update opens Calendar

**Goal.** One independent owner-facing personal-agent journey: Inbox calendar update opens Calendar without stacking #158–#175.

**Done.** View calendar on Calendar update receipts; Chrome 1440+320 on 5203/8844; contract, docs/handoff/decision/work-log.

**Evidence.** [verification](output/qa/2026-11-25-inbox-calendar-view/verification.md) — local real Chrome + fixture-published calendar notice; not live Google, mailbox, or paid model.

**Remaining.** Leave PR open for Codex. Parent budget check before any further slice.

## 26 November 2026 · All Grok contributions and lock-screen operation

Verified the ancestry of 81 previously integrated Grok heads and reviewed the 19 new heads (#158–176) individually. Reconciled source navigation, provider authority, snooze identity, withdrawn messages, the browser worker and linked reply tasks. The existing budget service now enforces both calendar windows. The Mac continued its authorized work during quiet hours, and a terminated native Simulator app received one generic, visible lock-screen alert. Application `e64d6285` reached normal Mac Web and the iPhone Simulator. Private finances and source content stay outside the repository. The Pi package is prepared. [Exact heads and checks](output/qa/2026-11-26-grok-and-locked-reminders/verification.md).

## 26 November 2026 · Reminder actions and settings contrast

Fixed adjoining Conversation buttons and the foreground inherited by management panels. Checked English and Chinese, both themes, desktop and narrow Web layouts, the three distinct action receipts and the actual native Simulator. Application `14e50899` is installed on the normal Mac Web and iPhone Simulator. The Pi update from its known base is packaged for a later device readback. [Measurements and screenshots](output/qa/2026-11-26-interface-readability/verification.md).

## 26 November 2026 · Follow-up history, weekly examples, calendar and facial expressions

Recovered the reported suggestion in both regular clients. The archive, cold reopen, privacy checks and separate reminder receipts passed. The ordinary task API saved 53 dated examples; simulator and Web readback agreed. Removed the calendar shortcut block and checked the main toolbar. Reviewed all conversational faces, speaking and angled samples and rebalanced three lip mixes. Application `8496db2f` is running on the Mac and installed in the normal iPhone Simulator. The updated Pi delta is staged. [Checks and illustrations](output/qa/2026-11-26-followup-history-and-year/verification.md).

## 26 November 2026 · Original Pi updated after power returned

Authenticated the original Pi, verified its base, rehearsed the additive upgrade on a private copy and switched its normal API and kiosk to `8496db2f`. Both clients on the Pi read the current assets, and the physical Home showed two of the 53 local weekly samples. Retained existing data, A3, account grants, the inactive Pi budget and RTC configuration. Post-switch samples showed soft thermal limiting and later active frequency capping and throttling at 85.35°C. [Hardware evidence](output/qa/2026-11-26-original-pi-update/verification.md).

## 26 November 2026 · Flexible airport search and duplicate reminder repair

Traced a rejected destination argument and a separately generated conversational echo. Fixed the official text Function routing, exact supplier query grouping, scoped fare selection, and the background evidence checks. Verified two real supplier routes in the normal Mac conversation, both published prices and the outstanding bag-total check, with no booking submission. The original echoed receipt remains inspectable in history and has left the regular transcript. Web, the ordinary iPhone Simulator and the original Pi now use application `949d76df`. [Acceptance](output/qa/2026-11-26-airport-choice-and-reminder/verification.md).

## 26 November 2026 · Original Pi flight account and power investigation

Activated the Pi’s independent supplier grant and operating share, then submitted one read-only query through its original Chromium composer. One airport returned published fares, and the second airport’s supplier-status read failed. The returns did not verify a bag-inclusive total. Recorded the separate power interruption, last on-device reading, relay observation and outstanding physical evidence. [Receipt and incident timeline](output/qa/2026-11-26-pi-account-and-power/verification.md).

## 26 November 2026 · Manual return, pre-interruption logs and fare recheck

Matched the two original Pi boots to the owner’s reconnection of the original power path. The previous journal contained nine undervoltage events and a successful RTC deadline before it stopped. The new boot reported a 900 mA input capability and later renewed the hardware alarm normally. The physical kiosk retried only the previously unavailable airport. Eight offers returned, and the exact supplier page still left the requested checked-bag weight and total unverified. No booking was submitted. [Device and supplier evidence](output/qa/2026-11-26-pi-return/verification.md).

## 26 November 2026 · Travel connectors and billing consent

Compared Ctrip, Meituan, Fliggy, Kiwi and Etraveli from their own published materials. Anonymous Kiwi discovery returned the travel search and developer-feedback tools. Etraveli required authentication. Corrected the live-flight guide to distinguish Alice’s local review, per-trip supplier approval, persistent payment-method enrolment and sandbox evidence. [Sources and read-only checks](output/qa/2026-11-26-travel-connectors/verification.md).

## 27 November 2026 · Delegated travel payments

Checked Etraveli’s testing terms, its longstanding Booking.com relationship and the EU consumer authority’s intermediary refund commitments. Compared an actual agent-paid airline ticket, in-chat consumer checkouts, Alipay’s capped mandates and the Atlas balance-payment path. Two newly inspected offline tests on the Atlas release passed. Procurement, provider enrolment and live charges were outside this research. [Documents and replay](output/qa/2026-11-27-delegated-travel-payments/verification.md).

## 27 November 2026 · One supplier for traveller-card checkout

Recorded the clarified purchasing preference. Checked the Nuitée flight-specific payment contract, test access and the ordinary-user fallback. The product contract and handoff distinguish traveller funds, issuer authentication and ticket evidence. [Supplier assessment](output/qa/2026-11-27-delegated-travel-payments/verification.md#one-supplier-for-the-owners-card).

## 27 November 2026 · Traveller-card booking in ordinary conversation

Connected the existing Nuitée sandbox, verified the supplier protocol and issued a separate original test ticket through Alice in Chrome. One reviewed test Visa authorization covered the exact fare and verified checked weight. After a restart the conversation returned the same ticket and the processor’s pending hold. The normal Mac and original iPhone Simulator now run application `2f20e049` with retained owner data and existing permissions. Eight focused regression cases passed, including the local iOS payment-frame configuration. The supplier’s confirmed ticket and Stripe’s final collection still have separate evidence. [Implementation, verification and open settlement](output/qa/2026-11-27-nuitee-traveller-card/verification.md).

## 28 November 2026 · Ordinary native flight checkout and fare recovery

The original iPhone Simulator selected the direct test flight, showed included baggage and price, submitted one traveller test-card authorization and displayed the issued ticket. A separate regression showed that a restored baggage allowance could submit an order on a status read. The fix preserves the changed approval and requires an explicit, current decision. An isolated browser replay recorded zero bookings after the fare recovered, then one booking on its original payment. Mac and Simulator run application `ff7abaef`. [Release evidence](output/qa/2026-11-28-native-flight-reconfirmation/verification.md).

## 28 November 2026 · Named overseas shop

A scoped shopping request kept the eBay sandbox distinct from the configured WooCommerce store. The operator verified public postage for a synthetic US ZIP. Alice’s managed browser saved an unavailable result and confirmed session deletion. Quantity and tax were insufficient for a payable total. [Shop checks](output/qa/2026-11-28-ebay-sandbox-price/verification.md).

## 28 November 2026 · Native access and background source readback

The native settings and authenticated desk response establish the Simulator’s local owner access. The retained server origin, device bearer state and installed data are separately identified in the [release checks](output/qa/2026-11-28-native-flight-reconfirmation/verification.md#normal-release). Three successive scheduled Gmail reads were observed during quiet hours.

## 30 November 2026 · Hardware localisation wide-angle checkpoint

Updated the standalone ArUco module from the latest main after PR151 was merged. Added explicit approximate wide-angle mapping, opt-in ID3 for any three of four references, compact controls with all features retained, and the live native-mode-select refresh fix. Pixel, strict mapping, detection, boundary/proximity, recording and 37-column CSV remain available. Shared portable model download and launcher remain unchanged; the dated ZIP is rebuilt without duplicate weights.

Actual iPhone evidence includes 734 CSV rows / 590 TRACKING and later 158→342→556 valid trajectory samples after restoring the selected approximate setup. Only summaries are shared. Physical accuracy, four real occlusion cases, RIG input and Mini driving/charging are not accepted. [Module](research/2026-11-24-aruco-localisation/README.md) · [Read scope and local checks](output/qa/2026-11-30-aruco-wide-progress/verification.md).

Published for group review on a separate codex branch and PR; no main merge, GitHub CI or deployment. Next: fixed-lens ruler comparison and each reference occlusion, then calibrated optics before real motion control.

## 30 November 2026 · Integrating Xu Ziqian’s visual recognition station

Reviewed and corrected PR 192. Connected the same station to Alice’s ordinary conversation and camera controls. The owner chooses the source and can add the observed text to a draft. [Original-source and integrated checks](output/qa/2026-11-30-alice-desk-vision/verification.md).

The normal Mac and original iPhone Simulator now run `7d1c69a5`. Both verified the typed source-picker entry and an observation in the normal composer. The original Pi was unreachable. [Normal release receipts](output/qa/2026-11-30-alice-desk-vision/verification.md#normal-release).

## 30 November 2026 · PostureMonitor K

Integrated Li Wenhua's calibration and alert baseline as a maintained local webcam/video monitor and optional replay comparator. Checked the submitted model against the existing SHA-256, exercised the real model on two controlled clips and checked visibility, continuity and reference scope in regressions. [Acceptance](output/qa/2026-11-30-li-posture-monitor/verification.md).

## 1 December 2026 · Conversational browser and voice diagnosis

Implemented a single paged home, per-turn measured work, in-chat website requests and an actionable voice refusal. A real public read, an isolated managed-browser protocol round trip and a withheld remote session are documented separately. The normal Web and mobile share the interface. Closed unrelated tests and budgets remain closed. [Verification](output/qa/2026-12-01-one-conversation/verification.md).

The normal Mac and iPhone Simulator returned release `6bbdbe11`. A synthetic silent input through the normal Web entry returned the provider region code and zero additional local spending. [PR 195](https://github.com/tantalum666/FYP/pull/195).

## 1 December 2026 · A3 voice output verified

The owner requested a real voice recovery. The installed Mac completed one live Mandarin exchange using GPT-Live 1.1 and provider-confirmed A3 v9. The normal browser returned its output-clock and playback receipts. The final usage closed with zero outstanding reserve. The deployed source remains `6bbdbe11`. [Voice acceptance](output/qa/2026-12-01-a3-live-web/verification.md).

## 2 December 2026 · Ordinary chat, regional forecasts and notification previews

Reproduced the 52.868-second interruption and a separate successful poll that cleared the transcript. Routed supported standalone forecasts through the existing weather function, added a destination-local MET Norway fallback and preserved the weather result on a failed cloud response. The signed-in conversation keeps accepted history during a slow read. The owner can now save a generic or detailed notification preview; both reached Chrome and the dedicated iPhone Simulator. The normal Mac and simulator use `a9ba6440` with existing data and the default generic preview. The normal composer returned seven Beijing dates in 4.83 seconds and an ordinary GPT-6.2 Sol text control passed independently. The Pi and physical iPhone were outside this release. [Verification](output/qa/2026-12-02-forecast-and-previews/verification.md).

## 2 December 2026 · Reordered questions, place identity and a shared task agenda

Traced the missing breakfast deadline to event-only calendar reads and a briefing that counted only automatically followed tasks. Calendar and current-day Inbox now resolve original task IDs, including labeled examples. Seven normal date ranges contained all 53 sample deadlines once. Chinese weather word order is independent of the location and range positions. Consecutive city and date changes, two failed primary sources and a real free-form OpenAI weather call were verified. The paid Lisbon acceptance exposed a false district match, fixed and rechecked using the city ID and the actual forecast coordinates. The normal Mac and installed iPhone Simulator report `510f5e5a`. No example reminders were enabled. [Source checks, rendered screens and release](output/qa/2026-12-02-language-and-agenda/verification.md).

## 2 December 2026 evening · Local wake to A3, bulk Inbox and appearance editor

Reproduced a missed Mandarin keyword after a quiet interval. Fixed speech onset handling, slow-poll handover and truthful input status. The installed Mac captured the test microphone once and played the real A3 greeting. On isolated Web and native interfaces, 34 notifications stayed visible after mark-all-read and disappeared after clear. Saved model parameters propagated to the resident companion. Ordinary Diagnostics navigation was removed. Updated product, voice, avatar, notification and UI contracts. The normal Mac and iPhone Simulator report `feb15fa3`; physical-room recognition remains a separate field check. [Verification and screenshots](output/qa/2026-12-02-wake-inbox-appearance/verification.md).

## 2 December 2026 · First-call wake and sequential spoken results

Reproduced a lost initial keyword, acoustic interruptions, a disarmed wake toggle after a timeout, 88 CSS pixels of Home toolbar shift and a false timeout between calendar and task answers. Staged and self-reviewed the frozen Web and native bundles and installed application `22f6beaf` on the usual Mac and iPhone Simulator. The original model, owner store and provider configuration were retained. The fixture exercises two successful reads and actual output after the old cutoff. [Release evidence and limits](output/qa/2026-12-02-voice-stability/verification.md).

On 3 December at 00:00 the real A3 session used both calendar_query and task_query, spoke the requested sample task and acknowledged playback after the second lookup. Earlier that evening a separate request was refused at the accounting-day boundary before a provider connection. The same routing and limits were used for both checks.

## 3 December 2026 · Pauses and continuous voice

Traced the legacy browser timer through the October workspace integration and November Live adoption. Reproduced the disconnection after a resumed utterance. Updated the ordinary Live wait and idle handover to one minute. Bounded reads, draft cancellation, output verification and the charge envelope retain their own checks. The interim turn-handling release was `d6a1a06e`; microphone pacing followed in `f9ee6622`; `e16b8242` handles a sustained low-bandwidth interval; the final `410f073d` also resolves conversational recall being mistaken for calendar access. [Release and behavior evidence](output/qa/2026-12-03-conversation-pauses/verification.md).

The final normal call used one keyword and one real A3 connection. It retained the itinerary after 55.44 seconds of microphone silence, answered the departure-city follow-up at 129.92 seconds, and completed all five playbacks. Financial and travel tools recorded zero calls. The existing owner Chrome page resumed its selected local microphone after refresh.

## 2026-12-03 · Classroom commerce

课堂版完成真实 WooCommerce 与 Stripe 测试购物及退款。Nuitée Air 双程沙盒出票后，FYP 测试商户捕获同一个旅客卡付款。完成中文 Web 连续演示、重启查回和独立 iPhone Safari 验收。[验收记录](output/qa/2026-12-03-classroom-commerce/verification.md) · [PR #201](https://github.com/tantalum666/FYP/pull/201)。

**同日第二轮。** 真实 A3 连续语音分别打开购物和机票卡，沿原卡查回 HK$16 购物扣款与 HK$5,306.35 票款。另一次测试在出票回执丢失后关页，后台恢复出同一张票、同一笔扣款。修复了同一对话刷新时购物卡和机票卡互相遮蔽的问题。技术构建 `f747f1f7` 已在课堂入口运行。[第二轮验收](output/qa/2026-12-03-classroom-commerce/verification.md#voice-closed-tab-recovery-and-aftercare)

日常 Mac、原 iPhone 模拟器及课堂服务均已部署 `232ca4d6`。原生机票卡在健康请求稍迟时保持可见；实测普通对话、一次确认、HTTP 202、23 公斤托运、票号与 HK$5,306.35 测试实扣。[验收](output/qa/2026-12-03-classroom-commerce/verification.md#native-mobile-checkout-and-release)

## 2026-12-03 · Guided cart and single-approval airfare

课堂版 课堂服务运行 `d3524c6a`。实测逛店比价、原清单调量与预算、一次审批出票。课堂操作无需调用语言模型。 同一对话的收据分别为 HK$33 和 HK$5,306.35。回执核实了原购物订单、两件纸巾、一份文具包、去返航段及同笔扣款。录屏可在日常目录演示指南打开。日常 Mac 与原 iPhone 模拟器此时运行 `232ca4d6`。[验收](output/qa/2026-12-03-classroom-commerce/verification.md)。

## 2026-12-03 · Receipt history and native process restart

日常 Mac、原 iPhone 模拟器和课堂服务分别读回 `20983da1`。新标签页找回购物与机票收据。实际结束并重启原生 App 后，从原商户核验了同一笔 HK$16 测试购物。测试用 13 位票号与供应商原单匹配，查询历史没有产生新交易。原 Pi 的中继及局域网名称本次未连通，Mac 未发现配对的 USB 网段。[验收记录](output/qa/2026-12-03-classroom-commerce/verification.md)。

## 2026-12-03 · A5 notebook repricing and the bilingual offline demo

在独立课堂商店添加三款文具，实际比较含运费总价、复购前重新核价。第一单 HK$32，调价后的第二单 HK$34，退回 HK$34 后原单未变。两人往返出票和一笔 HK$10,612.68 扣款经航空及支付回执核对。107.84 秒的连续中文字幕录像、单文件中英文章节播放器、实操指南在日常演示目录。已在完全断网的浏览器里验证单独拷贝的 HTML。[匿名回执](output/qa/2026-12-03-classroom-commerce/classroom-receipts.json) · [验证](output/qa/2026-12-03-classroom-commerce/verification.md)。

## 2026-12-03 · 课堂购物复购、公开商家和经核实的机票比较

日常 Mac、原 iPhone 模拟器与课堂服务已切换到 `997c2e06`。新登录下的原生购买记录可区分原已支付订单与新的未付款复购报价。实际课堂流程查回了首单 HK$32、复购 HK$34、只退第二单，以及两位测试旅客各自的 13 位票号和一笔 HK$10,612.68 的实扣。107.84 秒连续录像已有可离线使用的中英文章节播放器。本机还通过 Shopify 自有目录核对了五个真实商家选项及原变体的来源链接，并用原航段时刻独立复算两个机场的最短旅程和整单最低价。[验收](output/qa/2026-12-03-classroom-commerce/verification.md)

## 2026-12-03 · 原商户结账明细与机票售后

在真实 Shopify 商家免费结账草稿上实测数量、两项金额、四条提示和六项商家条款，页面重开能够查回原单。日常 Mac、原 iPhone 模拟器与独立课堂服务已核为 `491cf5ed`。在单独的新测试客票上，实际向 Nuitée 申请退票并从原测试卡核实唯一 HK$663.34 退款。航空公司、收款方和新标签页购买记录分别核验。教师主示例的双人票保留。[验收及金额](output/qa/2026-12-03-classroom-commerce/verification.md)

## 2026-12-03 · 全部候选及退票后的日历

两个东京机场返回的 20 个候选逐个参与整单价及在途用时核对，屏幕保留八个可操作的选项。由原生 iPhone 模拟器另行购买并退还双人测试票。已取消的客票仅可移除由该客票生成且仍未经修改的本地日历条目。[课堂验收](output/qa/2026-12-03-classroom-commerce/verification.md)

## 2026-12-03 · 关页后的整单到价提醒

实际购物车从含运费 HK$34 降至 HK$32，阈值 HK$33。浏览器关闭 311 秒后，桌面后台独立核价，并且只在通知中心生成一条提醒。由买家重新核价并单独确认后，才产生一笔 HK$32 的 WooCommerce 原单和 Stripe 测试扣款。机票原始整单价已在目标内的场景没有立刻弹出提醒。原生模拟器的退票日历也经过核验，只移除原去程并保留修改过的回程。[课堂证据](output/qa/2026-12-03-classroom-commerce/verification.md)

## 2026-12-03 · 讲课当天的核价与离线回执

讲课前可以直接向沙盒查回当前笔记本到手价及含托运往返机票，不改变课堂数据库。原始 107.84 秒录屏与四个真实回执画面已嵌入单个离线 HTML，中英文、章节定位、窄屏和断网环境均已核验。购买记录在同一拥有者重新连接时重新读取原票据及管理视图。[课堂验收](output/qa/2026-12-03-classroom-commerce/verification.md)

## 2026-12-03 · 最终购物和双人出票课堂版本

日常 Mac、原 iPhone 17 Pro 模拟器和独立课堂服务都读回 `d0d7030f`。全量后端 3,314 项通过、4 项跳过，前端 450 项通过，类型检查及生产构建通过。在这份安装包上用新的虚构买家实走 15 步。从 WooCommerce 原订单和 Stripe 原扣款确认，首单 HK$32，重新核价及确认的复购 HK$34 完整退回。两个测试旅客各获一张独立 13 位往返客票及 23 公斤托运，共有一笔 HK$10,612.68 的原测试卡实扣。保存去回程后能重新核验原单。移动端两份同源 HK$12 报价只产生一次实扣，较早的报价可打开已购记录。

最终课堂录像为 95.16 秒，取代上午的 107.84 秒录像。离线 HTML 包含八个章节、十五段中英文说明和四张可选回执，在独立目录断网播放通过。原 Pi 仍缺本轮设备回执。供应商自有托管旅客卡截至香港时间中午仍为预授权，原工单仍在分流。测试商户登记至 12 月 9 日。[课堂验证](output/qa/2026-12-03-classroom-commerce/verification.md) · [金额与测试范围](output/qa/2026-12-03-classroom-commerce/classroom-receipts.json) · [软件集成](https://github.com/tantalum666/FYP/pull/201)

## 2026-12-03 · 购物改数量、补充两个机场后直接核价出票

修复打字说「选含托运行李总价最低的那班，帮我核价」会重新搜索的问题。旧版在相同三轮对话中建立两份查询、零扣款。新版保留同一份成田与羽田查询，沿用 12 月 17 日至 22 日、两位成人及每人至少 20 公斤托运。供应商返回 20 项，核价后买家确认一次。原航空订单查回两个独立 13 位测试客票号，原测试卡只扣 HK$10,612.68。另一次直接在购物对话中改数量和预算，HK$33 改为 HK$21 商品加 HK$8 运费，商家与支付方只收取一笔 HK$29。

日常 Mac、原 iPhone 17 Pro 模拟器及课堂端均已读回 `8b2ae611`。本版后端 3,324 项通过、4 项跳过，前端 450 项、类型检查和构建通过。95.16 秒主片与 72.60 秒自然对话实录都装入同一份离线 HTML，并在 Mac 上用 Chrome、Edge 和 WebKit 实际离线播放。当前 Pi 仍沿用此前最后一条设备记录。[软件验收](output/qa/2026-12-03-classroom-commerce/verification.md#current-software-and-teaching-kit) · [集成记录](https://github.com/tantalum666/FYP/pull/202)。

## 2026-12-03 晚 · 把演示购买并入日常 Mac

用户指定原日常网页作为唯一在线入口。Mac 的 `0d982938` 在 8831 提供测试购物和机票入口，以及原有真实卖方查询。原 Chrome 标签已显示两个测试按钮，旧 8841 停止监听，两种 Mac 快捷方式与离线播放器的在线入口均指向日常对话。商店在本机作为后台卖方运行，登录时的一次性启动检查只准备已登记的测试商户。旧测试数据库完好保留。

实际核对了 HK$32 笔记本订单和原卡实扣，双人往返一次确认、两张测试票、每人 23 公斤托运及一笔 HK$10,612.68 测试付款。自然文字输入分别选中 Nuitée 测试票源和真实 LetsFG 查询。日历只预览，已从日常购买记录核验原票。最终后端 3,327 项通过、3 项跳过，前端 450 项、类型检查、构建通过。本轮部署对象为日常 Mac，实时 A3 音频受当日既有额度约束。

[日常验收](output/qa/2026-12-03-everyday-purchases/verification.md) · [匿名回执](output/qa/2026-12-03-everyday-purchases/receipts.json) · [PR #203](https://github.com/tantalum666/FYP/pull/203)。

## 2026-12-03 晚 · 日常 Mac 本人手动测试

22:26 的拒绝发生在连接供应商之前，原因为固定语音预留高于本机可用数额。已在日常 8831 安装 `0ba88ab5`，启用手动测试只记用量。通过真实 GPT-Live 1.1／A3 v9 发送合成普通话短句并收到「紫色雨伞」语音，浏览器播放 1.9 秒，原请求有最终用量回执。204 项相关后端测试、450 项前端测试、类型检查、构建和受影响文件的 Ruff 检查通过。[验收](output/qa/2026-12-03-owner-testing/verification.md)。


## 2026-12-06 · 羽田单程机票的文字购票

复现 13:22 的中断，定位 Mac 已配置的模型代理未运行。恢复原代理并实测自由表述可返回航班。移除底部两个固定入口，新增明确行程与测试票源的对话衔接。单人测试还发现旅客报价与供应商换算结算相差 1 港仙。修复后，原单从既有预授权完成，另一次从空白日常页面走完一次确认、测试扣款和出票。日常 Mac 已安装 `db048c3b`。178 项购票及会话、11 项购物服务端和 450 项前端测试通过。[查价、出票和扣款证据](output/qa/2026-12-06-haneda-chat/verification.md)。


## 2026-12-06 · 麦克风有声音但叫不醒 Alice

原安装版对 12.4 秒录像的四次叫名均无命中。定位了词首分包对齐和慢读尾音被噪声门限裁短。修复后，七种音量、分包和待机条件均为 4/4。最终发行包的四次独立 Chrome 回放均进入一次语音并播放。日常服务安装 `9be865bc`，使用合成叫名取得真实 A3 播放与最终用量回执。原页面已回到等待叫名。39 项后端、450 项前端检查以及 Ruff、Web 构建通过。录音副本及逐音素输出已删除。近音的 7 次误触发在同一套 71 个对照中新旧均出现。[实测证据](output/qa/2026-12-06-wake-video/verification.md)。


## 2026-12-06 · 票价首批、语音回复和 Mac 提醒

复查截图对应日常使用记录，定位到报价挂起、查票前置语音被截断、输入排队逐渐扩大和旧 Chrome 订阅失效。安装 `b12a3fa2` 后，实际日常网页首批可见报价耗时 8.4 秒，20 公斤行李总价仍待核实。从同一次真实 A3 通话核实普通问答约 2.3 秒开声和完整查找回复。通知重新登记，推送供应商与 macOS 分别确认发送和送达。原页面已恢复待机。193 项后端、450 项前端、Ruff 和生产 Web 构建通过。[证据](output/qa/2026-12-06-flight-voice-notifications/verification.md)。

## 2026-12-06 · 日常网页首页信息密度

复现了 1280 × 720 时长回复、展开式提醒和人物下半部叠放的问题。改用工具栏提醒入口、单行结束预览与独立字幕空间。桌面保留日历和待办短摘要，窄屏并排各一条。以四种尺寸实测长内容、打开原对话、键盘收起提醒、已读回执和草稿。450 项前端检查和 4 项浏览器回归通过。日常 Mac 安装 `94de5265`，原标签页确认模型与本地唤醒待机。[验收](output/qa/2026-12-06-home-density/verification.md)。

## 2026-12-06 · 购票语音指代与支付来源

复核 22:13 至 22:19 的日常记录，确认初始 LetsFG 有 8 条报价，原第一班后来被选中，仍缺含每人 20 公斤托运的总价。语音「用测试卡购买这个航班」旧版继续查原 LetsFG，未建测试报价。修复后，两种语音工具路线以及文字均能沿用行程切换。真实 Nuitée 沙盒只读核价确认 23 公斤测试票。Chrome 隔离环境核验一张测试客票与一笔模拟扣款。178 项后端、450 项前端及构建和 Ruff 通过。日常 Mac 已运行 `f684c576`。[验收](output/qa/2026-12-06-flight-selection/verification.md)。

## 2026-12-06 · Nuitée 航班、酒店和 Stripe Link

核对 Nuitée 官方生产流程、酒店接口和 Stripe Link 接入条件。现有 Nuitée 沙盒读取香港酒店目录 8 条，5 家酒店返回 447 组房价。FYP Stripe 测试商户实际读回 Link 可用且开启。实现生产航班查询和核价的独立适配，并停止日常 Mac 的 LetsFG 业务及重连入口。发布 `7785458e`，原 Chrome 恢复对话和唤醒。164 项后端、450 项前端、Ruff、生产构建和冻结 Chrome 的隔离测试出票通过。实际生产凭据及付款仍待接入。[查证与验收](output/qa/2026-12-06-nuitee-travel/verification.md)。

## 2026-12-07 · Nuitée 开通向导与酒店查价

已在已登录账户打开生产模式向导。页面在商户资料及条款阶段，等到账户持有人核实。酒店的日期、入住人数、国籍校验、Nuitée test/live 划分和加密录入已接入。实际沙盒返回香港 5 家酒店报价。发现语音工具清单检查需明确排除新的文字酒店函数，补充该断言后 141 项后端与 450 项前端通过。冻结包在 Chrome 正常对话可读酒店、生产缺密钥提示及 Nuitée 航班卡。日常版 `3d9e1223` 已回读。[证据](output/qa/2026-12-07-nuitee-setup/verification.md)。

## 2026-12-07 · 日常对话酒店沙盒预订

在原对话加入已核对房价的酒店卡、Stripe 测试批准和原订房读回。隔离 Chrome 使用实际 Nuitée 沙盒与 Stripe 测试 Visa 走通 Cordis Superior 的一次订房，获 HK$2,740.24 的付款与酒店确认码。后端 230 项、前端 450 项、构建、Ruff 和差异检查通过。日常 Mac 安装 `fb757910` 后读回版本和会话数据。[验收](output/qa/2026-12-07-alice-hotel-checkout/verification.md)。

## 2026-12-12 · 日常 Alice 购物与航旅

核对 Nuitée Connect、邮件及生产向导，确认目前仍处于沙盒。试用个人助理的购物、机票及酒店流程，恢复失效的独立 Stripe 测试商户。正式购物调用 Shopify，测试购物和航班代收走独立测试商户，酒店由 Nuitée 的测试支付流程核实。修复语音和文字的报价选择、房型和日期恢复、跨机场先后返回、比较与确认、回执恢复以及刷新后的阅读位置。

以 `3ba2b72a` 为基础，在独立分支 `codex/alice-commerce-continuity-20261212` 完成并安装 `db7389b7`。分批后端 3,441 项通过，最终前端 456 项和 19 项界面检查通过。日常 Mac 读回 12 个入口资源，旧版和升级前快照保留。核对 43 条订单和查询记录未变。独立测试数据中，原服务可核实两件商品、双人往返机票和广州四季订房的测试回执。语言工具使用回放，未调用付费模型。正式航旅权限、自有 Shopify 测试店及原生设备仍待独立核验。[本轮验证与后续工作](output/qa/2026-12-12-commerce-continuity/verification.md)。

## 2026-12-12 · 日常语音、购物与旅行的实际调用

自审 #213 至 #216，按实际多轮对话修正旅程模式、行李补充、报价播报、断线恢复和跨页选购。新购物指向 Shopify。提交了 Nuitée 业务资料并配置只读 MCP。独立测试用 Chrome、真实模型和供应商沙盒完成一笔机票及一笔酒店付款，原订单、金额和测试状态分别匹配。真实目录一次查到 32 家商户的 34 个白色 XL 选项。开发店付款仍只有协议验证，未建立真实 Shopify 订单。未发生真实消费。

日常 Mac 从 `db7389b7` 更新到 `13bbdc1a`，随后补上 `59535047` 的唤醒修正。首个版本 251 个后端测试文件共 3,507 项通过。唤醒补丁只涉及三个后端文件和两份测试，复用未受影响的结果。唤醒补丁通过 94 项。后台语音实测分别在 Chrome 149 和 158 完成口算与真实目录比价。随后修复图片加载及变体照片选择，发布 `f79e688f`。最终相关后端分别通过 257 和 353 项检查，前端 457 项和 Chrome 交互 19 项通过。端口 8831 的入口和 12 个资源与发布清单一致，43 条订单及搜索记录逐条不变。原有设备连接和会话保留。三轮本地录音均识别四声，未验证真实房间的拾音和外放。只更新日常 Mac，iPhone 和 Pi 版本未变。

[验收证据](output/qa/2026-12-12-connect-shopify-live/verification.md) · [当前交接](handoff.md) · [PR #216](https://github.com/tantalum666/FYP/pull/216)。商户开通尚需本人处理绑定真实支付卡的步骤和供应商批准。用户要求暂停的 Shopify 登录按本机说明继续。

## 2026-12-13 · Shopify 组织资料及测试结账

接手 Chrome 中的注册流程，核对地区和联系资料。完成原列表切换到测试的状态修复、完整交易核验和错误恢复。Chrome 协议回放经过刷新及原单核验，真实 Sol 与 Shopify 公开目录完成倒装查货、选款及切换，未向原卖家下单。真实网关回执尚待，详见[本轮验收](output/qa/2026-12-13-shopify-development-store/verification.md)。

日常 Mac 已运行 `404f746b`。349 项后端、457 项前端、19 项 Chrome 交互检查通过，原有 43 条交易及查询记录保持一致。软件分支推至 [#216](https://github.com/tantalum666/FYP/pull/216)，未合并。

## 2026-12-13 · 开发店启用、两笔 Shopify 测试付款与恢复

在原 Chrome 完成组织、开发商店和应用设置。Shopify 确认测试网关已激活，使用香港时区和港币。真实草稿首次因授权读取失败。处理最低数据权限、用自定义行标记替换额外商品权限，并从同一份未付草稿恢复。真实商品查价、口头化选款、转测试、付款、回到 Alice 及独立 API 核验已经完成。第一笔经过拒付测试后成功，第二笔首试成功。两笔合计 HK$305 的测试金额，真实扣款为零。没有提交公共应用审核。

[当前验收](output/qa/2026-12-13-shopify-development-store/verification.md) · [交接](handoff.md) · [PR #216](https://github.com/tantalum666/FYP/pull/216)。日常 Mac 软件 `187dafa2`。355 项相关后端、457 项前端和 19 项浏览器检查通过。保留早期模拟测试、第一次失败与恢复证据。

## 2026-12-13 · 语音购物、确认页与后台恢复

修复语音重述序号时工具校验失败、付款区域随输入复制、初次语音集中上传造成误断开的问题。已开启的本地叫名连接意外掉线后复用原麦克风恢复一次，授权失效、用户关闭或再度失败时停止。商家复核的规格和购买数量直接放在确认区。测试网关说明只在原草稿经核实仍未付款时显示。

日常 Mac 最终软件 `a014560e`，保留上版 `13bef722` 和切换前快照。GitHub 分支 [#216](https://github.com/tantalum666/FYP/pull/216) 已推送，未合并。[验收](output/qa/2026-12-13-shopify-development-store/verification.md) · [当前交接](handoff.md)。最终构建通过 160 项后端定向测试、468 项前端及 20 项浏览器检查。日常服务原录音四段全部命中。两次隔离 Chrome 测试在后台断线后恢复，合成语音完成查货、选款、测试付款前确认。最后独立读取两笔已支付测试原单，均只有一笔成功交易，没有第三笔。外部商家数据保护要求、现场麦克风和系统休眠仍须分别验证。

## 2026-12-26 · GPT-Live 1.2、原生音频与航旅核价

将 Alice 的 Live 会话升级为 1.2，保留 Sol 和原音色，接入三档原生接话时机、委派静默更新和十个内置音色。修复旧服务目录失效、模拟器登录后无法建立音频连接、购物核对后的误超时和查票期间漏掉托运行李条件。保留报价金额的严格核对。收到不可靠语音时保留正确卡片并提示查看。

日常 Mac 与 iPhone 17 Pro 模拟器均已核对 `9c6a56e1` 和 1.2 的实际回执。最近完整资料快照为 12 月 13 日，之后至恢复前的新增内容无法核实。原任务与消息数量、45 条购买和查询数据核对通过。本人手动测试计量方式、背景权限和付款确认保持原状。原生来源只在日常服务设置启用。前端 468 项通过，版本 `22bfa0b1` 全量 3,552 项通过，最终运行版复验 62 个文件共 927 项通过。Chrome 测试查货到创建草稿前、酒店和机票到确认付款前，验证了正常播报和拦截错误金额两种结果。未付款或下单。

[运行与回退证据](output/qa/2026-12-26-live12/verification.md) · [独立分支 PR #217](https://github.com/tantalum666/FYP/pull/217)。自审，未合并。实体 Pi 连接未恢复，离线包基于 `949d76df` 核验，尚未安装。

## 2026-12-26 · WebRTC 与持续跟进

从 [#217](https://github.com/tantalum666/FYP/pull/217) 的 `cefa91ba` 继续，自审 [#218](https://github.com/tantalum666/FYP/pull/218) 的 `codex/alice-live-webrtc-20261226`。日常 Mac 与原 iPhone 17 Pro 模拟器由 `9c6a56e1` 更新至 `d07183a5`，旧程序和资料快照保留。日常服务已启用 WebRTC。四段原叫名录音通过本机检测，模拟器读回原登录与独立叫名。Mac 的 WebRTC 测试从释放连接信息到开始传音约 1.01 秒、校验控制连接约 2.59 秒。云端待机与画面共享已用合成媒体验证，长待机到点关闭并收到用量回执。原 45 条查询与购买记录一致。

完成购物、房型价格提醒和跨话题进度读取。真实 Shopify 查货后，关闭标签仍有一次达标提醒。Nuitée 沙盒语音测试可选第一项并核价。此前未播报价的复现已补测试，继续保留严格的数字播报核对。未进行新付款、真实预订或生产开通。完整后端回归 3,614 项通过，后续两次补验分别通过 478 和 218 项，前端 471 项通过。全仓 Ruff 仍有与基线相同的 24 条旧界面测试 E402。实体 Pi 连接失败，只完成离线包核验。尚缺实体手机现场和真实房价下跌验证，模型和供应商耗时仍有波动。[测试、版本与回退](output/qa/2026-12-26-alice-webrtc/verification.md)。

## 2026-12-27 · 从一句出游意愿到机酒建议

目标是让 Alice 主动核对日程、查询往返机票和同日期酒店，说明价格与时间取舍。已在普通对话接入本人范围的规划工具，加入区域筛选、预算和时间改选、语音选项跟随、日历变化重排及到期重查。处理了 Google 授权过期、语音待机过早、未播放的语句、遗漏工具调用和同一句话重复查询。

[草稿 #219](https://github.com/tantalum666/FYP/pull/219) 基于 #218。日常 Mac 和原 iPhone 17 Pro 模拟器从 `d07183a5` 更新到 `5c9cfad4`。原有业务记录和设备设置核对通过。日常 Chrome 一句话查询显示 14 秒，另用独立日程验证了冲突避让和两项沙盒核价。最终包前端通过 471 项，末次相关回归通过 369 项。此前全量运行 3,675 项有一项登录测试失效，原版单独复测和最后相关回归均通过。真实库存、实体手机收音和 Pi 安装未核实。没有发起真实预订、付款或日程变更。[执行范围和证据](output/qa/2026-12-26-personal-trips/verification.md)。

## 2026-12-27 · 本人偏好、跨任务准备与持续跟进

用户要在原日常入口继续推进长期偏好、持续跟进、一句话拆解目标和确认后的执行。应用版本 `4afc12d8` 在 [草稿 #220](https://github.com/tantalum666/FYP/pull/220) 中，基线为 [#219](https://github.com/tantalum666/FYP/pull/219) 的 `d2e1b7ca`，由原安装版 `5c9cfad4` 升级。授权范围和验证见[本轮检查](output/qa/2026-12-27-personal-agent/verification.md)。

完成同一入口下的项目排期、聚餐草稿、旅行跟进、采购清单和订单核实。日程及清单一起确认，改时段保留原任务、勾选进度和仍有效的商品。条件失效或有冲突时停止不安全的变更。价格跟进默认随登录结束，只有单独勾选才可在登录自然到期后继续，最长七天。

自审发现并修正城市重查、存储容量误判、改时段切换商家、读前两个字就停下及工具命名冲突。保留未修改的原人格权限检查。真实 Sol、Live 1.2 合成语音、Shopify 目录、两笔原开发店付款回读、Nuitée 沙盒及只读主日历分别核对。复查没有产生新商家订单或实际扣款。语音仍有延迟和偶发听错。

最终应用通过 3,747 项后端检查、471 项前端检查、Mac 网页和 iPhone 模拟器验收，已切换日常版。已对照备份核实 54 条任务、216 条消息和 45 条交易及查询记录。单独的模拟器与临时账户验证了分步填写、确认、改期、重进和撤回。原录音的四段叫名都被本地服务识别，现场收音尚未复测。保留旧应用及资料快照。Pi 只核验离线包。

[使用说明](desk-companion/docs/personal-plans.md)

## 2026-12-28 · 手机、Pi 与独立服务

从 [#220](https://github.com/tantalum666/FYP/pull/220) 的 `eea42d01` 分出 `codex/alice-always-on-20261227`。[草稿 #221](https://github.com/tantalum666/FYP/pull/221) 尚待评审和合并。为 Mac 关机时的对话、查询和订单接续部署了独立 Linux 服务 `39f19ab5`，启用本人登录、独立卡片来源、Pi 启动入口及手机网页。原日常 Mac `4afc12d8` 保留本机资料。服务使用独立日历，测试账户和日常账户分开。

先完成一轮分端交易，再修正跨登录订单范围、商品序号和数量识别、过期收款路径、页面恢复及语音占用。第二轮在手机网页接续 Shopify 开发店草稿，iPhone 模拟器接续设备网页所选广州四季及香港至东京羽田测试预订。分别向原商户、Nuitée 与 Stripe 回查测试总额 HK$78、HK$3,266.94 和 HK$3,254.51。另核实一张测试电子客票。真实卖家没有收到订单，无真实扣款或实际行程。东京方案按服务日历比较，保存后从新登录读回。

本地 265 个模块的 3,784 项后端测试最终通过。首轮一项系统定时器校验超时，单独重跑原批 221 项通过。前端 474 项通过且构建成功。后台、脚本与本次测试通过 Ruff，旧测试的 24 处导入顺序警告与基线相同。另测 ARM64 Linux 启动、重开、断网与回退，独立托管浏览核对价格，三次叫名回放及实际 Live 连接。实体 Pi 和 iPhone 未接通，不能声称已在 Mac 关机后完成两台实机验收。[范围与证据](output/qa/2026-12-27-alice-everywhere/verification.md)。

## 2026-12-29 · FYP 工作流与新窗口接手

用户要求重构工作流。以 [AGENTS](AGENTS.md)、[一个当前交接](handoff.md)、[任务工作流](workflow.md)和[验收标准](quality-gates.md)区分开发、审计、学校和设备任务。原交接与设备待验条件已保留。基于 `ac3e678f` 的 `codex/fyp-workflow-20261229` 只改执行规则、文档及本机校验工具。

两个 Python 环境各通过 20 项检查，交接表的 216 种三行状态组合符合预期。八个目录位置可恢复到同一目标。重开会扣回，暂停项不能直接继续，开工范围可识别删项，双目录核对不要求复制私有说明。[本轮 QA 与回退](output/qa/2026-12-29-fyp-workflow/verification.md) · [旧交接](output/qa/2026-12-29-fyp-workflow/handoff-HISTORICAL.md)

实体 Pi 与 iPhone 联测仍待设备条件，自动红灯调查保持暂缓。未改变 Alice 功能或运行版本。工作流效果待接下来三项开发任务观察，尚未计入样本。

## 2026-12-29 · Alice 日常执行、语音和跨设备体验

新一轮按 [#222](https://github.com/tantalum666/FYP/pull/222) 的流程建立固定的 26 项用户验收。基线 `c6c492b4`，独立分支 `codex/alice-daily-20261229`。第一份应用提交 [1fa93777](https://github.com/tantalum666/FYP/commit/1fa93777a4454208baf420957adf1b8ccf7df719) 处理会话恢复、日常安排、偏好、机酒、商品、声音图像、角色权限和备份。最终应用 [23df9b9e](https://github.com/tantalum666/FYP/commit/23df9b9e0b2fc6cbbdc7376a11ce6179dc0a1ab7) 修复首屏资源失败、对话按钮位移和键盘触控范围。后续交接提交不改变应用。详见[逐项验证](output/qa/2026-12-29-alice-daily/verification.md)和[产品行为](product.md)。

**核心行为**　本人可先问当日建议，再缩短时长、勾选步骤或改期。项目放不下会给出可行试排，已开始日程和勾选保留。送礼不套用个人尺码。旅程可重查遗漏来源。浏览失败在对话中明确，两个邮件草稿可同时编辑。录音回放验证应声与打断，iOS 模拟器和浏览器实测输入、切后台、跨页和恢复。修复了配对角色不应看到的私人资料和同价换款的确认问题。新自动快照只能经离线提取及业务预览恢复，不能当线上工作库启动。

**核查**　在受控账号、协议替身和原虚拟机上实测接手、断网、重启、迟到回包和未知交易。匿名公开目录实查与原开发店、Nuitée、Stripe 测试记录只读复核分开进行。没有发起新的外部交易。RC5 完整 3,938 项，RC6 变动相关 303 项，RC7 一次界面间距回归已定位，RC9 相关界面 18 项和前端 481 项通过。各阶段没有相加计分。运行类型检查、构建、Ruff、素材核验和 Gitleaks，未运行 GitHub Actions。

**版本与保留项**　候选仅用于本机隔离版和 iOS 模拟器。日常 Mac `4afc12d8` 与常在线服务 `39f19ab5` 本轮再次核对，实体 Pi 最近历史版本 `949d76df`。未合并、部署或替换实体设备。独立组员审阅待办。本人设备联测及授权条件见 [H1](output/qa/2026-12-29-alice-daily/verification.md#h1)。原临时代理测试收款从 2027-01-03 UTC 起停止新扣款。

**分支回执**　[草稿 #223](https://github.com/tantalum666/FYP/pull/223) 已在 #222 的 `c6c492b4` 上建立。创建时 PR 与远端分支均读回 `55417387`，应用提交为 `23df9b9e`，后续只补交接。固定范围 25/26，当前可执行 25/25，唯一受阻项 H1。按记录中的 18 个文件复现 258 项通过、无跳过。未独立人审、未合并、未部署。

工作流观察 1/3　已确认要求被迫重述 0 次。首次交付由助手按公开步骤和本机入口复现，本人能否在首次体验复现仍未知。无新目的整套重跑 0 次。误恢复暂停项 0 次。

## 2026-12-29 · Alice 全量开放分支评审与两处服务更新

按本轮明示委托，检查并修复 GitHub 现有 #213 至 #223 共 11 份开放 PR，完整合并后再更新 Mac 和独立服务。当前维护树自 284bbae8 切出 `codex/alice-release-20261229`。查到新航班收款可用性和旧商户关联问题。修复已知过期凭据仍显示可付款、错误配置影响整个工作区，给新航班提供独立测试商户绑定。保留历史订单、账号、价格及旧审批范围。Git 差异、原数据库副本回退、3,953 项合并前检查、前端和额外故障回归见[本轮记录](output/qa/2026-12-29-alice-release/verification.md)。原实机范围保留在[先前联测条件](output/qa/2026-12-29-alice-daily/verification.md#h1)。

### 第一次发布与联机复核

原 11 个 PR 及修复 #224 全部合入，主线 af908474 与已验目录树一致。成对备份后分别更新本机与独立服务，在真实地址核对版本、原登录及付款页隔离。两处程序均以合成输入和隔离资料取得真实 Sol 回复、WebRTC 语音与音频输出，原有购物、酒店和机票测试回执均已查回。查价过程中发现模型用量晚到，补丁 9515c52a 经 211 项相关检查及真实查价核实。后续发版和保留事项见[交接](handoff.md)与[验证记录](output/qa/2026-12-29-alice-release/verification.md)。

### 追加验证 · 已批准输入和继续请求分开核实

#225 合入后两台主机都运行 877c4086。三轮输入成功取得广州四季酒店房型。额度拒绝后续工具结果时，原输入回执仍需核实。已在 50f3c482 区分等待、取消和使用量到账。合成登录的实网复查仅拒绝额外调用，房型仍可见，原输入并账，测试会话独立读回已删除。未新建交易。证据见[本轮实测](output/qa/2026-12-29-alice-release/verification.md#c1)。

### 完成双端交付 · 应用 de08fcef

本轮起始 GitHub 开放的 #213–#223 均经逐项自审。#224 修复过期机票收款状态与历史绑定，#225、#226 处理取消后用量迟到和多轮预算拒绝后的原输入核算。上述 14 份 PR 均合入，无独立组员审批声明。日常 Mac 8831 和常在线 HTTPS 按相同源提交 de08fcef 发布并验证，保留各自配置、数据与回退副本。Chrome 已打开日常 Alice，显示正等待本人叫名。

真实模型、合成声音、WebRTC、商品和机酒查询及测试原单已分开核实。[交付记录](output/qa/2026-12-29-alice-release/verification.md#q1)含测试边界及费用预留。未新增真实交易或测试订单。独立的[实体手机与 Pi 验收](output/qa/2026-12-29-alice-daily/verification.md#h1)仍待本人集中进行。

工作流观察 2/3　已确认的日常使用要求被迫重述 1 次。用户指出上一轮隔离入口无法测试模型、语音和付款。这次两端的原入口均由助手实际复现，本人能否首次复现仍未知。无新目的整套重跑 0 次，误恢复暂停项 0 次。

## 2026-12-30 · Alice 站外购物和订房

**目标与版本**　用户希望在 Shopify 以外买东西、在 Nuitée 以外订酒店。从 GitHub main df33131f 建立 codex/alice-other-merchants-20261230，应用 f243fd25。日常两端原运行版本 de08fcef，本轮没有恢复上一轮的发布授权。独立本机候选使用原 Alice 对话，模型、WebRTC 和获准的测试商户均已加载。

**交付**　Sol 和 Live 识别指定商户，实网核对目录和住宿报价，链接查价另行确认。普通查价保留 Shopify 和 Nuitée。两种独立演示分别接入 WooCommerce Dummy Payments 和 Mews Connector Demo。修正试用模式、规格缺漏、换话题、改色、商户并列排除、限流、重启后关闭报价、先前页面重放和晚到浏览草稿。另行标示识别错词风险。

**证据和边界**　核实了两件 T 恤 HK$158 和独立 U 盘 HK$65 的模拟支付。酒店演示原预约和两笔账目合计 GBP 108.70，已确认未付。真实商户只读，包括 Lazada 商品、东京及广州房价、苹果香港商品页。未使用真实付款、实际预订、对外联系或新增付费授权。保留原有实机联测和暂停项。具体测试层次、候选版本及未验证范围见[本次验收](output/qa/2026-12-30-alice-options/verification.md)和[使用指南](desk-companion/docs/other-merchants.md)。

工作流观察 3/3　已确认要求被迫重述 0 次，助手在本机按入口实测，本人首次复现仍未知。无新目的整套重跑 0 次，误恢复暂停项 0 次。三项累计重述 1 次，第一项之后用户反馈隔离版缺实际连接，第二项改为核对两个运行服务。本次在另外的本地候选上接入实际模型、语音和测试商户并明确版本区别。三次均有助手入口检查，但缺少三次本人首次复现证据，不能计作 3 次本人通过。累计无新目的整套重跑 0 次，误恢复暂停项 0 次。

**协作和入口**　[PR #228](https://github.com/tantalum666/FYP/pull/228) 已在独立分支开放，创建后已读回，待另一名组员审阅。后续仅同步交接。应用 f243fd25 已在本机候选 8832 运行，Chrome 里已确认本人对话、输入及通话入口。未自动开启麦克风。语音可澄清和改色，单次店名仍可能听错。没有新合并、日常发布或实机声明。

## 2026-12-30 · Alice 的三家商城

目标为 Amazon、eBay、Shopee 从日常对话到交易核对。独立工作树基于 PR #228 的 6e6d14f4，分支 codex/alice-market-checkout-20261230。应用 4d8466e8 已在 Mac 候选 8832 启用，日常 8831 和常在线服务仍为 de08fcef。

起初三站普通检索均没有可选项。接入限定来源的检索、原链接、数量和改口、独立 Zinc 测试确认与原单核验，修复旧页确认、过期支付、成色比较、衣服规格和币种差价问题。三家商城的公开查询与对应外部沙盒订单均有独立原始结果。按候选版本在本人隔离登录通过浏览器重查，读到模拟配送及预授权，均无扣款记录。另测 eBay 官方沙盒，游客订单停在不可选的付款方式。没有真实购买。

[验证记录](output/qa/2026-12-30-alice-marketplaces/verification.md)记载首次失败、版本、复验、原生订单权限和结果。不替代实体设备或本人的声学验收。[当前交接](handoff.md)。

[PR #229](https://github.com/tantalum666/FYP/pull/229) 已推送并读回，仍开放，基于 [#228](https://github.com/tantalum666/FYP/pull/228) 的 6e6d14f4。自审 33 个文本文件，仅本地验证。固定的 10 项中 7 项通过，3 项受阻。可执行项 7/7。后续按最先可用的官方测试通道复查含税运总价、确认、付款、原单及退单结果。

## 2026-12-30 · Alice 本人结账与试付

目标是让 Amazon、eBay、Shopee 的选款能接到本人结账，付款后查得到结果。软件从 [PR #229](https://github.com/tantalum666/FYP/pull/229) 的 bece4723 建独立分支 `codex/alice-owner-checkout-20261230`。应用 b9105bd5 加入手动登记、美国费用预览和独立试付。实际换登录后发现恢复缺口，应用 e6df97f9 补上原浏览器单笔恢复与退出撤销。日常 8831 和常在线服务仍是 de08fcef，独立 8832 已打开 e6df97f9。

本机 Chrome 复核公开 eBay 商品，三站隔离核对登记和重读。真实 Zinc 游客确认卡仅做费用预览，付款后续用隔离协议验证。Stripe 沙盒四次应用试付均按原单复核，两件的原始试付和全额测试退款各 SGD 36.84。保持本人记录与商户凭证的区别。实体设备未操作，未下真实订单。三站原生测试条件仍缺。原生 iPhone 模拟器、同服务两个登录、浏览器过期和断网复验均有独立说明。

[试用步骤](desk-companion/docs/marketplace-checkout.md) · [版本、首次分歧与验证](output/qa/2026-12-30-alice-owner-checkout/verification.md) · [当前交接](handoff.md)

[PR #230](https://github.com/tantalum666/FYP/pull/230) 已建并核对，基线为 #229 的 bece4723。创建时远端 e07fc249 及后续交接更新均沿用应用 e6df97f9。本地自审，未合并。新增 7 项通过、7 项沿用，3 项平台原生交易受阻，整体 14/17，可执行 14/14。冻结树后端 4,184 项和当前前端 481 项通过。登录改动后另按影响复验，包括 1,506 项相关检查。按两处工作树分别核对链接、回退、差异、隐私与交接范围。

## 2026-12-31 · FYP 两版规则与本机清理

把保留当前版和可回滚前版写入日常目录与软件树的 AGENTS、工作流、产品入口及验收标准。复用原软件树，从 [PR #230](https://github.com/tantalum666/FYP/pull/230) 的 2a4e7f56 建独立分支 `codex/fyp-two-versions-20261231`，保留此前未合并依赖和商城等待条件。

用户追加允许本机清理，按原三项加实际清理三项。回收 70 份旧导出、26 个旧暂存包、22 份旧 Mac 安装、37 份模拟器构建、29 份模拟器旧应用副本、43 组临时测试目录及 7 棵已合并的闲置工作树。731 个重复资源在保留路径的情况下共享磁盘块。可用空间净增约 60.5 GB。复查三个本机入口、常在线健康、本机两组应用和数据库、模拟器保留文件、两份 Pi 镜像和 Git 分支。未清理服务器或实体设备。保护未合并、工作区有改动、其他任务引用及来源未明的内容。

[规则](workflow.md#磁盘与版本保留) · [证据和例外](output/qa/2026-12-31-fyp-version-retention/verification.md) · [当前交接](handoff.md)

[PR #231](https://github.com/tantalum666/FYP/pull/231) 自审推送并读回，尚未合并。工作区 6 项通过。20 项交接测试及新旧规则错位的反例通过。
