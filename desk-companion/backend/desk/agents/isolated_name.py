"""A short, local second pass for a caller saying Alice on its own."""

from collections import deque
from itertools import chain
from unicodedata import combining, normalize


def _vowel(token):
    return "".join(char for char in normalize("NFD", token) if not combining(char))


def alice_phones(tokens):
    # The bilingual acoustic model can emit Mandarin initials/finals or English
    # phones for the same speaker. Require the entire name, including its final S.
    if len(tokens) == 5 and tokens[3] == "s" and _vowel(tokens[4]) == "i":
        tokens = tokens[:4]
    if len(tokens) != 4:
        return False
    first, lateral, vowel, final = tokens
    onset = first in {"AE1", "AA1"} or _vowel(first) in {"a", "ai"}
    middle = vowel in {"AH0", "IH0", "IY0"} or _vowel(vowel) in {"i", "ei"}
    return onset and lateral in {"L", "l"} and middle and final in {"S", "s"}


class IsolatedName:
    """Keep a bounded speech segment in RAM and check it only after a quiet ending."""

    # The caller supplies 10 ms frames at 16 kHz. The two initial voiced frames
    # reject isolated taps; 300 ms at the end allows word-final consonants through.
    LEAD = 24
    END = 30
    MAX = 240
    FRAME = 160

    def __init__(self, model):
        self.model = model
        self.recognizer = None
        self.reset()

    def reset(self):
        self.history = deque(maxlen=self.LEAD + 1)
        self.frames = None
        self.elapsed = 0
        self.quiet = 0
        self.onset = 0
        self.matched = False

    def observe(self, frame, rms, floor):
        if self.matched:
            return
        voiced = rms > max(0.0025, 3 * floor)
        self.onset = self.onset + 1 if voiced else 0
        if not self.elapsed:
            if self.onset >= 2:
                # History ends with the first voiced frame of this utterance.
                missing = self.LEAD + 1 - len(self.history)
                self.frames = [[0.0] * self.FRAME] * missing + list(self.history)
                self.elapsed = 1
        if self.elapsed:
            self.elapsed += 1
            self.quiet = 0 if voiced else self.quiet + 1
            duration = self.elapsed - self.quiet
            if duration > self.MAX:
                # Ignore the entire long utterance, including its last syllables.
                self.frames = None
            if self.frames is not None:
                self.frames.append(frame)
            if self.quiet == self.END:
                if self.frames and duration >= 15:
                    self.matched = self._matches(list(chain.from_iterable(self.frames)), duration)
                self.frames = None
                self.elapsed = self.quiet = 0
        self.history.append(frame)

    def _matches(self, samples, duration):
        import numpy as np
        import sherpa_onnx

        # Reuse exactly the installed, checksum-verified bilingual weights. No
        # language service, transcript, additional model download or enrolment.
        if self.recognizer is None:
            self.recognizer = sherpa_onnx.OnlineRecognizer.from_transducer(
                **self.model, enable_endpoint_detection=False
            )
        values = np.asarray(samples, dtype=np.float32)
        # Align the analysis window to this word's acoustic onset. Absolute
        # microphone gain and the worklet's packet boundary must not place its
        # first vowel in a different encoder chunk.
        squared = np.r_[0.0, np.cumsum(np.square(values, dtype=np.float64))]
        energy = squared[self.FRAME:] - squared[:-self.FRAME]
        active = np.flatnonzero(energy >= energy.max() * 0.08**2)
        start = max(0, active[0] + self.FRAME // 2 - 12 * self.FRAME)
        end = active[-1] + self.FRAME // 2 + self.END * self.FRAME
        phones = self._phones(values[start:end])
        if alice_phones(phones):
            return True
        # A longer word or a different initial consonant cannot be a stand-alone
        # Alice. Recheck ambiguous short names, not general speech.
        if (len(phones) > 5
                or (phones and _vowel(phones[0]) not in {"a", "ai", "an", "AE1", "AA1", "EH1", "AH0", "AY1"})
                or (len(phones) > 1 and phones[1] not in {"l", "L"})
                or (len(phones) > 3 and phones[3] not in {"s", "S"})
                or (len(phones) == 5 and _vowel(phones[4]) != "i")):
            return False
        # Feature alignment changes at a chunk boundary. Probe the original
        # ending, starting at neighbouring 40 ms worklet boundaries. For a
        # drawn-out call, also check two modest pace changes. Every pass must
        # still produce the complete name before a wake can be emitted.
        rates = (1.0, 1.2, 1.25) if duration >= 95 else (1.0,)
        for rate in rates:
            for lead in (12, 16, 8):
                utterance = values[(self.LEAD - lead) * self.FRAME:]
                if rate != 1:
                    pos = np.arange(0, len(utterance), rate)
                    utterance = np.interp(pos, np.arange(len(utterance)), utterance).astype(np.float32)
                if alice_phones(self._phones(utterance)):
                    return True
        return False

    def _phones(self, samples):
        stream = self.recognizer.create_stream()
        stream.accept_waveform(16000, samples)
        stream.accept_waveform(16000, [0.0] * 9600)
        stream.input_finished()
        while self.recognizer.is_ready(stream):
            self.recognizer.decode_stream(stream)
        return self.recognizer.tokens(stream)
