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
bash build.sh "$app"
if [[ -d "$dest" ]]; then
  mv "$dest" "$tmp/previous.app"
fi
mv "$app" "$dest" || { mv "$tmp/previous.app" "$dest"; exit 1; }
open "$dest"
