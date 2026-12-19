"""No network, real key presses, app inventory or credentials required."""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

import pytest

from brain_host import as_brain_host
from freefall import instant, mac_skills as mac
from freefall.commands import Command, parse_line
from freefall.config import Config
from freefall.server.session import Session
from freefall.types import Frame


class MacRules(unittest.TestCase):
    def test_every_chord_is_valid_and_needs_the_whole_phrase(self):
        for (group, phrase), keys in mac.KEYS.items():
            name = mac.APPS[group][0]
            with self.subTest(app=name, text=phrase):
                intent = mac.match("请帮我" + phrase + "。", name)
                self.assertEqual(intent.keys, keys)
                self.assertFalse({"return", "delete", "space"} & set(keys))
                (line,) = instant.plan(intent, 1440, 900)
                self.assertIsInstance(parse_line(line, width=1440, height=900), Command)
                unscoped = mac.match(phrase, None)
                if unscoped is not None:
                    self.assertEqual(unscoped.kind, "open")
                    self.assertIn(unscoped.text, mac.FOLDERS.values())
                self.assertIsNone(mac.match("不要" + phrase, name))
                self.assertIsNone(mac.match(phrase + "然后发消息", name))
                self.assertIsNone(mac.match(phrase + "？", name))
                self.assertIsNone(mac.match("“" + phrase + "”", name))

    def test_scoped_shortcuts(self):
        self.assertEqual(mac.match("下一个标签页", "Safari").keys, ("control", "tab"))
        self.assertEqual(mac.match("下一个标签页", "Google Chrome").keys, ("cmd", "option", "right"))
        self.assertEqual(mac.match("快速打开文件", "Xcode").keys, ("cmd", "shift", "o"))
        self.assertEqual(mac.match("快速打开文件", "Code").keys, ("cmd", "p"))
        self.assertEqual(mac.match("全局搜索", "Visual Studio Code").keys, ("cmd", "shift", "f"))
        for text in ("打开微信", "请帮我把微信打开", "打开一下微信", "启动微信"):
            self.assertEqual(mac.match(text, None).text, "WeChat")
        self.assertEqual(mac.match("打开 Safari。", None).text, "Safari")
        self.assertEqual(mac.match("打开下载文件夹", None).text, "downloads")
        self.assertEqual(mac.match("往下滚一点", "微信").dy, 120)
        for text in ("打开微信并发送", "发送消息", "打开../Downloads", "打开网址", "打开邮件", "删除文件"):
            self.assertIsNone(mac.match(text, "微信"))
        for app in ("微信", "Xcode", "Mail", "Safari helper", None):
            self.assertIsNone(mac.match("新建标签页", app))
        self.assertIsNone(mac.match("请打开微信\n然后发消息", "Safari"))
        self.assertIsNone(mac.match("请" * 10000, "Safari"))

    def test_catalog_is_exact_and_unique(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "One.app").mkdir()
            (root / "Two.app").mkdir()
            (root / "Other").mkdir()
            (root / "Other" / "ONE.app").mkdir()
            (root / "File.app").touch()
            (root / "Bad;Name.app").mkdir()
            names = mac.installed_names([root, root / "Other", root / "missing"])
            self.assertEqual(names, {"two": "Two.app"})
            self.assertEqual(mac.lookup("打开应用 Two", names).text, "Two.app")
            for task in ("打开应用 One", "打开应用 Tw", "打开应用 Two 并发消息", "打开应用 /tmp/Two", "打开 Two"):
                self.assertIsNone(mac.lookup(task, names))

    def test_installed_app_aliases_open_the_right_bundle(self):
        cases = {
            "打开微信": "WeChat", "打开QQ": "QQ", "打开WPS": "wpsoffice", "打开WPS Office": "wpsoffice",
            "打开WPS应用": "wpsoffice", "打开ChatGPT": "ChatGPT", "打开IINA": "IINA", "打开Keka": "Keka",
            "打开腾讯会议": "TencentMeeting", "打开JetBrains Gateway": "JetBrains Gateway",
            "打开OpenCode": "OpenCode", "打开CC Switch": "CC Switch", "打开Tailscale": "Tailscale",
            "打开文本编辑": "TextEdit", "打开计算器": "Calculator", "打开活动监视器": "Activity Monitor",
            "打开磁盘工具": "Disk Utility", "打开系统设置": "System Settings", "打开照片": "Photos",
            "打开提醒事项": "Reminders", "打开QuickTime": "QuickTime Player", "打开无边记": "Freeform",
            "请帮我把樱花云打开。": "樱花云",
        }
        for text, bundle in cases.items():
            with self.subTest(text=text):
                self.assertEqual(mac.match(text, None).text, bundle)
        self.assertEqual(mac.match("科学计算器", "计算器").keys, ("cmd", "2"))
        self.assertEqual(mac.match("打开开发者工具", "Google Chrome").keys, ("cmd", "option", "i"))
        self.assertEqual(mac.match("显示任务队列", "Keka").keys, ("cmd", "0"))
        self.assertEqual(mac.match("保存当前帧截图", "IINA").keys, ("cmd", "s"))
        self.assertEqual(mac.match("开始语音聊天", "ChatGPT").keys, ("control", "shift", "v"))
        self.assertEqual(mac.match("新建文件夹", "访达").keys, ("cmd", "shift", "n"))
        self.assertEqual(mac.match("回复全部", "邮件").keys, ("cmd", "shift", "r"))
        self.assertIsNotNone(mac.hint("帮我把视频快进一下", "IINA"))
        self.assertIsNotNone(mac.hint("写一份文档总结", "wpsoffice"))

    def test_guidance_is_scoped_and_static(self):
        self.assertIn("cmd+p", mac.hint("找项目里的文件 SECRET", "Visual Studio Code"))
        self.assertNotIn("SECRET", mac.hint("找项目里的文件 SECRET", "Visual Studio Code"))
        self.assertIsNone(mac.hint("搜索当前项目", "微信"))
        self.assertIsNone(mac.hint("搜索当前项目", None))


