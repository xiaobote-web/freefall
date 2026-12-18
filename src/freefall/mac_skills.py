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
# First item also names the bundle file for the client's existing open resolver.
APPS = {
    "finder": ("Finder", "访达"),
    "safari": ("Safari", "Safari浏览器", "Safari 浏览器"),
    "chrome": ("Google Chrome", "Chrome", "谷歌浏览器"),
    "edge": ("Microsoft Edge", "Edge", "Edge浏览器"),
    "firefox": ("Firefox", "火狐", "火狐浏览器"),
    "vscode": ("Visual Studio Code", "Code", "VSCode", "VS Code"),
    "xcode": ("Xcode",),
    "terminal": ("Terminal", "终端"),
    "wechat": ("WeChat", "微信", "Weixin"),
    "messages": ("Messages", "信息"),
    "mail": ("Mail", "邮件"),
    "notes": ("Notes", "备忘录"),
    "calendar": ("Calendar", "日历"),
    "preview": ("Preview", "预览"),
    "keynote": ("Keynote", "Keynote 讲演", "Keynote讲演"),
    "ppt": ("Microsoft PowerPoint", "PowerPoint", "PPT"),
    "word": ("Microsoft Word", "Word"),
    "excel": ("Microsoft Excel", "Excel"),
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
    "cmd+[": "返回上一页|网页后退|后退一页",
    "cmd+]": "前进一页|网页前进",
    "cmd+=": "放大网页|放大页面",
    "cmd+-": "缩小网页|缩小页面",
    "cmd+9": "最后一个标签页|切到最后一个标签页",
}
for index, cn in enumerate("一二三四五六七八", 1):
    WEB[f"cmd+{index}"] = f"切到第{index}个标签页|切到第{cn}个标签页|第{cn}个标签页"
SHORTCUTS = {
    "safari": {**WEB, "cmd+shift+h": "前往主页|打开主页"},
    "chrome": {**WEB, "cmd+shift+j": "查看下载记录|显示下载记录", "cmd+y": "查看浏览历史|浏览历史"},
    "edge": {**WEB, "cmd+option+l": "查看下载记录|显示下载记录", "cmd+y": "查看浏览历史|浏览历史"},
    "firefox": WEB,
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
    },
    "vscode": {
        "cmd+p": "快速打开文件|打开文件搜索|快速打开|按文件名查找",
        "cmd+shift+p": "命令面板|打开命令面板|显示命令面板",
        "cmd+shift+f": "全局搜索|打开全局搜索|搜索整个项目|跨文件搜索|查找项目文本",
        "cmd+f": "文件内查找|搜索当前文件|查找当前文件",
        "control+g": "跳转到行|转到行号|打开行号跳转",
        "cmd+shift+o": "转到文件中的符号|查找当前文件符号",
    },
    "xcode": {"cmd+shift+o": "快速打开文件|快速打开|按文件名查找"},
    "terminal": {
        "control+tab": TABS["control+tab"],
        "control+shift+tab": TABS["control+shift+tab"],
        "cmd+f": "查找终端输出|搜索终端输出",
    },
    "messages": {"cmd+f": "搜索对话|查找对话", "cmd+n": "新建信息|新建短信草稿"},
    "mail": {"cmd+n": "新建邮件|新建邮件草稿|写新邮件", "cmd+option+n": "新建邮件查看窗口"},
    "notes": {
        "cmd+option+f": "搜索所有备忘录|查找备忘录|搜索备忘录",
        "cmd+1": "列表视图|切换到列表视图",
        "cmd+2": "画廊视图|切换到画廊视图",
        "cmd+0": "显示备忘录主窗口",
        "cmd+n": "新建备忘录|新建空白备忘录",
    },
    "calendar": {
        "cmd+t": "回到今天|返回今天|跳到今天",
        "cmd+1": "日视图|切换到日视图",
        "cmd+2": "周视图|切换到周视图",
        "cmd+3": "月视图|切换到月视图",
        "cmd+4": "年视图|切换到年视图",
    },
    "preview": {
        "option+down": "下一页|下一页PDF|翻到下一页",
        "option+up": "上一页|上一页PDF|翻到上一页",
        "pagedown": "向下翻一屏|下翻一屏",
        "pageup": "向上翻一屏|上翻一屏",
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
    "finder": ("路径|文件夹|目录|文件", "Finder: cmd+shift+g for a known path. Verify the parent folder."),
    "vscode": ("项目|文件|代码|搜索", "VS Code: cmd+p by filename, cmd+shift+f for project text. Check workspace."),
    "xcode": ("项目|文件|代码|搜索", "Xcode: cmd+shift+o for a file or symbol. Verify project."),
    "wechat": ("消息|回复|联系人|聊天|微信", "WeChat: verify chat title and editor focus. Draft only unless asked to send."),
    "messages": ("消息|信息|聊天|对话", "Messages: cmd+f searches conversations. Verify recipient; drafts stay unsent."),
    "mail": ("邮件|邮箱|收件人", "Mail: cmd+n for a new draft. Verify recipients. Do not send a draft."),
    "notes": ("备忘录|笔记", "Notes: cmd+option+f searches all notes. Verify the matching title."),
    "calendar": ("日历|日期|日程", "Calendar: cmd+t for today, cmd+2 week, cmd+3 month."),
    "preview": ("翻页|下一页|上一页", "Preview: option+down/up for next/previous PDF page."),
    "keynote": ("幻灯片|演示文稿|放映", "Keynote: cmd+option+p plays the presentation. Check the selected slide."),
    "ppt": ("幻灯片|演示文稿|放映", "PowerPoint: verify the start slide and use the Slide Show tab."),
    "terminal": ("搜索|查找", "Terminal: cmd+f searches output. Do not type a query into the shell."),
    "word": ("搜索|查找", "Word: cmd+f searches the document."),
    "excel": ("搜索|查找", "Excel: control+f opens Find. Check sheet and range."),
}
for browser in BROWSERS:
    GUIDANCE[browser] = ("网页|网址|地址栏|标签页|页内", "Browser: cmd+l address, cmd+f page search. Verify focus before typing.")


def hint(text: str, app: str | None) -> str | None:
    entry = GUIDANCE.get(profile(app))
    if entry and any(term in text for term in entry[0].split("|")):
        return entry[1]
    return None
