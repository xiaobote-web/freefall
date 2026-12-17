// Run with test-ventura.sh. No permissions, live input, microphone, or screen frames.
import AVFoundation
import CoreVideo
import Foundation
import ImageIO
@testable import FreefallCore
@testable import FreefallClient

for text in ["https://example.org", "https://example.org/a%20b", "mailto:a@example.com?subject=Hi%20there"] {
    let url = try OpenTarget.linkURL(text)
    precondition(url?.absoluteString == text)
}
for text in ["https:///missing", "http://user@example.com", "mailto:a@example.com?attach=example",
             "mailto:a@example.com?subject=x%0Aheader", "https://example.com/%00", "mailto:a@example.org?cc=b@example.org",
             "mailto:a@example.org,b@example.org", "file:///etc/hosts", "https://example.com/a b",
             "https://example.com/%ff", "https://example.com:65536/"] {
    do { _ = try OpenTarget.linkURL(text); fatalError("accepted invalid URL") }
    catch is OpenTarget.LinkError {}
}
var stop = KillSwitch()
precondition(!stop.onEscape(at: 2) && stop.onEscape(at: 2.6) && stop.stopped)
print("PASS: URL handling and emergency stop")

for rate in [44100.0, 48000.0, 96000.0] {
    let format = AVAudioFormat(standardFormatWithSampleRate: rate, channels: 1)!
    let count = AVAudioFrameCount(rate / 10)
    let input = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: count)!
    input.frameLength = count
    for i in 0..<Int(count) { input.floatChannelData![0][i] = Float(sin(Double(i) * 0.1) * 0.25) }
    let converter = PCMConverter(from: format)!
    // Core Audio primes the resampler on the first packet. Check steady-state
    // duration across subsequent buffers, which keep the same converter.
    let first = converter.convert(input)
    precondition(first.count >= 960 && AudioLevel.rms(first) > 0.1)
    // AudioConverter can retain a partial output block between callbacks.
    let next = (0..<100).flatMap { _ in converter.convert(input) }
    print(rate, first.count, next.count, AudioLevel.rms(next))
    precondition(abs(first.count + next.count - 242400) <= 480 && AudioLevel.rms(next) > 0.1)
}
print("PASS: 44.1, 48 and 96 kHz audio to mono 24 kHz")

func updateCheck() throws {
    let root = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    let contents = root.appendingPathComponent("Contents")
    try FileManager.default.createDirectory(at: contents, withIntermediateDirectories: true)
    defer { try? FileManager.default.removeItem(at: root) }
    let plist = try PropertyListSerialization.data(fromPropertyList: ["LSMinimumSystemVersion": "99.0"], format: .xml, options: 0)
    try plist.write(to: contents.appendingPathComponent("Info.plist"))
    do {
        try UpdateInstaller(profile: root).check(staged: root, runningApp: root, expectedVersion: "0.3.0", manifestTeamID: nil)
        fatalError("incompatible update accepted")
    } catch let error as UpdateInstall.Failure {
        precondition(error.message.contains("requires macOS 99.0"))
    }
}
try updateCheck()
print("PASS: incompatible update refused")

var storage: CVPixelBuffer?
precondition(CVPixelBufferCreate(nil, 160, 120, kCVPixelFormatType_32BGRA, nil, &storage) == kCVReturnSuccess)
let white = storage!
CVPixelBufferLockBaseAddress(white, [])
memset(CVPixelBufferGetBaseAddress(white), 255, CVPixelBufferGetBytesPerRow(white) * 120)
CVPixelBufferUnlockBaseAddress(white, [])
let area = DisplayGeometry(id: 1, x: -240, y: 40, widthPt: 80, heightPt: 60, scale: 2)
precondition(Mapping(shotW: 160, shotH: 120, display: area).toShot(-220, 45)?.x == 40)
var frames: [CapturedFrame] = []
let capture = ScreenCapturer(options: CaptureOptions(), clock: SessionClock()) { frames.append($0) }
capture.display = area
capture.fullDisplay = area
var pending: ((CVPixelBuffer?) -> Void)?
capture.snapshot = { cfg, done in
    precondition(cfg.width == 160 && cfg.height == 120)
    pending = done
}
func snapshot(changeRegion: Bool = false) {
    capture.queue.sync {
        capture.lastSent = -10
        capture.lastCallback = -10
        capture.quietTick()
        precondition(capture.snapshotPending)
        if changeRegion { capture.regionSince += 1 }
        pending!(white)
        pending = nil
    }
    capture.queue.sync { precondition(!capture.snapshotPending) }
}
capture.secureFields = { _ in .hold(.noAccess) }
snapshot()
precondition(frames.isEmpty)
capture.secureFields = { _ in .mask([CGRect(x: -220, y: 45, width: 20, height: 12)]) }
snapshot(changeRegion: true)
precondition(frames.isEmpty)
snapshot()
precondition(frames.count == 1)
let source = CGImageSourceCreateWithData(frames[0].jpeg as CFData, nil)!
let cg = CGImageSourceCreateImageAtIndex(source, 0, nil)!
let ctx = CGContext(data: nil, width: 160, height: 120, bitsPerComponent: 8, bytesPerRow: 160,
                    space: CGColorSpaceCreateDeviceGray(), bitmapInfo: 0)!
ctx.draw(cg, in: CGRect(x: 0, y: 0, width: 160, height: 120))
let pixels = ctx.data!.assumingMemoryBound(to: UInt8.self)
print("masked and unmasked luma", pixels[20 * 160 + 60], pixels[20 * 160 + 110])
precondition(pixels[20 * 160 + 60] < 10 && pixels[20 * 160 + 110] > 240)
print("PASS: Retina mapping, stale snapshots, permission holds and password masking")