class Client:
    def __init__(self):
        self.sent = []
        self.errors = []

    async def send(self, encoded):
        event = json.loads(encoded)
        data = event["data"]
        if event["type"] == "computer.commands":
            for command in data["cmds"]:
                self.sent.append(command["line"])
                self.session.resolve(command["cmd_id"], {"ok": True, "at": 1.0})
        if event["type"] == "error":
            self.errors.append(data)


class MacSession(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.host = pytest.MonkeyPatch()
        self.addCleanup(self.host.undo)
        as_brain_host(self.host, "macos")
        self.ws = Client()
        self.s = self.ws.session = Session(Config(decider="local", provider="openai:test"), ws=self.ws)
        self.s.platform = "macos"
        self.s.state["frontmost_app"] = "Safari"
        self.s.ring.push(Frame(b"", 1280, 800, self.s.clock.now()))
        self.addAsyncCleanup(self.s.close)

    async def run_task_text(self, text):
        await self.s.start(text, user=True)
        await asyncio.wait_for(self.s.job, 3)

    async def test_instant_reaches_real_gate_without_planner(self):
        with patch("freefall.server.session.get_provider", side_effect=AssertionError("planner")) as planner:
            await self.run_task_text("新建标签页")
            self.s.target_app = "访达"
            await self.run_task_text("前往文件夹")
            self.s.target_app = "Code"
            await self.run_task_text("全局搜索")
            await self.run_task_text("往下滚")
            await self.run_task_text("打开微信")
        self.assertEqual(self.ws.errors, [])
        self.assertEqual(
            self.ws.sent,
            ["press cmd+t", "press cmd+shift+g", "press cmd+shift+f", "scroll 640 400 0 360", 'open "WeChat"'],
        )
        planner.assert_not_called()

    async def test_voice_transcript(self):
        early = Mock(take=AsyncMock(return_value="请帮我新建标签页。"))
        await self.s.listen(b"", early)
        await asyncio.wait_for(self.s.job, 3)
        self.assertEqual(self.ws.sent, ["press cmd+t"])

    async def test_focus_changed_during_dispatch(self):
        await self.s.start("新建标签页", user=True)
        self.s.state["frontmost_app"] = "Mail"
        await asyncio.wait_for(self.s.job, 3)
        self.assertFalse(self.ws.sent)
        self.assertTrue(self.ws.errors)

    async def test_held_keys_veto_queued_command(self):
        await self.s.start("新建标签页", user=True)
        self.s.state["held"] = ["shift"]
        await asyncio.wait_for(self.s.job, 3)
        self.assertFalse(self.ws.sent)

    async def test_local_inventory_is_owner_only(self):
        self.s.mac_catalog = asyncio.get_running_loop().create_future()
        self.s.mac_catalog.set_result({"sample": "Sample.app"})
        self.assertIsNone(self.s.mac_intent("打开应用 Sample", "Safari"))
        self.s.owner = True
        await self.run_task_text("打开应用 Sample")
        self.assertEqual(self.ws.sent, ['open "Sample.app"'])

    async def test_fallthrough(self):
        # Stop at the start of the model path. No provider, token or network.
        class Planned(Exception):
            pass

        with patch.object(self.s, "require_key", side_effect=Planned):
            for text in ("别新建标签页", "新建标签页再搜索天气", "给朋友发消息"):
                with self.assertRaises(Planned):
                    await self.s.start(text, user=True)
            with self.assertRaises(Planned):
                await self.s.start("新建标签页", user=False)
            with self.assertRaises(Planned):
                await self.s.start("新建标签页", user=True, provider="openai:test")
            self.s.modes.add("guide")
            with self.assertRaises(Planned):
                await self.s.start("新建标签页", user=True, mode="guide")
            self.s.platform = "windows"
            with self.assertRaises(Planned):
                await self.s.start("新建标签页", user=True)
            self.s.platform = "macos"
            self.s.cfg.mac_skills = False
            with self.assertRaises(Planned):
                await self.s.start("新建标签页", user=True)
        self.assertFalse(self.ws.sent)
