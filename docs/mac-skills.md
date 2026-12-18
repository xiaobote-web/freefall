# Mac 版中文操作技能

这个版本把中文指令识别放在 Freefall 自己的任务入口。安装后在普通输入框或按住说话的转写结果中生效，无需安装其他助手。默认开启。既有例程优先，命中单步指令后进入现有即时执行器。以下快捷键基于应用的默认设置，改过键位时需用 Dry-run 核对。

## 先试三句

先完全退出旧版本，从本分支根目录执行 `make app && open app/build/Freefall.app`。构建要求见 [Ventura 说明](ventura.md)。使用独立服务时需运行本版本的 Python 服务。选择 Dry-run 和目标 Safari，分别说“新建标签页”“选中地址栏”“往下滚一点”。前两句应产生 ⌘T、⌘L，第三句应产生短距离滚动。换到访达后，“新建标签页”不再套用 Safari 的规则。

| 应用 | 试一试 |
| --- | --- |
| Safari、Chrome、Edge、Firefox | 新建标签页、切到第三个标签页、下一个标签页、页内查找、选中地址栏 |
| 访达 | 前往文件夹、上一级目录、打开下载文件夹、切换到列表视图 |
| VS Code | 快速打开文件、打开命令面板、全局搜索、跳转到行 |
| Xcode | 快速打开文件 |
| 终端 | 查找终端输出、下一个标签页 |
| 信息、邮件 | 搜索对话、新建邮件草稿 |
| 备忘录、日历 | 搜索所有备忘录、回到今天、周视图 |
| 预览 | 下一页、上一页、下翻一屏 |
| Keynote、Word、Excel | 播放演示文稿、文档内查找、查找单元格 |
| 微信、PowerPoint | 打开微信、打开 PowerPoint。需要确认对象、发送消息或使用回车的操作留给原流程 |

## 如何适配本机

- 优先使用目标应用，其次使用客户端报告的前台应用。发出快捷键前再次比对最新报告；应用变化或有按键按住时停止。客户端和系统之间可能存在状态更新延迟。
- 针对中文应用名、英文应用名和常见别名建立映射。应用自行启动本机服务并完成所有者验证后，每次连接在后台建立一次内存索引。只读取系统和用户常用应用目录第一层的 .app 文件名，不读文档或窗口历史。用“打开应用 软件名”尝试其他已安装程序。索引仅对唯一、名称合规的程序生效，不写盘，也不把整份索引放进提示词。显式内置别名仍由 macOS 客户端解析。新装软件后重新连接可刷新。
- 在 Settings → Privacy → Notes for one app 填入你改过的快捷键或工作习惯。应用笔记会随对应请求提供给规划模型。存在个人笔记时优先采用笔记，省去内置的规划提示。静态快捷键规则与个人笔记相互独立，改过默认快捷键时请先模拟验证。需要关闭内置技能时，将 `mac_skills = false` 放入 ~/.config/freefall/config.toml 顶层，退出并重新打开应用。
- 多步任务只在第一轮规划、当前应用和意图匹配时加入一条短提示。语音识别、风险判断和 Live 仍可能使用配置的模型。原有安全门、确认、私密范围和任务中断保持生效。Background 不会强行切到前台；锁定目标应用时不能跨应用执行。
- 指定服务商、历史重放、其他工具转交的文本、Guide 和独立 Live 工具调用不使用新增即时规则。关掉会话计时时不新增文件。开启计时后，stt_ready 记录释放后语音处理到转写就绪的等待，confirm_wait 记录确认请求的往返。原始 JSONL 可能包含输入原文，请留在本机。

## 测试

在安装依赖的项目根目录执行以下命令。模拟客户端对命令即时应答，不会实际按键或联网。

```bash
.venv/bin/python -m unittest discover -s tests -p test_mac_skills.py -v
```

对照同一个起始页面、同一种任务和相同模型，分别统计任务开始到首次调度、完整任务耗时、实际成功率及调用次数。用按住说话测试时还要记录转写等待。task_start 中的 instant 仅代表跳过规划器，不能据此判断识别和风险判断也没调用模型。

## 操作文档

以下是内置规则的参考资料。不同软件的同一操作可能使用不同组合键。微信仅按发布方提供的应用身份和功能分类，未推断私有快捷键。

- [访达与通用操作](https://support.apple.com/zh-cn/102650) · [Safari](https://support.apple.com/zh-cn/guide/safari/cpsh003/mac) · [Chrome](https://support.google.com/chrome/answer/157179?hl=en) · [Edge](https://support.microsoft.com/zh-cn/edge/keyboard-shortcuts-in-microsoft-edge) · [Firefox](https://support.mozilla.org/en-US/kb/keyboard-shortcuts-perform-firefox-tasks-quickly)
- [VS Code](https://code.visualstudio.com/shortcuts/keyboard-shortcuts-macos.pdf) · [跨文件搜索](https://code.visualstudio.com/docs/editing/codebasics) · [Xcode](https://developer.apple.com/documentation/xcode/finding-and-refactoring-code) · [终端](https://support.apple.com/guide/terminal/keyboard-shortcuts-trmlshtcts/mac)
- [微信 Mac 版](https://apps.apple.com/cn/app/id836500024) · [信息](https://support.apple.com/zh-hans/guide/messages/ichtc78b3bff/mac) · [邮件](https://support.apple.com/guide/mail/mlhlb94f262b/mac)
- [备忘录](https://support.apple.com/zh-cn/guide/notes/apd46c25187e/mac) · [日历](https://support.apple.com/guide/calendar/ical002/mac) · [预览](https://support.apple.com/guide/preview/keyboard-shortcuts-cpprvw0003/mac)
- [Keynote](https://support.apple.com/guide/keynote/keyboard-shortcuts-tanfde4a3e6d/15.4/mac/1.0) · [PowerPoint](https://support.microsoft.com/en-us/accessibility/powerpoint/use-keyboard-shortcuts-to-deliver-powerpoint-presentations) · [Word](https://support.microsoft.com/en-us/accessibility/word/keyboard-shortcuts-in-word) · [Excel](https://support.microsoft.com/en-us/excel/get-started/find-or-replace-text-and-numbers-on-a-worksheet)
