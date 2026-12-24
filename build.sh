#!/bin/bash
set -eu
cd "$(dirname "$0")"
app="$1"
res="$app/Contents/Resources"
mkdir -p "$app/Contents/MacOS" "$res/scripts"
swiftc main.swift -o "$app/Contents/MacOS/LocalScribe"
cp scripts/*.py "$res/scripts/"
cp -R studio "$res/"
cp LocalScribe.icns "$res/"
cat > "$app/Contents/Info.plist" <<PLIST
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>LocalScribe</string>
<key>CFBundleIdentifier</key><string>local.localscribe.studio</string>
<key>CFBundleName</key><string>LocalScribe</string>
<key>CFBundleIconFile</key><string>LocalScribe.icns</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>2</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
cp pyproject.toml uv.lock "$res/"
codesign --force --sign - "$app"
