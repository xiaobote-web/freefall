# Freefall for macOS Ventura

This branch targets Apple silicon on macOS 13.5 and later. It is based on Freefall 0.2.0 at `4ddb9ab`. Build 2 keeps the original bundle identifier and model settings. A different local signature can require granting permissions again.

## Build and test

Install the Apple Command Line Tools and use Python 3.12 or 3.13 for local speech in a source install. Run the commands from the repository root.

| Command | Scope |
| --- | --- |
| `make app` | Local Python environment, menu-bar app, headless client and FixtureApp |
| `make app-debug` | Same targets with debug information |
| `make test-python` | Python regression tests, including simulated capture and temporary installer fixtures |
| `app/scripts/test.sh` | Swift 5.x runs a focused smoke suite. Swift 6 runs the full Swift Testing suite. |
| `scripts/build_dmg.sh --check` | Standalone app, lock and binary checks, signing, mounted offline demo |
| `python3 scripts/check_ventura.py build/dmg/stage/Freefall.app` | Recheck a trusted local build using its bundled Python |

The direct Swift 5.x build uses the selected Command Line Tools without changing the developer directory. Swift 6 uses SwiftPM. The DMG uses hash-locked Python 3.13 and includes the local speech runtime. Speech model weights are optional downloads. CLI microphone capture uses the separate `voice` extra. The Mac app uses AVFoundation.

## Compatibility decisions

- The Swift client uses a short ScreenCaptureKit stream on Ventura when an idle display needs a fresh frame. It carries the original filter and crop. A changed region, changed filter, missing permission or unresolved password field discards the frame. Newer SDKs can use the native screenshot API on macOS 14 and later.
- Python automatically uses MSS for unfiltered desktop captures on Ventura. Explicit SCK or excluded applications use filtered ScreenCaptureKit. A failed exclusion never falls back to unfiltered capture.
- URL validation rejects malformed links on Ventura. AppKit posts accessibility announcements and SwiftUI measures the popover using geometry readers. Main-actor work uses native scheduling on older Swift compilers.
- The installer and updater check the minimum OS before replacing a working app. The upstream release feed is separate from this branch.
- Performance and voice fixtures connect directly to their own loopback WebSocket servers. Remote provider proxy settings are unchanged.

## Manual verification before live use

Start with the Demo model. The bundled self-test uses generated frames. Check a real display in Dry-run mode with a non-sensitive test window, then test Private mode, screen changes, microphone capture, stop shortcuts and the selected provider. These checks require explicit local permissions or an account. Offline tests do not establish live capture or provider behavior. A locally signed build has no Apple notarization.

## Small controls and adjacent list rows in Build 6

When possible, share one app so Freefall can use its numbered accessibility controls. For a dense list, name the row and control. For example, “先放大列表，确认第二行名称，再单击这一行右侧的星标。看不清就停下。”

On macOS, planners using the 0–1000 grid can request a single region with inspect X Y W H. On the next turn, zoomclick X Y uses a local 0–1000 grid across that crop. A model can still choose an ordinary full-frame click. Zooming can cost another model turn and enlarges existing pixels only.

Freefall maps the zoom point to the full screenshot before risk assessment. Only a normal single left click goes to the client. The rest of the zoom-click reply is ignored, including after a rejected zoom click. Guide never enables zoom clicks. A changed display mapping requires a new observation. The server checks surrounding pixels for changes, including nearby row text when available. Identical rows and changes after the last frame can still lead to a miss.
