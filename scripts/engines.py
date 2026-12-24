import hashlib
import json
import subprocess
import tempfile
import time
from pathlib import Path

from transcribe import WHISPER_CPP_MODELS_DIR, convert_audio_for_whisper_cpp

ROOT = WHISPER_CPP_MODELS_DIR.parent / "asr"
PARA = "sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8"
VOSK = "vosk-model-small-de-0.15"
EXTRA = {
    "parakeet": (PARA, "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"+PARA+".tar.bz2",
                 "daf34ca320386195087cf4a8fe1080b50cc3da2a5648a6a06291f69be5ca18e8", "de en fr es it auto"),
    "vosk": (VOSK, "https://alphacephei.com/vosk/models/"+VOSK+".zip",
             "b7e53c90b1f0a38456f4cd62b366ecd58803cd97cd42b06438e2c131713d5e43", "de"),
}

def install(name, report, archive=None):
    folder, url, checksum, _ = EXTRA[name]
    ROOT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
        if archive is None:
            archive = Path(tmp)/"archive"
            report(stage="download", done=0, total=0)
            with subprocess.Popen(["curl","-fsSL","--max-time","1800","-D",str(Path(tmp)/"headers"),url],stdout=subprocess.PIPE) as proc, archive.open("wb") as out:
                while data := proc.stdout.read(1048576):
                    if not out.tell():
                        headers = (Path(tmp)/"headers").read_text(errors="replace").splitlines()
                        lengths = [h.split(":",1)[1].strip() for h in headers if h.lower().startswith("content-length:")]
                        total = int(lengths[-1]) if lengths and lengths[-1].isdigit() else 0
                    out.write(data)
                    report(stage="download", done=out.tell(), total=total)
                if proc.wait():
                    raise ValueError("İndirme başarısız.")
        digest = hashlib.sha256()
        with archive.open("rb") as src:
            while data := src.read(1048576):
                digest.update(data)
        if digest.hexdigest() != checksum:
            raise ValueError("Model doğrulanamadı.")
        subprocess.run(["tar","-xf",str(archive),"-C",tmp],check=True)
        (Path(tmp)/folder).rename(ROOT/folder)

def recognize(audio, name, lang):
    import wave
    import numpy as np
    if lang not in EXTRA[name][3].split():
        raise ValueError("Bu model seçilen dili desteklemiyor.")
    started = time.monotonic()
    folder = ROOT/EXTRA[name][0]
    segments = []
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp)/"sample.wav"
        convert_audio_for_whisper_cpp(audio,wav)
        with wave.open(str(wav),"rb") as f:
            if name == "parakeet":
                import sherpa_onnx
                engine = sherpa_onnx.OfflineRecognizer.from_transducer(
                    encoder=str(folder/"encoder.int8.onnx"), decoder=str(folder/"decoder.int8.onnx"),
                    joiner=str(folder/"joiner.int8.onnx"), tokens=str(folder/"tokens.txt"),
                    model_type="nemo_transducer", num_threads=4)
            else:
                import vosk
                vosk.SetLogLevel(-1)
                engine = vosk.KaldiRecognizer(vosk.Model(str(folder)),16000)
                engine.SetWords(True)
            while f.tell() < f.getnframes():
                start = f.tell()/16000
                data = f.readframes(16000*25)
                if name == "parakeet":
                    stream = engine.create_stream()
                    stream.accept_waveform(16000,np.frombuffer(data,dtype="<i2").astype("float32")/32768)
                    engine.decode_stream(stream)
                    text = stream.result.text.strip()
                    end = f.tell()/16000
                else:
                    engine.AcceptWaveform(data)
                    item = json.loads(engine.FinalResult())
                    engine.Reset()
                    text = item["text"]
                    end = f.tell()/16000
                if text:
                    segments.append(dict(id=len(segments),start=start,end=end,text=text))
    return dict(model=name,backend="sherpa-onnx" if name=="parakeet" else "vosk",
                language=lang,segments=segments,text=" ".join(x["text"] for x in segments),
                transcription_time_seconds=round(time.monotonic()-started,3))
