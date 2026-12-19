# Mac 版中文操作技能

这个版本把中文指令识别放在 Freefall 自己的任务入口。安装后在普通输入框或按住说话的转写结果中生效，无需安装其他助手。默认开启。既有例程优先，命中单步指令后进入现有即时执行器。以下快捷键基于应用的默认设置，改过键位时需用 Dry-run 核对。

规则数据在 `src/freefall/mac_skills.py`，只把**整句用户输入**变成单步指令（一次按键、一次滚动或一次打开），不发送消息、不根据屏幕文字猜点击、不保存用户请求。完整来源链接见文末。

## 先试三句

先完全退出旧版本，从本分支根目录执行 `make app && open app/build/Freefall.app`。构建要求见 [Ventura 说明](ventura.md)。使用独立服务时需运行本版本的 Python 服务。选择 Dry-run 和目标 Safari，分别说“新建标签页”“选中地址栏”“往下滚一点”。前两句应产生 ⌘T、⌘L，第三句应产生短距离滚动。换到访达后，“新建标签页”不再套用 Safari 的规则。

更多可以试的单句（说出或输入整句，可带“请帮我……”“……。”）：

| 所在应用 | 试一试 |
| --- | --- |
| Safari、Chrome、Edge、Firefox | 新建标签页、切到第三个标签页、下一个标签页、页内查找、选中地址栏、刷新网页、恢复关闭的标签页、收藏当前网页、开发者工具（Chrome/Edge）、打开阅读器（Safari） |
| 访达 | 前往文件夹、上一级目录、打开下载文件夹、新建文件夹、显示隐藏文件、复制文件路径、切换到列表视图、显示简介 |
| VS Code | 快速打开文件、打开命令面板、全局搜索、跳转到行、保存文件、切换侧边栏、拆分编辑器、打开扩展、切换行注释 |
| Xcode | 快速打开文件、构建项目、运行项目、运行测试、清理构建、在工作区查找 |
| 终端 | 查找终端输出、新建标签页、下一个标签页、清空终端屏幕、放大终端字体 |
| 文本编辑 / 计算器 | 新建文稿、查找文稿内容、字体面板、科学计算器、基础计算器 |
| 信息、邮件 | 搜索对话、新建邮件草稿、回复邮件、回复全部、转发邮件 |
| 备忘录、日历、提醒事项 | 搜索所有备忘录、新建备忘录、回到今天、周视图、新建日程、新建提醒事项 |
| 预览、QuickTime Player | 下一页、上一页、下翻一屏、实际大小、适合窗口大小、裁剪视频、全屏播放 |
| 音乐、地图、活动监视器 | 搜索音乐、搜索地点、查看CPU、查看内存、筛选进程 |
| 微信 | 打开微信、全局搜索、微信截图、新建群聊 |
| WPS Office | 新建文档、保存文档、查找文档内容、打印文档、撤销 |
| ChatGPT | 新建对话、查找对话内容、切换侧边栏、开始语音聊天、打开ChatGPT设置 |
| IINA | 下一个视频、加速播放、恢复原速、保存当前帧截图、静音、全屏播放、字幕面板、画中画 |
| Keka、JetBrains Gateway | 显示任务队列、打开偏好设置、查找操作、转到文件 |
| Keynote、PowerPoint、Word、Excel | 播放演示文稿、文档内查找、查找单元格 |

> 微信、QQ、腾讯会议等聊天或会议应用：需要确认对象、发送消息、结束会议或使用回车的动作留给原流程与确认弹窗，内置规则只做打开应用、搜索、截图等单步操作。

## 如何适配本机

