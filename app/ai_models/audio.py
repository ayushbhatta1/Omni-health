import numpy as np
import torch
import torchaudio
from scipy import signal  # noqa: F401  (a missing scipy makes audio unavailable at load)
from transformers import Wav2Vec2Model, Wav2Vec2Processor

from .errors import InputDecodeError

TARGET_SAMPLE_RATE = 16000  # wav2vec2 was trained on 16 kHz mono
MAX_SECONDS = 60
# Refused before decoding: many channels or a high rate multiply decode memory and time
MAX_CHANNELS = 2
MAX_SAMPLE_RATE = 48000


def _resample(audio: np.ndarray, orig_sr: int, target_sr: int) -> np.ndarray:
    """Resample 1-D audio with torchaudio, else scipy, else librosa."""
    try:
        import torchaudio.functional as F
        return F.resample(torch.from_numpy(audio), orig_sr, target_sr).numpy()
    except ImportError:
        pass
    try:
        from math import gcd

        from scipy.signal import resample_poly
        g = gcd(orig_sr, target_sr)
        return resample_poly(audio, target_sr // g, orig_sr // g)
    except ImportError:
        import librosa
        return librosa.resample(audio, orig_sr=orig_sr, target_sr=target_sr)


def preprocess_audio(audio: np.ndarray, sample_rate: int):
    """Return (16 kHz mono float32 audio capped at MAX_SECONDS, truncated flag).

    `audio` is (samples,) or (channels, samples)."""
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim == 2:
        audio = audio.mean(axis=0)
    truncated = audio.shape[0] > MAX_SECONDS * sample_rate
    audio = audio[: MAX_SECONDS * sample_rate]
    if sample_rate != TARGET_SAMPLE_RATE:
        audio = _resample(audio, sample_rate, TARGET_SAMPLE_RATE)
    return np.asarray(audio[: MAX_SECONDS * TARGET_SAMPLE_RATE], dtype=np.float32), truncated


def _audio_header(audio_path):
    """Return (channels, sample_rate) from the file's header without decoding it.
    soundfile reads WAV/OGG/MP3; anything it can't open goes to audioread."""
    try:
        import soundfile
        info = soundfile.info(audio_path)
        return info.channels, info.samplerate
    except (ImportError, RuntimeError, OSError, ValueError, EOFError):
        pass
    import audioread
    try:
        with audioread.audio_open(audio_path) as f:
            return f.channels, f.samplerate
    except (audioread.exceptions.DecodeError, RuntimeError, OSError, ValueError, EOFError) as exc:
        raise InputDecodeError("audio") from exc


def check_audio_header(audio_path):
    """Raise InputDecodeError for more than MAX_CHANNELS channels or a rate over MAX_SAMPLE_RATE."""
    channels, sample_rate = _audio_header(audio_path)
    if not (0 < channels <= MAX_CHANNELS and 0 < sample_rate <= MAX_SAMPLE_RATE):
        raise InputDecodeError("audio")


def decode_audio(audio_path):
    """Decode a little past the cap, so longer files can be reported as truncated.
    Raises InputDecodeError for files that aren't decodable audio or whose header
    declares too many channels or too high a sample rate."""
    import librosa
    from audioread.exceptions import DecodeError
    check_audio_header(audio_path)
    try:
        waveform, sample_rate = librosa.load(audio_path, sr=None, mono=False,
                                             duration=MAX_SECONDS + 1)
    except (RuntimeError, ValueError, EOFError, OSError, DecodeError) as exc:
        raise InputDecodeError("audio") from exc
    if waveform.size == 0:
        raise InputDecodeError("audio")
    return waveform, sample_rate


class AudioAnalyzer:
    def __init__(self):
        self.wav2vec_processor = Wav2Vec2Processor.from_pretrained("facebook/wav2vec2-base-960h")
        self.wav2vec_model = Wav2Vec2Model.from_pretrained("facebook/wav2vec2-base-960h")

    def analyze_audio(self, audio_path):
        """
        Analyze audio for medical conditions
        """
        # Load audio (a little past the cap, so longer files can be reported as truncated)
        waveform, sample_rate = decode_audio(audio_path)
        audio, truncated = preprocess_audio(waveform, sample_rate)

        # Process audio
        inputs = self.wav2vec_processor(audio, sampling_rate=TARGET_SAMPLE_RATE,
                                        return_tensors="pt")
        features = self.wav2vec_model(**inputs).last_hidden_state

        # Extract features
        analysis = {
            "features": features.detach().numpy().tolist(),
            "sample_rate": TARGET_SAMPLE_RATE,
            "duration": audio.shape[0] / TARGET_SAMPLE_RATE,
            "truncated": truncated,
        }

        return analysis

    def analyze_breathing(self, audio_path):
        """
        Analyze breathing patterns
        """
        try:
            waveform, sample_rate = torchaudio.load(audio_path)
            # Add breathing pattern analysis logic
            return {"status": "success", "patterns": []}
        except Exception as e:
            return {"error": str(e)}

    def analyze_speech(self, audio_path):
        """
        Analyze speech patterns for neurological conditions
        """
        try:
            waveform, sample_rate = torchaudio.load(audio_path)
            # Add speech pattern analysis logic
            return {"status": "success", "patterns": []}
        except Exception as e:
            return {"error": str(e)}

    def detect_cough(self, audio_path):
        """
        Detect and analyze cough patterns
        """
        try:
            waveform, sample_rate = torchaudio.load(audio_path)
            # Add cough detection and analysis logic
            return {"status": "success", "cough_patterns": []}
        except Exception as e:
            return {"error": str(e)}
