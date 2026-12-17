#!/bin/bash
# Called by bundle.sh with Swift 5.8–5.10. Build all products without SwiftPM.
set -eu
cd "$(dirname "$0")/.."
out=$1
mkdir -p "$out"
target=arm64-apple-macos13.5
flags=(-target "$target" -module-cache-path "$out/cache" -swift-version 5
       -I "$out" -I Sources/ProcessPath/include -whole-module-optimization)
case "$2" in
    release) flags+=(-O) ;;
    debug) flags+=(-Onone -g -DDEBUG -enable-testing) ;;
    *) echo 'Expected release or debug' >&2; exit 2 ;;
esac
for name in FreefallCore FreefallClient FreefallApp freefall-client FixtureApp; do
    echo "Building $name"
    files=()
    while IFS= read -r -d '' file; do files+=("$file"); done < <(find "Sources/$name" -name '*.swift' -print0)
    case "$name" in
        FreefallCore|FreefallClient)
            swiftc "${flags[@]}" -module-name "$name" -parse-as-library -emit-module \
                -emit-module-path "$out/$name.swiftmodule" -emit-object "${files[@]}" -o "$out/$name.o"
            ;;
        FixtureApp)
            swiftc "${flags[@]}" -module-name FixtureApp "${files[@]}" -o "$out/FixtureApp"
            ;;
        *)
            swiftc "${flags[@]}" -module-name "${name//-/_}" "${files[@]}" -emit-object -o "$out/$name.o"
            swiftc -target "$target" "$out/$name.o" "$out/FreefallCore.o" "$out/FreefallClient.o" \
                -framework ScreenCaptureKit -framework AVFoundation -framework ApplicationServices \
                -framework AppKit -framework Carbon -framework CoreAudio -framework AudioToolbox \
                -framework ServiceManagement -framework Security -o "$out/$name"
            ;;
    esac
done