- 优先使用目标应用，其次使用客户端报告的前台应用。发出快捷键前再次比对最新报告；应用变化或有按键按住时停止。客户端和系统之间可能存在状态更新延迟。
- 针对中文应用名、英文应用名和常见别名建立映射（见 `APPS`）。应用自行启动本机服务并完成所有者验证后，每次连接在后台建立一次内存索引。只读取系统和用户常用应用目录第一层的 .app 文件名，不读文档或窗口历史。用“打开应用 软件名”尝试其他已安装程序。索引仅对唯一、名称合规的程序生效，不写盘，也不把整份索引放进提示词。显式内置别名仍由 macOS 客户端解析。新装软件后重新连接可刷新。
- 内置规则**不含**回车、删除、空格键的即时按键（避免误发送、误删或触发滚动），聊天类应用也不内置“发送”快捷键；发送、删除、付款、输入密码仍走原有确认条。
- 在 Settings → Privacy → Notes for one app 填入你改过的快捷键或工作习惯。应用笔记会随对应请求提供给规划模型。存在个人笔记时优先采用笔记，省去内置的规划提示。静态快捷键规则与个人笔记相互独立，改过默认快捷键时请先模拟验证。需要关闭内置技能时，将 `mac_skills = false` 放入 `~/.config/freefall/config.toml` 顶层，退出并重新打开应用。
- 多步任务只在第一轮规划、当前应用和意图匹配时加入一条短提示（`GUIDANCE`，约 1–3 句操作建议）。语音识别、风险判断和 Live 仍可能使用配置的模型。原有安全门、确认、私密范围和任务中断保持生效。Background 不会强行切到前台；锁定目标应用时不能跨应用执行。
- 指定服务商、历史重放、其他工具转交的文本、Guide 和独立 Live 工具调用不使用新增即时规则。关掉会话计时时不新增文件。开启计时后，stt_ready 记录释放后语音处理到转写就绪的等待，confirm_wait 记录确认请求的往返。原始 JSONL 可能包含输入原文，请留在本机。

## 已安装软件的操作速查

以下均为**应用默认键位**。按应用分组生效：例如“新建标签页”在 Safari 是 ⌃Tab 之外的 ⌘T，在 Chrome 是 ⌘T，“下一个标签页”在 Chrome 是 ⌥⌘→、在 Safari/Terminal 是 ⌃Tab、在 Firefox 是 ⌃Page Down。

### 浏览器（Safari、Google Chrome、Microsoft Edge、Firefox）

通用：新建标签页 ⌘T · 下一个标签页 ⌃Tab（Chrome ⌥⌘→，Edge ⌘Page Down，Firefox ⌃Page Down）· 上一个标签页 ⌃⇧Tab（Chrome ⌥⌘←，Edge ⌘Page Up，Firefox ⌃Page Up）· 地址栏 ⌘L · 页内查找 ⌘F · 查找下一个 ⌘G · 查找上一个 ⌥⇧G · 后退 ⌘[ · 前进 ⌘] · 放大/缩小 ⌘+ / ⌘- · 实际大小 ⌘0 · 刷新 ⌘R · 关闭标签页 ⌘W · 恢复关闭的标签页 ⌘⇧T · 添加书签 ⌘D · 第 1–8 个标签页 ⌘1–⌘8 · 最后一个标签页 ⌘9。

| 应用 | 额外内置 | 来源 |
| --- | --- | --- |
| Safari | 主页 ⌘⇧H · 阅读器 ⌘⇧R · 加入阅读列表 ⌘⇧D · 书签边栏 ⌃⌘1 · 阅读列表边栏 ⌃⌘2 · 标签页概览 ⌘⇧\\ | Apple 支持 cpsh003 |
| Google Chrome | 下载内容 ⌘⇧J · 历史记录 ⌘Y · 书签栏 ⌘⇧B · 书签管理器 ⌥⌘B · 开发者工具 ⌥⌘I · 网页源代码 ⌥⌘U · 强制刷新 ⌘⇧R | Google 支持 157179（Mac 部分） |
| Microsoft Edge | 下载内容 ⌥⌘L · 历史记录 ⌘Y · 收藏夹栏 ⌘⇧B · 开发者工具 ⌥⌘I · 强制刷新 ⌘⇧R | Microsoft Edge 快捷键文档 |
| Firefox | 强制刷新 ⌘⇧R | Mozilla 快捷键文档 |

### 访达（Finder）

