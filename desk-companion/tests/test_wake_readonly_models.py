import hashlib
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

from desk.agents.wake import WakeDetector


def test_keyword_setup_does_not_write_installed_model_directory(tmp_path, monkeypatch):
    models = tmp_path / "installed-models"
    models.mkdir()
    names = [
        "tokens.txt", "encoder-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
        "decoder-epoch-13-avg-2-chunk-8-left-64.onnx",
        "joiner-epoch-13-avg-2-chunk-8-left-64.int8.onnx",
    ]
    manifest = {"files": {}}
    for name in names:
        (models / name).write_bytes(b"fixture-model")
        manifest["files"][name] = {"sha256": hashlib.sha256(b"fixture-model").hexdigest()}
    metadata = tmp_path / "manifest.json"
    metadata.write_text(json.dumps(manifest))
    seen = {}

    class Spotter:
        def __init__(self, **options):
            path = Path(options["keywords_file"])
            assert not path.is_relative_to(models)
            seen.update(path=path, keywords=path.read_text())

        def create_stream(self):
            return SimpleNamespace(accept_waveform=lambda *args: None)

        def is_ready(self, _stream):
            return False

    monkeypatch.setitem(sys.modules, "sherpa_onnx", SimpleNamespace(
        KeywordSpotter=Spotter, OnlineRecognizer=SimpleNamespace(from_transducer=lambda **kw: object())
    ))
    original_write = Path.write_text

    def protected_write(path, *args, **kwargs):
        if path.is_relative_to(models):
            raise PermissionError("Installed weights are read-only")
        return original_write(path, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", protected_write)
    detector = WakeDetector(models, metadata, phrase="alice")
    assert detector.accept([0.0] * 320) is None
    assert "@ALICE" in seen["keywords"]
    assert not seen["path"].exists()
    assert sorted(path.name for path in models.iterdir()) == sorted(names)


def test_rearm_reuses_verified_engines_but_no_input_history(tmp_path, monkeypatch):
    model = tmp_path / "tokens.txt"
    manifest = tmp_path / "manifest.json"

    def replace_model(content):
        model.write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        manifest.write_text(json.dumps({"files": {model.name: {"sha256": digest}}}))

    built = []

    class Spotter:
        def __init__(self, **options):
            built.append("spotter")

        def create_stream(self):
            return object()

    def recognizer(**options):
        built.append("recognizer")
        return object()

    monkeypatch.setitem(sys.modules, "sherpa_onnx", SimpleNamespace(
        KeywordSpotter=Spotter, OnlineRecognizer=SimpleNamespace(from_transducer=recognizer)
    ))
    replace_model(b"installed")
    factory = WakeDetector.factory(tmp_path, manifest, phrase="alice")
    assert built == []
    first = factory()
    assert built == ["spotter", "recognizer"]
    first.accept([0.0] * 640)
    assert first.quiet_tail and first.isolated_name.history
    first.isolated_name.veto_frames = 10
    second = factory()
    assert second.spotter is first.spotter and second.stream is not first.stream
    assert second.isolated_name.recognizer is first.isolated_name.recognizer
    assert not second.quiet_tail and not second.isolated_name.history
    assert second.noise_gate.frames == 0 and second.isolated_name.veto_frames == 0
    assert built == ["spotter", "recognizer"]
    model.write_bytes(b"unexpected")
    with pytest.raises(ValueError, match="checksum mismatch"):
        factory()
    replace_model(b"new release")
    third = factory()
    assert third.spotter is not second.spotter
    assert built == ["spotter", "recognizer"] * 2
    other = WakeDetector.factory(tmp_path, manifest, phrase="alice")()
    assert other.spotter is not third.spotter
    desk = WakeDetector.factory(tmp_path, manifest, phrase="desk")()
    assert desk.isolated_name is None and built == ["spotter", "recognizer"] * 3 + ["spotter"]


def test_bad_model_digest_fails_before_loading_runtime(tmp_path, monkeypatch):
    metadata = tmp_path / "manifest.json"
    metadata.write_text(json.dumps({"files": {"tokens.txt": {"sha256": "0" * 64}}}))
    monkeypatch.setitem(sys.modules, "sherpa_onnx", SimpleNamespace())
    with pytest.raises(ValueError, match="checksum mismatch"):
        WakeDetector(tmp_path, metadata, phrase="alice")


def test_room_floor_and_quiet_speech_are_independent_of_packet_boundaries():
    from desk.agents.wake import AmbientNoiseGate

    room = [0.003, -0.003] * 80
    syllable = [0.06, -0.06] * 80
    soft_ending = [0.0027, -0.0027] * 80
    signal = room * 80 + syllable + soft_ending + room * 25
    result = AmbientNoiseGate().filter(signal)
    assert result[70 * 160 : 80 * 160] == [0.0] * 1600
    assert result[80 * 160 : 82 * 160] == syllable + soft_ending
    gate = AmbientNoiseGate()
    split = []
    for start in range(0, len(signal), 113):
        split.extend(gate.filter(signal[start : start + 113]))
    assert split == result

@pytest.mark.parametrize(("phones", "expected"), [
    (["AE1", "L", "IH0", "S"], True),
    (["AA1", "L", "AH0", "S"], True),
    (["ā", "l", "ěi", "s"], True),
    (["ài", "l", "ì", "s", "ī"], True),
    (["AE1", "L", "IH0", "K", "S"], False),            # Alex
    (["AE1", "L", "AH0", "S", "AH0", "N"], False),   # Allison
    (["AH0", "N", "L", "EH1", "S"], False),           # unless
    (["AH0", "L", "IH1", "S", "T"], False),           # a list
    (["D", "AE1", "L", "AH0", "S"], False),           # Dallas
    (["ā", "l", "ěi"], False),                         # missing the ending
    ([], False),
])
def test_independent_name_check_requires_all_and_only_the_name(phones, expected):
    from desk.agents.isolated_name import alice_phones
    assert alice_phones(phones) is expected


def test_joined_greetings_keep_the_complete_name_and_different_names_are_not_calls():
    from desk.agents.isolated_name import _called_name, _longer_word
    alice = ["AE1", "L", "AH0", "S"]
    for prefix in (["HH", "AY1"], ["HH", "EY1"], ["HH", "EH1", "L", "OW0"]):
        assert _called_name(prefix + alice)
        assert not _called_name(prefix + alice[:-1])
        assert not _called_name(prefix + alice + ["AH0", "N"])
    assert _longer_word(["D"] + alice)
    assert _longer_word(["W", "IY1", "N", "P"] + alice)
    assert _longer_word(alice + ["AH0", "N"])
    assert _longer_word(["ài", "l", "ì", "s", "ēn"])
    assert _longer_word(["ài", "l", "ì", "s", "ūn"])
    assert not _longer_word(alice)
    assert not _longer_word(["HH", "AY1"] + alice)


def test_close_name_veto_requires_agreement_and_cannot_accept_a_partial_greeting(monkeypatch):
    np = pytest.importorskip("numpy")
    from desk.agents.isolated_name import IsolatedName

    samples = np.r_[np.zeros(3840), np.ones(5280) * 0.1, np.zeros(4800)]
    checker = IsolatedName({})
    for tokens, decision, veto in [
        (["EH1", "L", "AH0", "S"], False, True),
        (["HH", "EY1", "L", "AH0"], False, False),
        (["HH", "EY1", "L", "AH0", "S"], True, False),
        (["ài", "l", "ì", "s", "ēn"], False, True),
    ]:
        checker.reset()
        monkeypatch.setattr(checker, "_phones", lambda values: tokens)
        assert checker._matches(samples, 33) is decision
        assert bool(checker.veto_frames) is veto
    checker.reset()
    sounds = iter([["EH1", "L", "AH0", "S"]] * 2 + [["AE1", "L", "AH0", "S"]])
    monkeypatch.setattr(checker, "_phones", lambda values: next(sounds))
    assert checker._matches(samples, 33)
    assert not checker.veto_frames


def test_wrong_name_veto_lasts_for_one_late_keyword_only():
    from desk.agents.isolated_name import IsolatedName
    from desk.agents.wake import WakeDetector

    class Spotter:
        def is_ready(self, stream):
            return True

        def decode_stream(self, stream):
            pass

        def get_result(self, stream):
            return "ALICE"

        def reset_stream(self, stream):
            pass

    class Stream:
        def accept_waveform(self, *args):
            pass

    wake = WakeDetector.__new__(WakeDetector)
    wake.alice = True
    wake.spotter = Spotter()
    wake.stream = Stream()
    wake.isolated_name = IsolatedName({})
    wake.isolated_name.veto_frames = 45
    wake.quiet_tail = []
    assert wake._decode([]) is None
    assert wake._decode([]) == "ALICE"
    wake.isolated_name.veto_frames = 45
    for _ in range(45):
        wake.isolated_name.observe([0.0] * 160, 0., 0.)
    assert wake.isolated_name.veto_frames == 0


def test_isolated_name_waits_for_the_ending_and_releases_long_speech(monkeypatch):
    from desk.agents.isolated_name import IsolatedName
    listener = IsolatedName({})
    checks = []
    def review(samples, duration):
        checks.append(duration)
        return True
    monkeypatch.setattr(listener, "_matches", review)
    def feed(level, frames):
        for _ in range(frames):
            listener.observe([level] * 160, level, 0.003)

    feed(0.1, 1)
    feed(0.003, 60)
    assert not checks and not listener.matched
    feed(0.10, 75)
    feed(0.003, listener.END - 1)
    assert not checks
    feed(0.003, 1)
    assert listener.matched and checks == [75]
    listener.reset()
    feed(0.1, listener.MAX + 100)
    assert listener.frames is None
    feed(0.003, listener.END)
    assert checks == [75] and not listener.matched
    feed(0.07, 40)
    listener.reset()
    feed(0., listener.END)
    assert checks == [75] and not listener.matched


def test_digital_standby_does_not_hide_the_new_room_floor():
    from desk.agents.wake import AmbientNoiseGate

    gate = AmbientNoiseGate()
    levels = []
    gate.filter([0.] * 32000)
    gate.filter([0.005, -0.005] * 640, lambda frame, rms, room: levels.append(room))
    assert levels[-1] == pytest.approx(0.005)


def test_rescoring_a_partial_name_requires_independent_full_word(monkeypatch):
    pytest.importorskip("sherpa_onnx")
    np = pytest.importorskip("numpy")
    from desk.agents.isolated_name import IsolatedName

    checker = IsolatedName({})
    checker.recognizer = object()
    sample = np.r_[np.zeros(3840), np.ones(16000) * 0.1, np.zeros(4800)]
    offered = iter([["ā", "l", "ěi"], ["ā", "l", "ěi", "s"]])
    monkeypatch.setattr(checker, "_phones", lambda values: next(offered))
    assert checker._matches(sample, 100)
    monkeypatch.setattr(checker, "_phones", lambda values: ["ā", "l", "ěi"])
    assert not checker._matches(sample, 100)
    for other_name in (["AA1", "L", "IH0", "S", "AH0", "N"],
                       ["AE1", "L", "AH0", "K", "S"], ["AH0", "N", "L", "EH1", "S"]):
        offered = iter([other_name])
        monkeypatch.setattr(checker, "_phones", lambda values: next(offered))
        assert not checker._matches(sample, 100)

def test_time_compression_preserves_vowel_pitch_and_end():
    np = pytest.importorskip("numpy")
    from desk.agents.isolated_name import _double_tempo

    tone = np.sin(2 * np.pi * 200 * np.arange(16000) / 16000).astype(np.float32)
    tone[12000:] = 0
    out = _double_tempo(tone)
    assert len(out) == 8000
    spectrum = np.abs(np.fft.rfft(out[1000:5000] * np.hanning(4000)))
    assert np.argmax(spectrum) * 16000 / 4000 == pytest.approx(200, abs=5)
    assert np.max(np.abs(out[-1200:])) < 0.01
