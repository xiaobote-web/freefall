"""No screen access. Simulate available SDKs and feed a synthetic CoreMedia sample."""

import sys
from types import SimpleNamespace

import pytest

from freefall.capture import backends
from freefall.types import DisplayGeometry


def test_ventura_automatic_capture_never_drops_exclusions(monkeypatch):
    monkeypatch.setattr(backends, "sys", SimpleNamespace(platform="darwin"))
    monkeypatch.setitem(sys.modules, "ScreenCaptureKit", SimpleNamespace(SCStream=object))
    assert isinstance(backends.make_backend(), backends.MSSBackend)
    assert isinstance(backends.make_backend("sck"), backends.SCKBackend)
    assert backends.make_backend("auto", ["secret"]).exclude == {"secret"}
    with pytest.raises(backends.CaptureError, match="exclude-app"):
        backends.make_backend("mss", ["secret"])
    monkeypatch.setitem(sys.modules, "ScreenCaptureKit", SimpleNamespace())
    with pytest.raises(backends.CaptureError, match="exclude-app"):
        backends.make_backend("auto", ["secret"])
    with pytest.raises(backends.CaptureError, match="no ScreenCaptureKit"):
        backends.make_backend("sck")


def test_modern_screenshot_api_is_used_when_available(monkeypatch):
    monkeypatch.setattr(backends, "sys", SimpleNamespace(platform="darwin"))
    config = SimpleNamespace(
        **{key: lambda *_: None for key in ("setWidth_", "setHeight_", "setShowsCursor_", "setScalesToFit_")}
    )
    api = SimpleNamespace(
        SCStreamConfiguration=SimpleNamespace(alloc=lambda: SimpleNamespace(init=lambda: config)),
        SCScreenshotManager=SimpleNamespace(
            captureImageWithFilter_configuration_completionHandler_=lambda filt, cfg, done: done((filt, cfg), None)
        ),
    )
    monkeypatch.setitem(sys.modules, "ScreenCaptureKit", api)
    backend = backends.make_backend()
    monkeypatch.setattr(backend, "_get_filter", lambda _: "filtered")
    monkeypatch.setattr(backends, "_cgimage_to_pil", lambda value: value)
    assert backend.grab(DisplayGeometry(1, 0, 0, 4, 4, scale=1), 4) == ("filtered", config)


@pytest.mark.skipif(sys.platform != "darwin", reason="requires Apple's CoreMedia")
def test_ventura_filtered_stream_copies_only_complete_frames_and_stops(monkeypatch):
    from freefall.capture import ventura as v

    cm, q, s = v.CM, v.Q, v.SCK
    _, pb = q.CVPixelBufferCreate(None, 4, 4, q.kCVPixelFormatType_32BGRA, None, None)
    assert q.CVPixelBufferLockBaseAddress(pb, 0) == 0
    try:
        q.CVPixelBufferGetBaseAddress(pb).as_buffer(4)[:] = bytes([10, 20, 30, 255])
    finally:
        q.CVPixelBufferUnlockBaseAddress(pb, 0)
    _, fmt = cm.CMVideoFormatDescriptionCreateForImageBuffer(None, pb, None)
    timing = cm.CMSampleTimingInfo(cm.kCMTimeInvalid, cm.kCMTimeZero, cm.kCMTimeInvalid)
    _, sample = cm.CMSampleBufferCreateReadyWithImageBuffer(None, pb, fmt, timing, None)
    info = cm.CMSampleBufferGetSampleAttachmentsArray(sample, True)[0]
    stops = []

    class Stream:
        complete = True

        def initWithFilter_configuration_delegate_(self, filt, cfg, delegate):
            assert filt == "filtered" and cfg.pixelFormat() == q.kCVPixelFormatType_32BGRA
            return self

        def addStreamOutput_type_sampleHandlerQueue_error_(self, output, kind, queue, error):
            self.output = output
            return True, None

        def startCaptureWithCompletionHandler_(self, handler):
            handler(None)
            info[s.SCStreamFrameInfoStatus] = s.SCFrameStatusIdle
            self.output.stream_didOutputSampleBuffer_ofType_(None, sample, s.SCStreamOutputTypeScreen)
            assert not self.output.ready.is_set()
            if self.complete:
                info[s.SCStreamFrameInfoStatus] = s.SCFrameStatusComplete
                self.output.stream_didOutputSampleBuffer_ofType_(None, sample, s.SCStreamOutputTypeScreen)

        def stopCaptureWithCompletionHandler_(self, handler):
            stops.append("stop")

        def removeStreamOutput_type_error_(self, output, kind, error):
            stops.append("remove")

    monkeypatch.setattr(s, "SCStream", SimpleNamespace(alloc=Stream))
    config = s.SCStreamConfiguration.alloc().init()
    image = v.capture("filtered", config)
    assert image.size == (4, 4) and image.getpixel((0, 0)) == (30, 20, 10)
    Stream.complete = False
    with pytest.raises(backends.CaptureError, match="timed out"):
        v.capture("filtered", config, timeout=0.001)
    assert stops == ["stop", "remove"] * 2