前往文件夹 ⌘⇧G · 上一级目录 ⌘↑ · 上一个/下一个文件夹 ⌘[ / ⌘] · 图标/列表/分栏/画廊视图 ⌘1/⌘2/⌘3/⌘4 · 搜索文件 ⌘F · 显示简介 ⌘I · 下载文件夹 ⌥⌘L · 桌面 ⌘⇧D · 文稿 ⌘⇧O · 新建访达窗口 ⌘N · 新建访达标签页 ⌘T · 关闭窗口 ⌘W · 新建文件夹 ⌘⇧N · 制作副本 ⌘D · 个人文件夹 ⌘⇧H · 应用程序文件夹 ⌘⇧A · 实用工具文件夹 ⌘⇧U · 显示隐藏文件 ⌘⇧. · 复制文件路径 ⌥⌘C · 移动文件到此处 ⌥⌘V。（来源：Apple 支持 102650）

### 开发工具

| 应用 | 内置快捷键 | 来源 |
| --- | --- | --- |
| VS Code | 快速打开文件 ⌘P · 命令面板 ⌘⇧P · 全局搜索 ⌘⇧F · 文件内查找 ⌘F · 跳转到行 ⌃G · 转到符号 ⌘⇧O · 新建文件 ⌘N · 打开文件 ⌘O · 保存 ⌘S · 关闭编辑器 ⌘W · 侧边栏 ⌘B · 底部面板 ⌘J · 资源管理器 ⌘⇧E · 扩展 ⌘⇧X · 行注释 ⌘/ · 拆分编辑器 ⌘\\ | VS Code macOS 快捷键 PDF |
| Xcode | 快速打开文件 ⌘⇧O · 构建 ⌘B · 运行 ⌘R · 测试 ⌘U · 停止 ⌘. · 清理构建 ⌘⇧K · 在工作区查找 ⌘⇧F · 导航栏 ⌘0 · 检查器 ⌥⌘0 | Apple Xcode 文档 |
| 终端 | 下一个/上一个标签页 ⌃Tab / ⌃⇧Tab · 查找输出 ⌘F · 新建标签页 ⌘T · 新建窗口 ⌘N · 关闭标签页 ⌘W · 清屏 ⌘K · 放大/缩小字体 ⌘+ / ⌘- · 默认字体大小 ⌘0 | Apple Terminal 使用手册 |
| JetBrains Gateway | 查找操作 ⌘⇧A · 转到文件 ⌘⇧O · 在路径中查找 ⌘⇧F · 设置 ⌘, | JetBrains 默认 macOS 键位表 |

### 系统自带应用

| 应用 | 内置快捷键 | 说明 |
| --- | --- | --- |
| 文本编辑 | 新建 ⌘N · 打开 ⌘O · 保存 ⌘S · 查找 ⌘F · 字体面板 ⌘T · 转为纯文本 ⌘⇧T | 保存前核对窗口与文件 |
| 计算器 | 基础 ⌘1 · 科学 ⌘2 · 编程 ⌘3 · 复制结果 ⌘C · 粘贴 ⌘V | 也可直接点击按键；先核对算式 |
| 信息 | 搜索对话 ⌘F · 新建信息 ⌘N | 不自动发送 |
| 邮件 | 新建草稿 ⌘N · 新建查看窗口 ⌥⌘N · 回复 ⌘R · 回复全部 ⌘⇧R · 转发 ⌘⇧F | 发件前核对收件人，发送走确认 |
| 备忘录 | 搜索全部 ⌥⌘F · 列表/画廊 ⌘1/⌘2 · 主窗口 ⌘0 · 新建 ⌘N · 当前备忘录内查找 ⌘F · 新建文件夹 ⌘⇧N | Apple Notes 使用手册 |
| 提醒事项 | 新建提醒 ⌘N · 搜索 ⌘F | 核对所属列表与日期 |
| 日历 | 今天 ⌘T · 日/周/月/年视图 ⌘1–⌘4 · 新建日程 ⌘N · 搜索 ⌘F · 刷新 ⌘R | Apple Calendar 使用手册 |
| 预览 | 下一页/上一页 ⌥↓/⌥↑ · 翻屏 Page Down/Page Up · 放大/缩小 ⌘+ / ⌘- · 实际大小 ⌘0 · 适合窗口 ⌘9 · 检查器 ⌘I | PDF/图片标注在工具栏 |
| QuickTime Player | 打开影片 ⌘O · 裁剪 ⌘T · 全屏 ⌃⌘F | 空格播放（空格不进入即时按键） |
| 音乐 | 搜索 ⌘F | — |
| 地图 | 搜索 ⌘F | — |
| 活动监视器 | CPU/内存/能耗/磁盘/网络 ⌘1–⌘5 · 筛选进程 ⌘F | 退出进程仍需确认 |
| Keynote / PowerPoint | Keynote：播放演示文稿 ⌥⌘P | PowerPoint 在“幻灯片放映”选项卡核对起始页 |
| Word / Excel | Word：文档内查找 ⌘F；Excel：查找 ⌃F | 复核工作表与选区 |

