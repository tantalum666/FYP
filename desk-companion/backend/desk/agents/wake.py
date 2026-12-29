"""Local keyword spotting. Audio stays local until a configured phrase is detected."""

from bisect import bisect_right
from collections import deque
from functools import lru_cache, partial
import hashlib
import json
import math
from pathlib import Path
import tempfile

from .isolated_name import IsolatedName


class AmbientNoiseGate:
    """Estimate the room floor from recent 10 ms frames, retaining quiet syllables."""

    def __init__(self):
        self.levels = deque(maxlen=140)
        self.floor = 0.0
        self.signal_floor = 0.0
        self.frames = 0
        self.hold = 0
        self.remainder = []

    def filter(self, samples, observe=None):
        samples = self.remainder + list(samples)
        whole = len(samples) - len(samples) % 160
        self.remainder = samples[whole:]
        result = []
        for offset in range(0, whole, 160):
            frame = samples[offset : offset + 160]
            rms = math.sqrt(sum(x * x for x in frame) / len(frame))
            self.levels.append(rms)
            self.frames += 1
            if self.frames % 8 == 0:
                levels = sorted(self.levels)
                self.floor = min(0.014, levels[int((len(levels) - 1) * 0.16)])
                # A suspended or newly opened audio graph can emit digital silence
                # before the actual room arrives. Do not count it as room noise
                # when delimiting a stand-alone name.
                first = bisect_right(levels, 0.0004)
                self.signal_floor = (min(0.014, levels[first + int((len(levels) - first - 1) * 0.16)])
                                     if first < len(levels) else 0.0)
            if observe is not None:
                observe(frame, rms, self.signal_floor)
            if self.floor <= 0.0009:
                result.extend(frame)
                continue
            if rms > max(0.0025, self.floor * 1.5):
                self.hold = 10
            elif self.hold > 0:
                self.hold -= 1
            else:
                result.extend([0.0] * len(frame))
                continue
            result.extend(frame)
        return result


class WakeDetector:
    @classmethod
    def factory(cls, directory, manifest=None, *, phrase="desk"):
        """One pair of engines per listener service, fresh state for each lease."""
        @lru_cache(maxsize=1)
        def engines(verified_manifest):
            return cls._load(Path(directory), phrase)

        return partial(cls, directory, manifest, phrase=phrase, _engines=engines)

    def __init__(self, directory, manifest=None, *, phrase="desk", _engines=None):
        directory = Path(directory)
        manifest = (
            Path(manifest)
            if manifest
            else Path(__file__).resolve().parents[3] / "config" / "wake-model.json"
        )
        # Check every file even on a warm connection. A changed manifest
        # also changes the cache key when the directory stays the same.
        contents = manifest.read_bytes()
        metadata = json.loads(contents)
        for name, details in metadata["files"].items():
            path = directory / name
            if (
                not path.is_file()
                or hashlib.sha256(path.read_bytes()).hexdigest() != details["sha256"]
            ):
                raise ValueError(
                    "Wake model missing or checksum mismatch; run scripts/fetch_wake_model.py"
                )
        if phrase not in {"desk", "alice"}:
            raise ValueError("Unknown local wake phrase")
        self.spotter, recognizer = (
            _engines(contents) if _engines is not None else self._load(directory, phrase)
        )
        self.stream = self.spotter.create_stream()
        self.alice = phrase == "alice"
        self.isolated_name = IsolatedName(recognizer) if self.alice else None
        self.noise_gate = AmbientNoiseGate() if self.alice else None
        self.quiet_samples = 0
        self.quiet_tail = deque(maxlen=2240)
        self.idle = self.alice

    @staticmethod
    def _load(directory, phrase):
        import sherpa_onnx

        keyword_text = (
            "AE1 L AH0 S :1.5 #0.35 @ALICE\nAE1 L IH0 S :1.5 #0.35 @ALICE\nài l ì s ī :1.5 #0.35 @ALICE\n"
            if phrase == "alice"
            else "HH EY1 D EH1 S K :1.5 #0.3 @HEY_DESK\nn ǐ h ǎo zh uō b àn :1.5 #0.3 @你好桌伴\n"
        )
        # Shipped weights can be root-owned/read-only. The pinned recognizer
        # loads its keyword file during construction; no runtime model mutation.
        with tempfile.TemporaryDirectory(prefix="desk-keywords-") as temporary:
            keywords = Path(temporary) / "keywords.txt"
            keywords.write_text(keyword_text)
            model = dict(
                tokens=str(directory / "tokens.txt"),
                encoder=str(directory / "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx"),
                decoder=str(directory / "decoder-epoch-13-avg-2-chunk-8-left-64.onnx"),
                joiner=str(directory / "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx"),
                num_threads=2,
                provider="cpu",
            )
            spotter = sherpa_onnx.KeywordSpotter(
                **model,
                keywords_file=str(keywords),
                # Wait for the word to finish so "Allison" is not heard as "Alice".
                num_trailing_blanks=5 if phrase == "alice" else 1,
            )
        # Finish loading before accepting audio. The first word must not pay
        # the cost of constructing the second-pass recognizer.
        recognizer = None
        if phrase == "alice":
            recognizer = sherpa_onnx.OnlineRecognizer.from_transducer(
                **model, enable_endpoint_detection=False
            )
        return spotter, recognizer

    def reset(self):
        self.spotter.reset_stream(self.stream)
        if self.alice:
            self.isolated_name.reset()
            self.noise_gate = AmbientNoiseGate()
        self.quiet_samples = 0
        self.quiet_tail.clear()
        self.idle = self.alice

    def _decode(self, samples):
        self.stream.accept_waveform(16000, samples)
        while self.spotter.is_ready(self.stream):
            self.spotter.decode_stream(self.stream)
            result = self.spotter.get_result(self.stream)
            if result:
                if self.alice and self.isolated_name.veto_frames and not self.isolated_name.matched:
                    self.spotter.reset_stream(self.stream)
                    self.isolated_name.veto_frames = 0
                    return None
                self.reset()
                return result
        return None

    def accept(self, samples):
        if not self.alice:
            return self._decode(samples)
        samples = self.noise_gate.filter(samples, self.isolated_name.observe)
        # Long near-silence must not determine the encoder alignment of the first
        # syllable. Preserve its soft onset, and finish decoding trailing blanks
        # before retiring a stream. All context here stays on the desk.
        for offset in range(0, len(samples), 640):
            block = samples[offset : offset + 640]
            quiet = max(map(abs, block), default=0) < 0.002
            if self.idle:
                if quiet:
                    self.quiet_tail.extend(block)
                    continue
                onset = next(i for i, sample in enumerate(block) if abs(sample) >= 0.002)
                self.quiet_tail.extend(block[:onset])
                # A fixed 140 ms of preroll aligns features to speech, independent of
                # the Web Audio worklet packet boundary. Keep the original soft onset.
                pad = self.quiet_tail.maxlen - len(self.quiet_tail)
                self.stream = self.spotter.create_stream()
                self._decode([0.0] * (6400 + pad) + list(self.quiet_tail))
                self.quiet_tail.clear()
                self.quiet_samples = 0
                self.idle = False
                block = block[onset:]
            if word := self._decode(block):
                return word
            self.quiet_samples = self.quiet_samples + len(block) if quiet else 0
            if self.quiet_samples >= 19200:
                self.quiet_tail.extend(block)
                self.idle = True
        if self.isolated_name.matched:
            self.reset()
            return "ALICE"
        return None
