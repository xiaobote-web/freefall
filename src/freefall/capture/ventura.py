"""One filtered frame for Ventura's CLI. Import only on macOS with PyObjC."""

import threading

import CoreMedia as CM
import objc
import Quartz as Q
import ScreenCaptureKit as SCK
from Foundation import NSObject
from PIL import Image

from .backends import CaptureError


def _pixels(buffer):
    if Q.CVPixelBufferGetPixelFormatType(buffer) != Q.kCVPixelFormatType_32BGRA:
        raise CaptureError("unexpected ScreenCaptureKit pixel format")
    flags = Q.kCVPixelBufferLock_ReadOnly
    if Q.CVPixelBufferLockBaseAddress(buffer, flags):
        raise CaptureError("cannot lock screen pixels")
    try:
        size = Q.CVPixelBufferGetWidth(buffer), Q.CVPixelBufferGetHeight(buffer)
        stride = Q.CVPixelBufferGetBytesPerRow(buffer)
        data = Q.CVPixelBufferGetBaseAddress(buffer).as_buffer(stride * size[1])
        # Copy while locked. Rows may have padding.
        return Image.frombytes("RGB", size, bytes(data), "raw", "BGRX", stride, 1)
    finally:
        Q.CVPixelBufferUnlockBaseAddress(buffer, flags)


class FreefallFrameOutput(NSObject, protocols=[objc.protocolNamed("SCStreamOutput")]):
    def stream_didOutputSampleBuffer_ofType_(self, stream, sample, kind):
        if kind != SCK.SCStreamOutputTypeScreen or self.ready.is_set():
            return
        try:
            if not CM.CMSampleBufferIsValid(sample):
                return
            info = CM.CMSampleBufferGetSampleAttachmentsArray(sample, False)
            if not info or info[0].get(SCK.SCStreamFrameInfoStatus) != SCK.SCFrameStatusComplete:
                return
            buffer = CM.CMSampleBufferGetImageBuffer(sample)
            if buffer is None:
                return
            self.image = _pixels(buffer)
        except Exception as exc:
            self.error = str(exc)
        self.ready.set()


def capture(filter_, config, timeout=5.0):
    """Never retry a filtered request against the whole desktop."""
    config.setPixelFormat_(Q.kCVPixelFormatType_32BGRA)
    output = FreefallFrameOutput.alloc().init()
    output.ready = threading.Event()
    output.image = output.error = None
    stream = SCK.SCStream.alloc().initWithFilter_configuration_delegate_(filter_, config, None)
    kind = SCK.SCStreamOutputTypeScreen
    ok, error = stream.addStreamOutput_type_sampleHandlerQueue_error_(output, kind, None, None)
    if not ok:
        raise CaptureError(f"cannot register screen output: {error}")

    def started(error):
        if error is not None:
            output.error = str(error)
            output.ready.set()

    try:
        stream.startCaptureWithCompletionHandler_(started)
        if not output.ready.wait(timeout):
            raise CaptureError("ScreenCaptureKit stream timed out")
        if output.error or output.image is None:
            raise CaptureError(f"ScreenCaptureKit stream failed: {output.error}")
        return output.image
    finally:
        output.ready.set()
        stream.stopCaptureWithCompletionHandler_(None)
        stream.removeStreamOutput_type_error_(output, kind, None)
