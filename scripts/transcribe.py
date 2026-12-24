#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess

import tempfile
import time
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
WHISPER_CPP_MODELS_DIR = Path.home() / "Library/Application Support/LocalScribe/models" / "whisper.cpp"
def normalize_segments(raw_segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    segments = []
    for segment in raw_segments:
        text = str(segment.get("text", "")).strip()
        if not text:
            continue
        segments.append(
            {
                "id": segment.get("id"),
                "start": float(segment.get("start", 0.0)),
                "end": float(segment.get("end", 0.0)),
                "text": text,
            }
        )
    return segments


def normalize_result(raw_result: dict[str, Any], model: str) -> dict[str, Any]:
    segments = normalize_segments(list(raw_result.get("segments", [])))
    text = str(raw_result.get("text", "")).strip()
    if not text:
        text = " ".join(segment["text"] for segment in segments).strip()

    normalized = {
        "backend": "cpp",
        "model": model,
        "language": raw_result.get("language"),
        "duration": raw_result.get("duration"),
        "text": text,
        "segments": segments,
    }
    for key in ("transcription_time_seconds", "source_backend_output", "backend_model"):
        if key in raw_result:
            normalized[key] = raw_result[key]
    return normalized


def convert_audio_for_whisper_cpp(audio_file: Path, output_wav: Path) -> None:
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-i",
            str(audio_file),
            "-ar",
            "16000",
            "-ac",
            "1",
            "-c:a",
            "pcm_s16le",
            str(output_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def transcribe_cpp(audio_file: Path, model_name: str, language: str) -> dict[str, Any]:
    cli_path = "whisper-cli"
    model_path = WHISPER_CPP_MODELS_DIR / f"ggml-{model_name}.bin"

    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = Path(temp_dir)
        wav_path = temp_dir_path / f"{audio_file.stem}.wav"
        output_base = temp_dir_path / "whisper-output"
        convert_audio_for_whisper_cpp(audio_file, wav_path)
        json_path = output_base.with_suffix(".json")

        print(f"Loading whisper.cpp model: {model_name}")
        print(f"Transcribing {audio_file.name} with backend=cpp language={language}")
        started = time.monotonic()
        completed = subprocess.run(
            [
                str(cli_path),
                "-m",
                str(model_path),
                "-f",
                str(wav_path),
                "-l",
                language,
                "-ojf",
                "-of",
                str(output_base),
                "-np",
            ],
            check=False,
        )
        if completed.returncode != 0 and json_path.exists():
            print(
                f"whisper.cpp exited with code {completed.returncode}, "
                "but JSON output was produced; continuing."
            )
        elif completed.returncode != 0:
            raise subprocess.CalledProcessError(completed.returncode, completed.args)
        if not json_path.exists():
            raise RuntimeError(f"whisper.cpp did not produce JSON output: {json_path}")
        raw_result = json.loads(json_path.read_text(encoding="utf-8"))

    segments = []
    for index, segment in enumerate(raw_result.get("transcription", [])):
        segments.append(
            {
                "id": index,
                "start": float(segment.get("offsets", {}).get("from", 0)) / 1000.0,
                "end": float(segment.get("offsets", {}).get("to", 0)) / 1000.0,
                "text": str(segment.get("text", "")),
            }
        )

    result = {
        "language": raw_result.get("result", {}).get("language", language),
        "segments": segments,
        "source_backend_output": raw_result,
        "transcription_time_seconds": round(time.monotonic() - started, 3),
        "backend_model": model_name,
    }
    return normalize_result(result, model=model_name)


