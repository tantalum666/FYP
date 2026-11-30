# Group 2 · 2026-11-30 ArUco广角与任意三参照同步

从最新main `8d839d68c2d47b03614dbcabb907ad2289c3bef5` 新建 `codex/aruco-wide-progress-20261130`。旧PR151已由小组合并，本轮不在已合并分支追加；仅发新分支和PR，不合并main、不部署、不触发GitHub CI。

## 阅读与发布范围

- 完整读取当前AGENTS、CONTRIBUTING和handoff；product读取“身份、数据与硬件”“2026-11-24 ArUco定位原型”完整章节；decision-log读取10月23/26、11月17/24硬件与ArUco完整决定；work-log读取最近的完成记录。完整读取所选硬件README、模型下载器／启动器及旧发布QA，定位全树只有根AGENTS，没有所选路径嵌套规范。未声称通读全部历史。
- 读取本机FYP交接中的广角、界面、任意三参照、菜单修复和轨迹恢复记录，以及当前源文件差异和相应测试。前述实际手机验证在本次上传前已经完成，上传轮没有重新打开或修改用户相机设置。
- 沿用原独立demo目录，加入显式近似模式、ID3开关、简洁界面和菜单修复；保留像素、严格模式、原37列CSV、模型来源／许可及按哈希下载器。新ZIP为20261130，20261124包保留历史。没有混入主应用、运行数据库、课程／升学资料、原始室内画面、真实CSV或未充分授权照片。
- 对照main发现本机旧app.py缺少已合并的decode_frame输入校验。首次共享回归在image=null时失败；随后保留main原app.py和原公开素材声明，未把旧文件覆盖回去，再运行完整共享检查通过。此次保留没有改变用户正在运行的本机服务。

## 实际检查

| 检查 | 结果与证据 |
| --- | --- |
| 任意三参照几何 | [脚本](check_any_three.py)、[本次结果](any-three-release-results.json)：30个严格／近似位置组合，缺0/1/2/3、四张齐全、固定起点、仅两参照、丢目标、重复ID与旧配置兼容通过；含5张重新生成并实际解码的输入。均为合成输入。 |
| HTTP组合 | [脚本](check_any_three_http.py)、[结果](any-three-http-results.json)：在自有临时回环端口，对上述五种图片的严格／近似共10次请求检查TRACKING、所用ID、mm单位和近似来源。未访问用户摄像头。 |
| 菜单刷新 | [脚本](check_select.cjs)、[结果](select-results.json)：200次重复刷新不重复写入下拉框选中值／选项文字，真实模式切换只写一次，单位与选项名称一致，帧函数不再刷新模式控件。 |
| 共享回归 | [脚本](smoke_check.py)、[结果](smoke-results.json)：60帧45TRACKING/5TARGET_LOST/5WAITING_REFERENCES/5DUPLICATE_ID；旧L形、像素单位隔离、未知变化、边界／近障、HTTP页面与两种单位、非法图像400响应、模型哈希与空图推理、下载器复用／错误哈希保留旧件通过。 |
| 语法与发布 | Python语法、Node --check、zsh -n、git diff --check；ZIP逐条与共享demo字节一致，原PDF、启动器和下载器保留；相对链接、文件范围和新增文本的凭据／绝对路径模式核对。未安装Gitleaks，未将文本核对称为该工具扫描。 |

可复验：在仓库根目录，使用已安装requirements的Python执行 `python output/qa/2026-11-30-aruco-wide-progress/check_any_three.py /tmp/fyp-aruco-fixtures`，再执行 `python output/qa/2026-11-30-aruco-wide-progress/check_any_three_http.py /tmp/fyp-aruco-fixtures`；菜单检查为 `node output/qa/2026-11-30-aruco-wide-progress/check_select.cjs`。共享回归可将已有同SHA的权重路径作为smoke_check.py第一个参数，或先用demo/download_model.py按原来源下载。

## 真实手机证据与边界

此前同日真实iPhone广角：734行CSV／590帧TRACKING，显示位置变化与轨迹；仅[汇总](live-phone-summary.json)公开。之后菜单测试留在严格模式，广角未通过，轨迹0点；恢复用户选择的affine_approx及ID3开关、保留A100/B47cm后，有效样本158→342→556，页面无错误，见[恢复摘要](live-trajectory-restored.json)。原生菜单弹层没有独立录像验收，已做真实采集下模式选择与单位切换检查。截图只提供[通用设置图](../../../research/2026-11-24-aruco-localisation/demo/任意三张参照设置.jpg)，不提供室内实拍。

以上不代表尺量精度或去畸变完成。启用ID3前必须放成实测矩形；不同参照组合的近似结果可能跳动。实际四种遮挡、全桌覆盖、RIG取流、车顶高度影响、Mini路线／防跌落／回充仍待验，没有宣称规划或控制实车。

## 文档与下一步

更新共享模块README、product、decision-log、work-log和handoff的硬件章节，不改软件运行状态与原软件下一步。源默认值继续保留，用户选择仅在各自浏览器保存；测试结束应恢复其实际可用模式，切换单位会重置轨迹。

下一步：固定同一镜头和支架，尺量多个ID4位置并逐一遮挡四张参照，保存误差与轨迹。进入实车控制前另做镜头标定／去畸变及物理安全验收。

### Maintainer review of the proposed head

At `10341640`, a synthetic 25 mm print with the strict L layout set to 60 mm was rejected with three visible references. Showing the fourth incorrectly returned a position. The reviewed correction checks all visible corners against the same physical tolerance after the four-centre fit. The opt-in affine estimate and the existing advanced four-centre mode retain their coordinate contracts.
