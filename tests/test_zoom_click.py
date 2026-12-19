"""Only a single current zoom can produce a gated, ordinary click."""

import asyncio
from dataclasses import replace
from io import BytesIO
from unittest.mock import patch

import pytest
from PIL import Image, ImageDraw

from brain_host import as_brain_host
from freefall.commands import NORM1000, LineParser, Rejected, parse_line
from freefall.server.dispatch import stale
from freefall.types import DisplayGeometry, Frame
from test_brain import make


@pytest.fixture(autouse=True)
def mac(monkeypatch):
    as_brain_host(monkeypatch, "macos")


def screen(color="white"):
    im = Image.new("RGB", (1280, 800), color)
    for y in (264, 280, 296):
        ImageDraw.Draw(im).rectangle((794, y - 5, 805, y + 5), "black")
    buf = BytesIO()
    im.save(buf, "JPEG")
    return Frame(buf.getvalue(), 1280, 800, 0.0, display=DisplayGeometry(1, -1440, 0, 1440, 900))


def planner(script, **options):
    brain, provider, backend, _ = make(
        script, app_client=True, platform="macos", coordinate_space=NORM1000, verify_done=False, **options
    )
    brain.ring.push(screen())
    return brain, provider, backend


def parser(box=(640, 200, 960, 360)):
    return LineParser(width=1280, height=800, space=NORM1000, zoom_box=box)


@pytest.mark.parametrize("v,y", [(400, 264), (500, 280), (600, 296)])
def test_adjacent_buttons_reach_gate_in_original_frame(v, y):
    brain, provider, backend = planner(
        ["inspect 500 250 250 200\n", f'zoomclick 500 {v}\ntype "must not run"\n', 'done "ok"\n']
    )
    with patch.object(brain.gate, "assess", wraps=brain.gate.assess) as assess:
        result = asyncio.run(brain.run("Select the small button"))
    assert result.status == "done"
    assert provider.calls[1]["images"] == 2
    assert "inspect (500, 250, 750, 450)" in provider.calls[1]["messages"][1].content
    assert "zoomclick X Y" in provider.calls[1]["messages"][1].content
    assert provider.calls[2]["images"] == 1
    clicks = [a.args[0] for a in assess.await_args_list if a.args[0].verb == "click"]
    assert [c.raw for c in clicks] == [f"click 800 {y} left"]
    assert [e.kind for e in backend.posted].count("mouse_down") == 1
    assert not any(e.kind == "unicode" for e in backend.posted)


@pytest.mark.parametrize("line", ["zoomclick 0 1001", "zoomclick -1 5", "zoomclick 5 5 x2", "zoomclick 8"])
def test_invalid_zoom_does_not_dispatch_following_input(line):
    parsed = parser().feed(f"{line}\nclick 50 50\n")
    assert len(parsed) == 1 and isinstance(parsed[0], Rejected)


def test_edges_and_missing_zoom():
    assert parser().feed("zoomclick 1000 1000\n")[0].raw == "click 959 359 left"
    assert parser().feed("zoomclick 0 0\n")[0].raw == "click 640 200 left"
    assert isinstance(parser(None).feed("zoomclick 500 500\n")[0], Rejected)
    assert isinstance(parser().feed("wait 1\nzoomclick 10 10\n")[-1], Rejected)
    assert isinstance(parser((0, 0, 1281, 800)).feed("zoomclick 0 0\n")[0], Rejected)
    assert parser().feed("click 500 500\n")[0].raw == "click 640 400 left"


@pytest.mark.parametrize("guide", [True, False])
def test_guide_or_multiple_zooms_cannot_click(guide):
    regions = "inspect 500 250 250 200\n" * (1 if guide else 2)
    brain, provider, backend = planner([regions, "zoomclick 500 500\n", 'say "ok"\n'], guide=guide)
    asyncio.run(brain.run("Show the button"))
    assert "zoomclick X Y" not in provider.calls[1]["messages"][1].content
    assert not backend.posted


def test_recut_from_fresh_frame_or_drop_when_moved():
    brain, _, _ = planner([])
    old = brain.ring.newest()
    cmd = parse_line("inspect 640 200 320 160")
    brain._inspect(cmd, old)
    new = screen("blue")
    before = brain.extra_images[0].jpeg
    assert brain._current_zoom(new) == (640, 200, 960, 360)
    assert brain.extra_images[0].jpeg != before
    assert brain._current_zoom(new) is None
    brain.extra_images.clear()
    brain._inspect(cmd, old)
    moved = replace(old, display=replace(old.display, x=0))
    assert brain._current_zoom(moved) is None and not brain.extra_images
    assert stale(parse_line("click 800 280"), old, moved, 0.1)
    assert stale(parser().feed("zoomclick 500 500\n")[0], old, new, 0.1)
    assert not stale(cmd, old, moved, 0.1)


def test_unconfirmed_zoom_click_never_posts_input():
    from freefall.decide.fake import FakeDecider

    brain, _, backend = planner(
        ["inspect 500 250 250 200\n", "zoomclick 500 500\n", 'say "stopped"\n'],
        decider=FakeDecider({"risk": 4}),
        dry_run=False,
        app_response_timeout_s=0.01,
    )
    brain.gate.live = True
    result = asyncio.run(brain.run("Select a small button"))
    assert [t.extra["verdict"] for t in result.timings if t.command.startswith("click ")] == ["deny"]
    assert not backend.posted


def test_same_icon_with_a_changed_row_label_is_stale():
    old = screen()
    with Image.open(BytesIO(old.jpeg)) as im:
        buf = BytesIO()
        im.save(buf, "JPEG")
        old = replace(old, jpeg=buf.getvalue())
        ImageDraw.Draw(im).rectangle((723, 276, 742, 284), "black")
        buf = BytesIO()
        im.save(buf, "JPEG")
    new = replace(old, jpeg=buf.getvalue())
    assert not stale(parse_line("click 800 280"), old, new, 2.0)
    assert stale(parser().feed("zoomclick 500 500\n")[0], old, new, 0.1)