以下应用只内置了**打开**别名与首轮规划提示，没有硬编码快捷键（菜单或版本差异较大）：照片、图书、无边记、便笺、App Store、系统设置、磁盘工具、截屏、控制台、脚本编辑器、系统信息、钥匙串访问、Grapher、自动操作、快捷指令、语音备忘录、FaceTime、通讯录、字体册、天气、股市、时钟、词典、新闻、播客、视频、家庭、查找、图像捕捉、拍照亭、Chess、Siri、Time Machine、调度中心、启动台、AirPort 实用工具、音频 MIDI 设置、启动转换助理、迁移助理、VoiceOver 实用工具、OpenCode、CC Switch、Tailscale、UURemote、BoteMusic、EchoMusic、batt、樱花云、Freefall。

### 第三方应用

| 应用 | 内置快捷键或别名 | 来源/说明 |
| --- | --- | --- |
| 微信 | 打开微信/WeChat · 全局搜索 ⌘F（全局搜索含网络搜索，不等于只搜聊天）· 微信截图 ⌘⇧A · 新建群聊 ⌘N · 关闭聊天窗口 ⌘W | 微信 Mac 版官方与使用说明；聊天搜索框没有快捷键，需要点击；发送消息走原流程与确认，不内置回车键 |
| QQ | 打开 QQ/腾讯QQ | QQ Mac 版；快捷键随版本和设置变化，聊天请让模型或用户点击搜索框并核对对话对象 |
| WPS Office | 打开 WPS（`wpsoffice`）· 新建 ⌘N · 打开 ⌘O · 保存 ⌘S · 查找 ⌘F · 关闭 ⌘W · 打印 ⌘P · 撤销 ⌘Z · 重做 ⌘⇧Z | WPS for Mac 官方快捷键与 WPS 帮助中心 |
| ChatGPT 桌面版 | 打开 ChatGPT · 新对话 ⌘N · 搜索文件 ⌘P（Codex）· 查找对话 ⌘F · 查找下一个/上一个 ⌘G / ⌥⇧G · 命令菜单 ⌘⇧P · 侧边栏 ⌘B · 底部面板 ⌘J · 关闭标签页 ⌘W · 恢复标签页 ⌘⇧T · 上/下一个对话 ⌥⌘←/→ · 设置 ⌘, · 开始语音聊天 ⌃⇧V · 浏览/批注模式 ⌘⇧. · 活动视图 ⌥⌘U | learn.chatgpt.com/docs/reference/commands.md；任意位置按 Option+Space 打开 Chat Bar（空格不进即时按键，会由模型按 Dry-run 核对） |
| IINA | 下一帧 ⌥→ · 上一帧 ⌥← · 下一个/上一个视频 ⌘→/⌘← · 保存当前帧截图 ⌘S · 减速/加速 ⌘[/⌘] · 原速 ⌘\\ · 停止 ⌘. · 静音 ⌘/ · 窗口 50%/100%/200% ⌘0/⌘1/⌘2 · 全屏 ⌃⌘F · 画中画 ⌃⌘P · 置顶 ⌃⌘T · 字幕/音频/视频面板 ⇧⌘S/⇧⌘A/⇧⌘V · 播放列表 ⇧⌘P · 章节 ⇧⌘C · 偏好设置 ⌘, | IINA 默认键位文件 `iina-default-input.conf`；空格播放/暂停与方向键快进走模型或鼠标 |
| Keka | 打开 Keka · 偏好设置 ⌘, · 任务队列 ⌘0 | Keka 文档/使用指南；压缩/解压可在 Finder 拖放或右键“服务” |
| 腾讯会议 | 打开 腾讯会议/TencentMeeting | 快捷键在客户端 设置 → 快捷键 自定义（开启/关闭麦克风、视频、共享屏幕、录制等），没有固定默认值；由 planner 点击会议工具栏 |
| 其他第三方 | OpenCode、CC Switch、Tailscale、UURemote（UU远程）、BoteMusic、EchoMusic、batt、樱花云、Freefall | 提供打开别名与首轮提示；未内置无法核实的快捷键 |

