#!/bin/bash
set -eu
cd "$(dirname "$0")"
app="$HOME/Applications/LocalScribe.app"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
brew install uv ffmpeg whisper-cpp
runtime="$HOME/Library/Application Support/LocalScribe/runtime"
mkdir -p "$runtime" "$HOME/Applications"
cp pyproject.toml uv.lock "$runtime/"
(cd "$runtime" && uv sync --frozen --python 3.10)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
dest="$app"
app="$tmp/LocalScribe.app"
res="$app/Contents/Resources"
mkdir -p "$app/Contents/MacOS" "$res/scripts"
swiftc main.swift -o "$app/Contents/MacOS/LocalScribe"
cp scripts/*.py "$res/scripts/"
cp -R studio "$res/"
cat > "$app/Contents/Info.plist" <<PLIST
<plist version="1.0"><dict>
<key>CFBundleExecutable</key><string>LocalScribe</string>
<key>CFBundleIdentifier</key><string>local.localscribe.studio</string>
<key>CFBundleName</key><string>LocalScribe</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleVersion</key><string>1</string>
<key>NSHighResolutionCapable</key><true/>
</dict></plist>
PLIST
codesign --force --sign - "$app"
if [[ -d "$dest" ]]; then
  mv "$dest" "$tmp/previous.app"
fi
mv "$app" "$dest" || { mv "$tmp/previous.app" "$dest"; exit 1; }
open "$dest"
