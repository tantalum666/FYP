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


def _salutation(tokens):
    # Preserve the whole-name constraint when "Hi / Hey / Hello" is spoken
    # without a separating pause. Do not accept an arbitrary word prefix.
    if tuple(tokens[:2]) in {("HH", "EY1"), ("HH", "AY1"), ("HH", "IY1")}:
        return 2
    if len(tokens) >= 4 and tuple(p.rstrip("012") for p in tokens[:4]) in {
        ("HH", "AH", "L", "OW"), ("HH", "EH", "L", "OW"), ("HH", "AH", "L", "UW"),
    }:
        return 4
    return 0


def _called_name(phones):
    return alice_phones(phones[_salutation(phones):])


def _longer_word(tokens):
    """Strong evidence of a sound-alike, from the independent full segment."""
    if len(tokens) < 5:
        return False
    # An additional syllable after Alice (as in Allison), or a stressed
    # syllable with an attached initial consonant (as in palace or Dallas).
    return (
        (alice_phones(tokens[:4]) and tokens[4] in {"AH0", "IH0", "IY0"})
        or (tokens[-5] in {"P", "B", "T", "D", "K", "G", "M", "F"}
            and tokens[-4].endswith("1") and tokens[-3] in {"L", "N"}
            and tokens[-2] in {"AH0", "IH0", "ER0"} and tokens[-1] in {"S", "Z"})
    )


def _double_tempo(samples):
    """Shorten a drawn-out call with waveform-similarity overlap-add, preserving pitch."""
    import numpy as np

    # Keep 16 ms from each frame. Match the neighbouring half-frame before
    # crossfading, so vowel pitch and the final fricative survive compression.
    hop, search = 256, 128
    length = len(samples) // 2
    padded = np.pad(samples, (0, 3 * hop))
    output = np.zeros(length + 2 * hop, dtype=np.float32)
    output[:2 * hop] = padded[:2 * hop]
    fade = np.sin(np.linspace(0, np.pi / 2, hop)) ** 2
    for dest in range(hop, length, hop):
        center = dest * 2
        left, right = max(0, center - search), min(len(samples), center + search)
        candidates = padded[left:right + hop]
        overlap = output[dest:dest + hop]
        cumulative = np.r_[0.0, np.cumsum(np.square(candidates, dtype=np.float64))]
        power = cumulative[hop:] - cumulative[:-hop]
        if np.dot(overlap, overlap) > 1e-7 and power.max() > 1e-7:
            correlation = np.correlate(candidates, overlap, mode="valid") / np.sqrt(np.maximum(power, 1e-9))
            center = left + int(correlation.argmax())
        frame = padded[center:center + 2 * hop]
        output[dest:dest + hop] = overlap * (1 - fade) + frame[:hop] * fade
        output[dest + hop:dest + 2 * hop] = frame[hop:]
    return output[:length]


class IsolatedName:
    """Keep a bounded speech segment in RAM and check it only after a quiet ending."""

    # The caller supplies 10 ms frames at 16 kHz. The two initial voiced frames
    # reject isolated taps; 300 ms at the end allows word-final consonants through.
    LEAD = 24
    END = 30
    LONG_END = 55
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
        self.onset_room = 0.0
        self.matched = False
        self.veto_frames = 0

    def observe(self, frame, rms, floor):
        self.veto_frames = max(0, self.veto_frames - 1)
        if self.matched:
            return
        if not self.elapsed:
            self.onset_room = floor
        elif self.elapsed >= 90 and self.frames is not None and self.onset_room:
            # A sustained vowel can fill the room-floor history. Growing the
            # threshold without bound here clips a quieter word-final S.
            floor = min(floor, 5 * self.onset_room)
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
            ending = self.LONG_END if duration >= 100 else self.END
            if self.quiet == ending:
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
        if _called_name(phones):
            return True
        if _longer_word(phones):
            # The streaming spotter runs several frames behind this bounded
            # word check. Discard only its delayed hit, never the next phrase.
            self.veto_frames = 45
            return False
        if _salutation(phones) or (
            3 <= len(phones) <= 6 and phones[-1] in {"s", "S"} and "l" in phones
        ):
            # An accent can change the opening vowel or switch the decoder
            # language. The alternate alignment must recover the full name.
            return any(
                _called_name(self._phones(values[(self.LEAD - lead) * self.FRAME:]))
                for lead in (12, 20)
            )
        # A longer word or a different initial consonant cannot be a stand-alone
        # Alice. Recheck ambiguous short names, not general speech.
        if (len(phones) > 5
                or (phones and _vowel(phones[0]) not in {"a", "ai", "an", "AE1", "AA1", "EH1", "AH0", "AY1"})
                or (len(phones) > 1 and phones[1] not in {"l", "L"})
                or (len(phones) > 3 and phones[3] not in {"s", "S"})
                or (len(phones) == 5 and _vowel(phones[4]) != "i")):
            return False
        # Check the untouched word at two neighbouring encoder alignments.
        for lead in (12, 16):
            if _called_name(self._phones(values[(self.LEAD - lead) * self.FRAME:])):
                return True
        if duration >= 100:
            # The last syllable of a slow name gets a longer quiet ending. Try
            # a normal speaking pace without increasing the speaker's pitch.
            for lead in (8, 12):
                word = values[(self.LEAD - lead) * self.FRAME:]
                if alice_phones(self._phones(_double_tempo(word))):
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
