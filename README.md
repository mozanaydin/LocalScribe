# LocalScribe

Local speech transcription for Apple Silicon Macs. A Swift macOS window hosts the Turkish Studio interface using WKWebView. Its Python service listens on loopback only. No browser tab or cloud transcription account is required.

## Install

Install Homebrew and Apple Command Line Tools first. Quit any running copy before installing or updating.

```bash
git clone https://github.com/mozanaydin/LocalScribe.git
cd LocalScribe
bash install.sh
```

Alternatively use Code → Download ZIP, extract the archive and run `bash install.sh` in the extracted directory. The script installs uv, FFmpeg and whisper-cpp via Homebrew, creates a Python 3.10 environment and compiles the app locally. Launch **LocalScribe** from **Finder → Go → Home → Applications**. After installation the source directory can be removed. Keep the Homebrew dependencies and uv Python installation.

## Use

Choose a recording and its language, select a model and confirm any required download. Models come from Hugging Face, sherpa-onnx or Alpha Cephei. Use the model table to select multiple engines and run them sequentially. Results appear side by side. Single-model results support PDF, DOCX, Markdown, TXT and JSON export. Save before closing.

Whisper, NVIDIA Parakeet via sherpa-onnx and German Vosk run locally. Parakeet and Vosk use 25-second segments that may split words. Speed measures audio duration divided by processing time, excluding download. Compare the same audio and language.

Models, runtime and timing history live in `~/Library/Application Support/LocalScribe`. Temporary audio is removed after processing. Quit the app before removing its support directory. This is a locally built app, not an Apple-notarized binary or a Homebrew cask.
