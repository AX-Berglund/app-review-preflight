#!/bin/sh
# Compile the two probes for iOS and print what a linked binary shows for each
# required-reason API: the undefined symbols (nm -u) and the Objective-C selector names
# (the __TEXT,__objc_methname section). This is where the `symbols` and `selectors` in
# src/preflight/data/required_reason_apis.yaml come from. Needs Xcode.
set -eu
cd "$(dirname "$0")"
sdk=$(xcrun --sdk iphoneos --show-sdk-path)
xcrun swiftc -sdk "$sdk" -target arm64-apple-ios16.0 -parse-as-library -emit-library \
    -module-name Probe -o probe_swift.dylib probe.swift
xcrun clang -isysroot "$sdk" -target arm64-apple-ios16.0 -fobjc-arc -dynamiclib \
    -framework Foundation -framework UIKit -o probe_objc.dylib probe.m
for lib in probe_swift.dylib probe_objc.dylib; do
    echo "== $lib: undefined symbols"
    nm -u "$lib"
    echo "== $lib: selectors"
    otool -v -s __TEXT __objc_methname "$lib" | tail -n +3 | cut -d' ' -f2-
done
rm -f probe_swift.dylib probe_objc.dylib
