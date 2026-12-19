"""Local macOS task skills. Only whole, user-originated phrases become commands.

The server passes the result to the existing instant executor. Never send input
from here, infer a click from screen text, or store user requests. Documentation
and examples are in docs/mac-skills.md.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from . import instant

# App display names, including localized names reported by NSRunningApplication.
# First item also names the bundle file for the client's existing open resolver,
# so it must match the .app file name exactly.
APPS = {
    # Browsers
    "safari": ("Safari", "Safari浏览器", "Safari 浏览器"),
    "chrome": ("Google Chrome", "Chrome", "谷歌浏览器"),
    "edge": ("Microsoft Edge", "Edge", "Edge浏览器"),
    "firefox": ("Firefox", "火狐", "火狐浏览器"),
    # System apps, utilities and editors
    "finder": ("Finder", "访达"),
    "terminal": ("Terminal", "终端"),
    "vscode": ("Visual Studio Code", "Code", "VSCode", "VS Code"),
    "xcode": ("Xcode",),
    "textedit": ("TextEdit", "文本编辑"),
    "calculator": ("Calculator", "计算器"),
    "messages": ("Messages", "信息"),
    "mail": ("Mail", "邮件"),
    "notes": ("Notes", "备忘录"),
    "reminders": ("Reminders", "提醒事项"),
    "calendar": ("Calendar", "日历"),
    "preview": ("Preview", "预览"),
    "quicktime": ("QuickTime Player", "QuickTime", "QuickTime播放器", "QuickTime 播放器"),
    "photos": ("Photos", "照片"),
    "music": ("Music", "音乐"),
    "maps": ("Maps", "地图"),
    "books": ("Books", "图书"),
    "freeform": ("Freeform", "无边记"),
    "stickies": ("Stickies", "便笺"),
    "appstore": ("App Store", "应用商店"),
    "systemsettings": ("System Settings", "系统设置", "系统偏好设置"),
    "activity": ("Activity Monitor", "活动监视器"),
    "diskutility": ("Disk Utility", "磁盘工具"),
    "screenshot": ("Screenshot", "截屏", "截图", "截屏工具"),
    "console": ("Console", "控制台"),
    "scripteditor": ("Script Editor", "脚本编辑器"),
    "systeminfo": ("System Information", "系统信息"),
    "keychain": ("Keychain Access", "钥匙串访问"),
    "grapher": ("Grapher",),
    "automator": ("Automator", "自动操作"),
    "shortcuts": ("Shortcuts", "快捷指令"),
    "voicememos": ("VoiceMemos", "Voice Memos", "语音备忘录"),
    "facetime": ("FaceTime",),
    "contacts": ("Contacts", "通讯录"),
    "fontbook": ("Font Book", "字体册"),
    "weather": ("Weather", "天气"),
    "stocks": ("Stocks", "股市"),
    "clock": ("Clock", "时钟"),
    "dictionary": ("Dictionary", "词典"),
    "news": ("News", "新闻"),
    "podcasts": ("Podcasts", "播客"),
    "tv": ("TV", "视频"),
    "home": ("Home", "家庭"),
    "findmy": ("FindMy", "Find My", "查找"),
    "imagecapture": ("Image Capture", "图像捕捉"),
    "photobooth": ("Photo Booth", "拍照亭"),
    "chess": ("Chess", "国际象棋"),
    "siri": ("Siri",),
    "timemachine": ("Time Machine", "时间机器"),
    "missioncontrol": ("Mission Control", "调度中心"),
    "launchpad": ("Launchpad", "启动台"),
    "airport": ("AirPort Utility", "AirPort 实用工具"),
    "audiomidi": ("Audio MIDI Setup", "音频 MIDI 设置"),
    "bootcamp": ("Boot Camp Assistant", "启动转换助理"),
    "migration": ("Migration Assistant", "迁移助理"),
    "voiceover": ("VoiceOver Utility", "VoiceOver 实用工具"),
    # Productivity apps (installed or commonly added)
    "keynote": ("Keynote", "Keynote 讲演", "Keynote讲演"),
    "ppt": ("Microsoft PowerPoint", "PowerPoint", "PPT"),
    "word": ("Microsoft Word", "Word"),
    "excel": ("Microsoft Excel", "Excel"),
    # Third-party apps installed on this Mac
    "wechat": ("WeChat", "微信", "Weixin"),
    "qq": ("QQ", "腾讯QQ"),
    "wps": ("wpsoffice", "WPS Office", "WPS", "WPS办公"),
    "chatgpt": ("ChatGPT", "Chat GPT"),
    "iina": ("IINA",),
    "keka": ("Keka",),
    "tencentmeeting": ("TencentMeeting", "腾讯会议", "Tencent Meeting"),
    "gateway": ("JetBrains Gateway", "Gateway"),
    "opencode": ("OpenCode",),
    "ccswitch": ("CC Switch", "CCSwitch"),
    "tailscale": ("Tailscale",),
    "uurremote": ("UURemote", "UU远程", "网易UU远程"),
    "bote": ("BoteMusic",),
    "echo": ("EchoMusic",),
    "batt": ("batt", "batt 电池"),
    "sakura": ("樱花云",),
    "freefall": ("Freefall",),
}
NAMES = {name.casefold(): key for key, names in APPS.items() for name in names}
FOLDERS = {
    "下载文件夹": "downloads",
    "下载目录": "downloads",
    "桌面文件夹": "desktop",
    "文稿文件夹": "documents",
    "文档文件夹": "documents",
    "图片文件夹": "pictures",
    "应用程序文件夹": "applications",
    "个人文件夹": "home",
}
BROWSERS = ("safari", "chrome", "edge", "firefox")
TABS = {
    "cmd+t": "新建标签页|新建标签|打开新标签页|开个新标签页|开一个新标签页|新开一个标签页",
    "control+tab": "下一个标签页|切到下一个标签页|切换到下一个标签页|下个标签页",
    "control+shift+tab": "上一个标签页|切到上一个标签页|切换到上一个标签页|上个标签页",
}
WEB = {
    **TABS,
    "cmd+l": "选中地址栏|定位地址栏|聚焦地址栏|跳到地址栏|打开地址栏",
    "cmd+f": "查找当前页面|在页面中查找|页内查找|页内搜索|网页内查找|打开页内搜索",
    "cmd+g": "查找下一个|查找下一处|下一个匹配项",
    "cmd+shift+g": "查找上一个|查找上一处|上一个匹配项",
    "cmd+[": "返回上一页|网页后退|后退一页",
    "cmd+]": "前进一页|网页前进",
    "cmd+=": "放大网页|放大页面",
    "cmd+-": "缩小网页|缩小页面",
    "cmd+0": "恢复网页大小|实际大小|重置页面缩放|恢复默认缩放",
    "cmd+r": "刷新网页|刷新当前页面|重新加载网页|重新加载页面",
    "cmd+w": "关闭当前标签页|关闭这个标签页|关掉当前标签页|关闭标签页",
    "cmd+shift+t": "恢复关闭的标签页|重新打开关闭的标签页|恢复刚关闭的标签页|重新打开刚才关闭的标签页",
    "cmd+d": "收藏当前网页|添加书签|把当前网页加入书签",
    "cmd+9": "最后一个标签页|切到最后一个标签页",
}
for index, cn in enumerate("一二三四五六七八", 1):
    WEB[f"cmd+{index}"] = f"切到第{index}个标签页|切到第{cn}个标签页|第{cn}个标签页"
SHORTCUTS = {
    "safari": {
        **WEB,
        "cmd+shift+h": "前往主页|打开主页",
        "cmd+shift+r": "打开阅读器|进入阅读模式|阅读模式",
        "cmd+shift+d": "添加到阅读列表|加入阅读列表",
        "control+cmd+1": "显示书签边栏|隐藏书签边栏|书签边栏",
        "control+cmd+2": "显示阅读列表边栏|隐藏阅读列表边栏|阅读列表边栏",
        "cmd+shift+\\": "显示标签页概览|标签页概览|显示所有标签页",
    },
    "chrome": {
        **WEB,
        "cmd+shift+j": "查看下载记录|显示下载记录|打开下载内容",
        "cmd+y": "查看浏览历史|浏览历史|历史记录",
        "cmd+shift+b": "显示书签栏|隐藏书签栏|切换书签栏",
        "cmd+option+b": "书签管理器|打开书签管理器|管理书签",
        "cmd+option+i": "开发者工具|打开开发者工具|显示开发者工具",
        "cmd+option+u": "查看网页源代码|显示网页源代码|网页源代码",
        "cmd+shift+r": "强制刷新页面|强制重新加载页面|忽略缓存刷新",
    },
    "edge": {
        **WEB,
        "cmd+option+l": "查看下载记录|显示下载记录|打开下载内容",
        "cmd+y": "查看浏览历史|浏览历史|历史记录",
        "cmd+shift+b": "显示收藏夹栏|隐藏收藏夹栏|切换收藏夹栏",
        "cmd+option+i": "开发者工具|打开开发者工具|显示开发者工具",
        "cmd+shift+r": "强制刷新页面|强制重新加载页面|忽略缓存刷新",
    },
    "firefox": {
        **WEB,
        "cmd+shift+r": "强制刷新页面|强制重新加载页面|忽略缓存刷新",
    },
    "finder": {
        "cmd+shift+g": "前往文件夹|打开前往文件夹|输入文件夹路径",
        "cmd+up": "上一级目录|返回上级目录|回到上一级|上一级文件夹",
        "cmd+[": "上一个文件夹|返回上个文件夹",
        "cmd+]": "下一个文件夹|前进到下个文件夹",
        "cmd+1": "图标视图|切换到图标视图",
        "cmd+2": "列表视图|切换到列表视图|以列表显示",
        "cmd+3": "分栏视图|切换到分栏视图",
        "cmd+4": "画廊视图|切换到画廊视图",
        "cmd+f": "搜索文件|查找文件|打开文件搜索",
        "cmd+i": "显示简介|查看文件简介",
        "cmd+option+l": "前往下载文件夹|打开下载文件夹|打开下载目录",
        "cmd+shift+d": "前往桌面|打开桌面文件夹",
        "cmd+shift+o": "前往文稿|打开文稿文件夹",
        "cmd+n": "新建访达窗口|新开访达窗口|新建窗口",
        "cmd+t": "新建访达标签页|新开访达标签页",
        "cmd+w": "关闭访达窗口|关闭当前访达窗口|关闭当前窗口",
        "cmd+shift+n": "新建文件夹|创建新文件夹|新建一个文件夹",
        "cmd+d": "制作副本|复制所选文件|创建副本",
        "cmd+shift+h": "前往个人文件夹|打开个人文件夹",
        "cmd+shift+a": "前往应用程序文件夹|打开应用程序文件夹",
        "cmd+shift+u": "前往实用工具文件夹|打开实用工具文件夹",
        "cmd+shift+.": "显示隐藏文件|隐藏隐藏文件|切换隐藏文件显示",
        "cmd+option+c": "复制文件路径|拷贝文件路径|复制路径",
        "cmd+option+v": "移动文件到这里|移动项目到此处|剪切移动文件",
    },
    "vscode": {
        "cmd+p": "快速打开文件|打开文件搜索|快速打开|按文件名查找",
        "cmd+shift+p": "命令面板|打开命令面板|显示命令面板",
        "cmd+shift+f": "全局搜索|打开全局搜索|搜索整个项目|跨文件搜索|查找项目文本",
        "cmd+f": "文件内查找|搜索当前文件|查找当前文件",
        "control+g": "跳转到行|转到行号|打开行号跳转",
        "cmd+shift+o": "转到文件中的符号|查找当前文件符号",
        "cmd+n": "新建文件|新建文本文件|新建代码文件",
        "cmd+o": "打开文件|打开本地文件",
        "cmd+s": "保存当前文件|保存文件",
        "cmd+w": "关闭当前编辑文件|关闭编辑器|关闭当前编辑标签页",
        "cmd+b": "显示侧边栏|隐藏侧边栏|切换侧边栏",
        "cmd+j": "显示底部面板|隐藏底部面板|切换底部面板",
        "cmd+shift+e": "打开资源管理器|显示资源管理器|文件资源管理器",
        "cmd+shift+x": "打开扩展|扩展市场|打开扩展面板",
        "cmd+/": "切换行注释|注释当前行|取消注释|注释代码",
        "cmd+\\": "拆分编辑器|分屏编辑|向右拆分",
    },
    "xcode": {
        "cmd+shift+o": "快速打开文件|快速打开|按文件名查找",
        "cmd+b": "构建项目|编译项目|构建应用|构建",
        "cmd+r": "运行项目|运行应用|运行",
        "cmd+u": "运行测试|执行测试|测试项目",
        "cmd+.": "停止运行|停止运行项目|停止",
        "cmd+shift+k": "清理构建|清理项目|清理构建文件夹",
        "cmd+shift+f": "在工作区查找|全项目搜索|在工作区中搜索",
        "cmd+0": "显示导航栏|隐藏导航栏|切换导航栏",
        "cmd+option+0": "显示检查器|隐藏检查器|切换检查器",
    },
    "terminal": {
        "control+tab": TABS["control+tab"],
        "control+shift+tab": TABS["control+shift+tab"],
        "cmd+f": "查找终端输出|搜索终端输出",
        "cmd+t": "新建终端标签页|新建标签页|新开终端标签页",
        "cmd+n": "新建终端窗口|新开终端窗口|新建窗口",
        "cmd+w": "关闭当前终端标签页|关闭终端标签页|关闭终端窗口",
        "cmd+k": "清空终端屏幕|清屏|清除终端屏幕|清除终端显示",
        "cmd+=": "放大终端字体|放大字体",
        "cmd+-": "缩小终端字体|缩小字体",
        "cmd+0": "恢复默认字体大小|恢复终端默认字体",
    },
    "textedit": {
        "cmd+n": "新建文稿|新建文本文件|新建文档",
        "cmd+o": "打开文稿|打开文本文件|打开文件",
        "cmd+s": "保存文稿|保存文件|保存当前文稿",
        "cmd+f": "查找文稿内容|文稿内查找|查找当前文稿",
        "cmd+t": "显示字体面板|打开字体面板|字体面板",
        "cmd+shift+t": "转换为纯文本|切换纯文本|转为纯文本",
    },
    "calculator": {
        "cmd+1": "基础计算器|切换到基础模式|标准计算器|基础模式",
        "cmd+2": "科学计算器|切换到科学模式|科学型|科学模式",
        "cmd+3": "编程计算器|程序员计算器|切换到编程模式",
        "cmd+c": "复制计算结果|拷贝结果",
        "cmd+v": "粘贴数值|粘贴到计算器",
    },
    "wechat": {
        "cmd+f": "全局搜索|搜索微信|打开全局搜索",
        "cmd+shift+a": "微信截图|截取屏幕区域|截屏",
        "cmd+n": "新建群聊|发起群聊|新建微信群聊",
        "cmd+w": "关闭当前聊天窗口|关闭微信窗口",
    },
    "wps": {
        "cmd+n": "新建文档|新建WPS文档|新建文件",
        "cmd+o": "打开文档|打开WPS文档|打开文件",
        "cmd+s": "保存文档|保存当前文档|保存文件",
        "cmd+f": "查找文档内容|文档内查找|在文档中查找",
        "cmd+w": "关闭当前文档|关闭文档窗口|关闭窗口",
        "cmd+p": "打印文档|打印当前文档|打印",
        "cmd+z": "撤销上一步|撤销",
        "cmd+shift+z": "重做|恢复撤销|恢复上一步",
    },
    "chatgpt": {
        "cmd+n": "新建对话|新对话|新建聊天|开始新对话",
        "cmd+p": "搜索文件|查找文件",
        "cmd+f": "查找对话内容|在对话中查找|对话内查找",
        "cmd+g": "查找下一个|查找下一处",
        "cmd+shift+g": "查找上一个|查找上一处",
        "cmd+shift+p": "打开命令菜单|命令菜单|打开命令面板",
        "cmd+b": "显示侧边栏|隐藏侧边栏|切换侧边栏",
        "cmd+j": "显示底部面板|隐藏底部面板|切换底部面板",
        "cmd+w": "关闭当前对话标签页|关闭当前标签页|关闭对话窗口",
        "cmd+shift+t": "重新打开关闭的标签页|恢复关闭的标签页",
        "cmd+option+left": "上一个对话|切换到上一个对话|上一个标签页",
        "cmd+option+right": "下一个对话|切换到下一个对话|下一个标签页",
        "cmd+,": "打开ChatGPT设置|打开设置",
        "control+shift+v": "开始语音聊天|语音聊天|开始语音对话",
        "cmd+shift+.": "切换浏览模式|切换批注模式|浏览模式与批注模式",
        "cmd+option+u": "显示活动视图|切换活动视图|活动视图",
    },
    "iina": {
        "option+right": "快进一帧|下一帧",
        "option+left": "后退一帧|上一帧",
        "cmd+right": "下一个视频|下一个媒体|下一曲",
        "cmd+left": "上一个视频|上一个媒体|上一曲",
        "cmd+s": "保存当前帧截图|截取当前画面|保存视频截图",
        "cmd+[": "减速播放|降低播放速度",
        "cmd+]": "加速播放|提高播放速度|加快播放",
        "cmd+\\": "恢复正常播放速度|恢复原速|原速播放",
        "cmd+.": "停止播放|停止",
        "cmd+/": "静音|切换静音|取消静音",
        "cmd+0": "窗口缩小一半|缩小窗口",
        "cmd+1": "窗口原始大小|恢复窗口大小",
        "cmd+2": "窗口放大一倍|放大窗口",
        "control+cmd+f": "切换全屏|全屏播放|进入全屏|退出全屏",
        "control+cmd+p": "画中画|切换画中画|小窗播放",
        "control+cmd+t": "窗口置顶|取消置顶|保持窗口在最前",
        "shift+cmd+s": "字幕面板|显示字幕设置|字幕设置",
        "shift+cmd+a": "音频面板|显示音频设置|音频设置",
        "shift+cmd+v": "视频面板|显示视频设置|视频设置",
        "shift+cmd+p": "播放列表面板|显示播放列表",
        "shift+cmd+c": "章节面板|显示章节列表",
        "cmd+,": "打开IINA设置|偏好设置",
    },
    "keka": {
        "cmd+,": "打开Keka设置|偏好设置|打开偏好设置",
        "cmd+0": "显示任务队列|打开任务队列|查看压缩任务",
    },
    "gateway": {
        "cmd+shift+a": "查找操作|搜索操作|打开查找操作",
        "cmd+shift+o": "转到文件|打开文件|查找文件",
        "cmd+shift+f": "在路径中查找|全局搜索|跨文件搜索",
        "cmd+,": "打开设置|打开Gateway设置|偏好设置",
    },
    "messages": {"cmd+f": "搜索对话|查找对话", "cmd+n": "新建信息|新建短信草稿"},
    "mail": {
        "cmd+n": "新建邮件|新建邮件草稿|写新邮件",
        "cmd+option+n": "新建邮件查看窗口",
        "cmd+r": "回复邮件|回复这封邮件|回复",
        "cmd+shift+r": "回复全部|回复所有人|全部回复",
        "cmd+shift+f": "转发邮件|转发这封邮件|转发",
    },
    "notes": {
        "cmd+option+f": "搜索所有备忘录|查找备忘录|搜索备忘录",
        "cmd+1": "列表视图|切换到列表视图",
        "cmd+2": "画廊视图|切换到画廊视图",
        "cmd+0": "显示备忘录主窗口",
        "cmd+n": "新建备忘录|新建空白备忘录",
        "cmd+f": "查找当前备忘录内容|在当前备忘录中查找|备忘录内查找",
        "cmd+shift+n": "新建备忘录文件夹|新建文件夹",
    },
    "reminders": {
        "cmd+n": "新建提醒事项|新建提醒|添加提醒事项",
        "cmd+f": "搜索提醒事项|查找提醒|搜索提醒",
    },
    "calendar": {
        "cmd+t": "回到今天|返回今天|跳到今天",
        "cmd+1": "日视图|切换到日视图",
        "cmd+2": "周视图|切换到周视图",
        "cmd+3": "月视图|切换到月视图",
        "cmd+4": "年视图|切换到年视图",
        "cmd+n": "新建日程|新建事件|创建日程|新建日历事件",
        "cmd+f": "搜索日程|查找日程|搜索事件",
        "cmd+r": "刷新日历|重新载入日历",
    },
    "preview": {
        "option+down": "下一页|下一页PDF|翻到下一页",
        "option+up": "上一页|上一页PDF|翻到上一页",
        "pagedown": "向下翻一屏|下翻一屏",
        "pageup": "向上翻一屏|上翻一屏",
        "cmd+=": "放大页面|放大预览|放大文档",
        "cmd+-": "缩小页面|缩小预览|缩小文档",
        "cmd+0": "实际大小|恢复原始大小|原始大小",
        "cmd+9": "适合窗口大小|缩放至适合窗口|适应窗口",
        "cmd+i": "显示检查器|查看图像信息|显示简介",
    },
    "quicktime": {
        "cmd+o": "打开影片|打开媒体文件|打开视频文件",
        "cmd+t": "裁剪视频|修剪视频|剪切视频",
        "control+cmd+f": "全屏播放|进入全屏|切换全屏",
    },
    "music": {"cmd+f": "搜索音乐|查找歌曲|搜索歌曲"},
    "maps": {"cmd+f": "搜索地点|查找地点|搜索地图"},
    "activity": {
        "cmd+1": "查看CPU|CPU使用情况|切换到CPU|CPU",
        "cmd+2": "查看内存|内存使用情况|切换到内存|内存",
        "cmd+3": "查看能耗|能耗使用情况|切换到能耗|能耗",
        "cmd+4": "查看磁盘|磁盘活动|切换到磁盘",
        "cmd+5": "查看网络|网络活动|切换到网络",
        "cmd+f": "筛选进程|过滤进程|搜索进程|查找进程",
    },
    "keynote": {"cmd+option+p": "播放演示文稿|开始放映幻灯片|播放幻灯片"},
    "word": {"cmd+f": "查找文档内容|搜索文档|文档内查找"},
    "excel": {"control+f": "打开查找对话框|查找单元格|搜索表格内容"},
}
# Use the documented tab keys for each browser. Firefox Ctrl-Tab can follow
# recent-use order. Edge documents Command-Fn-Down/Up (Page Down/Up).
TAB_KEYS = {
    "chrome": ("cmd+option+right", "cmd+option+left"),
    "firefox": ("control+pagedown", "control+pageup"),
    "edge": ("cmd+pagedown", "cmd+pageup"),
}
KEYS = {}
for group, table in SHORTCUTS.items():
    for combo, phrases in table.items():
        if group in TAB_KEYS and combo in ("control+tab", "control+shift+tab"):
            combo = TAB_KEYS[group][int("shift" in combo)]
        for phrase in phrases.split("|"):
            KEYS[group, phrase.casefold()] = tuple(combo.split("+"))

SCROLL = {
    "scroll down": "向下滚动|往下滚|向下滚|往下滚动|下滚|往下滑",
    "scroll up": "向上滚动|往上滚|向上滚|往上滚动|上滚|往上滑",
    "scroll down a little": "向下滚一点|往下滚一点|往下滑一点|往下滚一点点",
    "scroll up a little": "向上滚一点|往上滚一点|往上滑一点|往上滚一点点",
    "page down": "向下滚一页|向下翻一页|往下翻一页",
    "page up": "向上滚一页|向上翻一页|往上翻一页",
}
SCROLLS = {phrase: action for action, phrases in SCROLL.items() for phrase in phrases.split("|")}


@dataclass(frozen=True)
class Guard:
    """Expect no held keys, and the same input app for an app-specific chord."""

    app: str | None

    def accepts(self, target, state):
        return not state.get("held") and (self.app is None or self.app == (target or state.get("frontmost_app")))


def profile(app: str | None) -> str:
    return NAMES.get(app.strip().casefold().removesuffix(".app"), "") if isinstance(app, str) else ""


def normalize(text: str) -> str:
    if len(text) > 96 or not text.isprintable():
        return ""
    phrase = text.strip().rstrip("。！.!").strip()
    for prefix in ("请帮我", "帮我", "麻烦你", "请", "麻烦"):
        if phrase.startswith(prefix):
            phrase = phrase[len(prefix):].lstrip()
            break
    # Keep quoted text, questions and negations untouched.
    if phrase.startswith("打开一下"):
        phrase = "打开" + phrase[4:].strip()
    elif phrase.startswith("把") and phrase.endswith("打开"):
        phrase = "打开" + phrase[1:-2].strip()
    return phrase.casefold()


def match(text: str, app: str | None) -> instant.Intent | None:
    """Called only for ordinary user tasks on the Mac, after routine matching."""
    key = normalize(text)
    if not key:
        return None
    if keys := KEYS.get((profile(app), key)):
        return instant.Intent("press", keys=keys)
    if action := SCROLLS.get(key):
        return instant.match(action, platform="macos")
    if key.startswith(("打开", "启动")):
        name = key[2:].strip()
        if name in FOLDERS:
            return instant.Intent("open", text=FOLDERS[name])
        # Do not reinterpret generic nouns as apps unless qualified.
        if name in ("信息", "预览", "邮件", "ppt", "code"):
            return None
        if name.startswith("应用程序"):
            name = name[4:].strip()
        elif name.startswith("应用"):
            name = name[2:].strip()
        else:
            name = name.removesuffix("应用").strip()
        if target := NAMES.get(name):
            return instant.Intent("open", text=APPS[target][0])
    return None


# Index only bundle filenames in the same application roots as OpenTarget.
# No document scans, network calls, screenshots, title history or disk cache.
def installed_names(roots: list[Path]) -> dict[str, str]:
    hits: dict[str, list[str]] = {}
    for root in roots:
        try:
            with os.scandir(root) as it:
                for item in it:
                    if item.name.endswith(".app") and item.is_dir(follow_symlinks=False):
                        name = item.name[:-4]
                        if re.fullmatch(r"[\w][\w +&-]{0,49}", name):
                            hits.setdefault(name.casefold(), []).append(item.name)
        except OSError:
            continue
    return {key: names[0] for key, names in hits.items() if len(names) == 1}


def scan() -> dict[str, str]:
    """Once per owned Mac session, off the event loop. No persistent inventory."""
    apps, system = Path("/Applications"), Path("/System/Applications")
    try:
        home_apps = Path.home() / "Applications"
    except RuntimeError:
        return {}
    return installed_names([apps, apps / "Utilities", system, system / "Utilities", home_apps])


def lookup(text: str, names: dict[str, str]) -> instant.Intent | None:
    """Require an explicit application prefix for otherwise unlisted software."""
    key = normalize(text)
    found = re.fullmatch(r"(?:打开|启动)应用(?:程序)?[ ]*([\w][\w +&-]{0,49})", key)
    if found and (bundle := names.get(found[1])):
        return instant.Intent("open", text=bundle)
    return None


# A single task-relevant hint on the first planning turn only. These are
# static defaults. The user's native per-app notes win when present.
GUIDANCE = {
    "finder": (
        "路径|文件夹|目录|文件|新建文件夹|前往",
        "Finder: cmd+shift+g for a known path, cmd+shift+n new folder, cmd+2 list view, cmd+3 column view. "
        "Verify the parent folder; cmd+delete moves to Trash (confirm before deleting).",
    ),
    "terminal": (
        "命令|搜索|查找|输出|日志",
        "Terminal: cmd+f searches output without typing into the shell; cmd+k clears the screen; "
        "cmd+t new tab. Run shell commands only when the user asked for them.",
    ),
    "vscode": (
        "项目|文件|代码|搜索|终端|扩展",
        "VS Code: cmd+p by filename, cmd+shift+p command palette, cmd+shift+f project text, "
        "control+` terminal, cmd+shift+e explorer. Confirm the workspace before edits.",
    ),
    "xcode": (
        "项目|文件|代码|搜索|构建|测试|运行",
        "Xcode: cmd+shift+o for a file or symbol, cmd+b build (needs an opened project), cmd+r run, cmd+u tests. "
        "Verify the scheme and destination.",
    ),
    "wechat": (
        "消息|回复|联系人|聊天|微信",
        "WeChat: cmd+f opens global search (not only chats); the chat list search box needs a click. "
        "Verify the chat title and editor focus; draft only unless asked to send (sending asks first).",
    ),
    "qq": (
        "消息|回复|联系人|聊天|QQ|群|搜索",
        "QQ: click the search box at the top of the chat list, verify the contact or group name, "
        "then type. Sending asks for confirmation; verify the recipient first.",
    ),
    "wps": (
        "文档|表格|演示|搜索|查找|保存",
        "WPS Office: cmd+n new, cmd+s save, cmd+f search in the document, cmd+w closes the document. "
        "Verify window title and active tab before overwriting; save is a risky action when asked.",
    ),
    "chatgpt": (
        "新对话|对话|聊天|提问|搜索|语音|设置",
        "ChatGPT desktop: option+space opens the chat bar anywhere; cmd+n new chat, cmd+f find in chat, "
        "cmd+b sidebar, cmd+, settings. Type the question in the composer; do not press Send unless asked.",
    ),
    "iina": (
        "视频|播放|暂停|快进|音量|字幕|全屏|速度",
        "IINA: space play/pause, left/right seek 5 s, cmd+left/right previous/next video, up/down volume, "
        "cmd+f fullscreen, cmd+[ / cmd+] speed, cmd+s screenshot. Click the video window first.",
    ),
    "keka": (
        "压缩|解压|解压缩|压缩包|归档|zip",
        "Keka: open Preferences (cmd+,) to pick formats; drag files onto Keka or use its Services entry. "
        "Check the destination folder before extracting archives.",
    ),
    "tencentmeeting": (
        "会议|麦克风|静音|视频|共享屏幕|共享|屏幕共享|离开会议|录制",
        "Tencent Meeting: shortcuts are user-defined in Settings > Shortcuts (mute, video, share, record). "
        "Click the meeting toolbar buttons; leaving or ending a meeting needs care.",
    ),
    "textedit": (
        "文本|文稿|查找|字体|替换",
        "TextEdit: cmd+n new, cmd+o open, cmd+f find, cmd+t fonts, cmd+s save. "
        "Check whether a document is rich text or plain text before saving.",
    ),
    "calculator": (
        "计算|算式|换算|结果",
        "Calculator: click its buttons or type digits and operators; press = then read the display. "
        "Verify the expression before copying (cmd+c).",
    ),
    "reminders": (
        "提醒事项|提醒|待办",
        "Reminders: cmd+n new reminder in the selected list, cmd+f search. Verify the list and due date.",
    ),
    "notes": (
        "备忘录|笔记",
        "Notes: cmd+option+f searches all notes, cmd+n new note, cmd+f searches within the note. "
        "Verify the matching title before typing.",
    ),
    "photos": (
        "照片|相簿|图片|相册",
        "Photos: use the search field or albums in the sidebar; select photos before acting. "
        "Deleting or sharing photos asks first.",
    ),
    "music": ("音乐|歌曲|播放|歌单|专辑", "Music: search from the field (cmd+f), then play from results or library."),
    "maps": ("地图|地点|路线|导航", "Maps: cmd+f search, then choose the matching place; routes open in the sidebar."),
    "mail": (
        "邮件|邮箱|收件人|回复|转发",
        "Mail: cmd+n new draft, cmd+r reply, cmd+shift+r reply all, cmd+shift+f forward. "
        "Verify recipients; never send a draft unless asked.",
    ),
    "messages": ("消息|信息|聊天|对话", "Messages: cmd+f searches conversations, cmd+n new message. Verify recipient; drafts stay unsent."),
    "calendar": ("日历|日期|日程|事件", "Calendar: cmd+t today, cmd+2 week, cmd+3 month, cmd+n new event. Verify the calendar."),
    "preview": (
        "翻页|下一页|上一页|缩放|标注|签名",
        "Preview: option+down/up next/previous PDF page, cmd+0 actual size, cmd+9 fit, cmd+= / cmd+- zoom. "
        "Markup tools are in the toolbar.",
    ),
    "quicktime": ("视频|播放|裁剪|录屏", "QuickTime Player: cmd+o opens a file, cmd+t trims, control+cmd+f full screen; space plays."),
    "activity": ("进程|CPU|内存|磁盘|网络|卡顿|占用", "Activity Monitor: cmd+1 CPU, cmd+2 memory, cmd+4 disk, cmd+5 network, cmd+f filters processes. Quitting a process asks first."),
    "systemsettings": ("设置|权限|偏好|隐私", "System Settings: type in the search field to find a pane; do not change privacy or security settings without the user's explicit request."),
    "appstore": ("应用|安装|更新|下载", "App Store: use the search field or Updates; installing or purchasing asks for consent."),
    "keynote": ("幻灯片|演示文稿|放映", "Keynote: cmd+option+p plays the presentation. Check the selected slide."),
    "ppt": ("幻灯片|演示文稿|放映", "PowerPoint: verify the start slide and use the Slide Show tab."),
    "word": ("搜索|查找", "Word: cmd+f searches the document."),
    "excel": ("搜索|查找", "Excel: control+f opens Find. Check sheet and range."),
    "gateway": ("项目|连接|远程|设置|搜索", "JetBrains Gateway: cmd+shift+a finds actions, cmd+shift+o opens a file; connect to a host first."),
}
for browser in BROWSERS:
    GUIDANCE[browser] = (
        "网页|网址|地址栏|标签页|页内|书签|历史|下载",
        "Browser: cmd+l address bar, cmd+f page search, cmd+t new tab, cmd+w closes tab, cmd+r reloads, "
        "cmd+shift+t reopens closed tab. Verify focus before typing a URL or query.",
    )


def hint(text: str, app: str | None) -> str | None:
    entry = GUIDANCE.get(profile(app))
    if entry and any(term in text for term in entry[0].split("|")):
        return entry[1]
    return None
