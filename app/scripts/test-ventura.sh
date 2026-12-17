#!/bin/bash
# Offline smoke tests for the Swift 5.x CLT, which lack Swift Testing.
set -eu
cd "$(dirname "$0")/.."
out="$PWD/build/ventura/debug"
bash scripts/ventura.sh "$out" debug
swiftc -target arm64-apple-macos13.5 -I "$out" -I Sources/ProcessPath/include -module-cache-path "$out/cache" \
    scripts/VenturaChecks.swift "$out/FreefallCore.o" "$out/FreefallClient.o" -o "$out/checks"
"$out/checks"
"$out/freefall-client" --help >/dev/null