## 测试

在安装依赖的项目根目录执行以下命令。模拟客户端对命令即时应答，不会实际按键或联网。

```bash
.venv/bin/python -m unittest discover -s tests -p test_mac_skills.py -v
```

对照同一个起始页面、同一种任务和相同模型，分别统计任务开始到首次调度、完整任务耗时、实际成功率及调用次数。用按住说话测试时还要记录转写等待。task_start 中的 instant 仅代表跳过规划器，不能据此判断识别和风险判断也没调用模型。

## 操作文档来源

- Apple：[Mac 键盘快捷键](https://support.apple.com/zh-cn/102650) · [macOS 使用手册](https://support.apple.com/guide/mac-help/cpmh0011/mac) · [Safari 键盘快捷键和手势](https://support.apple.com/zh-cn/guide/safari/cpsh003/mac) · [Terminal 键盘快捷键](https://support.apple.com/guide/terminal/keyboard-shortcuts-trmlshtcts/mac) · [信息](https://support.apple.com/zh-hans/guide/messages/ichtc78b3bff/mac) · [邮件](https://support.apple.com/guide/mail/mlhlb94f262b/mac) · [备忘录](https://support.apple.com/zh-cn/guide/notes/apd46c25187e/mac) · [日历](https://support.apple.com/guide/calendar/ical002/mac) · [预览](https://support.apple.com/guide/preview/keyboard-shortcuts-cpprvw0003/mac) · [Keynote](https://support.apple.com/guide/keynote/keyboard-shortcuts-tanfde4a3e6d/15.4/mac/1.0) · [Xcode 查找与重构](https://developer.apple.com/documentation/xcode/finding-and-refactoring-code)
- 浏览器：[Chrome 键盘快捷键](https://support.google.com/chrome/answer/157179?hl=zh-Hans) · [Microsoft Edge 键盘快捷键](https://support.microsoft.com/zh-cn/edge/keyboard-shortcuts-in-microsoft-edge) · [Firefox 键盘快捷键](https://support.mozilla.org/zh-CN/kb/keyboard-shortcuts-perform-firefox-tasks-quickly)
- 开发工具：[VS Code macOS 快捷键](https://code.visualstudio.com/shortcuts/keyboard-shortcuts-macos.pdf) · [跨文件搜索](https://code.visualstudio.com/docs/editing/codebasics) · [JetBrains 默认 macOS 键位表](https://www.jetbrains.com/help/idea/reference-keymap-mac-default.html)
- 第三方：[微信 Mac 版（App Store）](https://apps.apple.com/cn/app/id836500024) · [QQ Mac 版](https://im.qq.com/macqq/) · [WPS Office 快捷键](https://www.wps.cn/) · [腾讯会议快捷键帮助](https://meeting.tencent.com/support/topic/447) · [ChatGPT 桌面版命令与快捷键](https://learn.chatgpt.com/docs/reference/commands.md) · [ChatGPT Chat Bar（Option+Space）](https://help.openai.com/en/articles/9295241-how-to-launch-the-chat-bar) · [IINA 默认键位配置](https://github.com/iina/iina/blob/develop/iina/config/iina-default-input.conf) · [Keka](https://www.keka.io/)
- Microsoft Office：[PowerPoint 放映快捷键](https://support.microsoft.com/en-us/accessibility/powerpoint/use-keyboard-shortcuts-to-deliver-powerpoint-presentations) · [Word 快捷键](https://support.microsoft.com/en-us/accessibility/word/keyboard-shortcuts-in-word) · [Excel 查找](https://support.microsoft.com/en-us/excel/get-started/find-or-replace-text-and-numbers-on-a-worksheet)
