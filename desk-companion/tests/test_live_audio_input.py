import asyncio

import pytest

from desk.live_audio_input import LiveAudioInput
from desk.store import DomainError


def test_stalled_send_preserves_pcm_order_without_catching_up_in_a_burst():
    async def run():
        now = [12.0]
        async def sleep(delay):
            now[0] += delay
        stream = LiveAudioInput(lambda: now[0], sleep)
        pieces = [b"ab" * 1600, b"cd" * 640, b"ef" * 180]
        for item in pieces:
            stream.append(item)
        received = []
        done = asyncio.Event()
        async def send(item):
            if len(received) == 1:
                now[0] += 0.8
            received.append((now[0], item))
            if sum(len(s) for _, s in received) == sum(map(len, pieces)):
                done.set()
        task = asyncio.create_task(stream.forward(send))
        await asyncio.wait_for(done.wait(), 2)
        stream.close()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert b"".join(s for _, s in received) == b"".join(pieces)
        for (at, part), (next_at, _) in zip(received, received[1:]):
            assert next_at - at >= len(part) / 32000 - 0.00201
        assert stream.report()["maximum_early_send_ms"] <= 2.01
        assert stream.queued == 0
    asyncio.run(run())


def test_local_stop_discards_the_audio_tail_while_the_sender_is_paced():
    async def run():
        waiting = asyncio.Event()
        async def sleep(_):
            waiting.set()
            await asyncio.Event().wait()
        stream = LiveAudioInput(lambda: 3.0, sleep)
        stream.append(b"ab" * 3200)
        sent = []
        async def send(part):
            sent.append(part)
        task = asyncio.create_task(stream.forward(send))
        await asyncio.wait_for(waiting.wait(), 2)
        stream.close()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        stream.append(b"zz" * 640)
        assert len(sent) == 1 and stream.queue.empty() and stream.queued == 0
    asyncio.run(run())


def test_backlog_is_bounded_by_audio_duration():
    stream = LiveAudioInput(max_seconds=6)
    stream.append(b"ab" * (6 * 16000))
    with pytest.raises(DomainError) as error:
        stream.append(b"zz")
    assert error.value.code == "VOICE_INPUT_BACKLOG"


def test_delayed_silence_keeps_its_edges_and_all_quiet_speech_in_order():
    async def run():
        now = [0.0]
        async def sleep(delay):
            now[0] += delay
        stream = LiveAudioInput(lambda: now[0], sleep)
        first = b"ab" * 800
        quiet = b"\x02\x00" * (12 * 16000)
        soft_words = b"\x55\x00" * 1400
        stream.append(first + quiet + soft_words)
        assert stream.quiet_elided > 10 * 32000
        assert stream.peak < 2 * 32000
        expected = len(first + quiet + soft_words) - stream.quiet_elided
        received = bytearray()
        done = asyncio.Event()
        async def send(part):
            received.extend(part)
            if len(received) == expected:
                done.set()
        task = asyncio.create_task(stream.forward(send))
        await asyncio.wait_for(done.wait(), 2)
        stream.close()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert received[:len(first)] == first and received[-len(soft_words):] == soft_words
        assert b"\x02\x00" * (16000 // 2) in received
    asyncio.run(run())

def test_normal_websocket_write_time_does_not_accumulate_in_live_pcm():
    async def run():
        now = [0.]
        async def sleep(delay):
            now[0] += delay
        stream = LiveAudioInput(lambda: now[0], sleep)
        sent = []
        done = asyncio.Event()
        audio = b"ab" * (16000 * 4)
        for offset in range(0, len(audio), 1280):
            stream.append(audio[offset:offset + 1280])

        async def send(part):
            now[0] += 0.006
            sent.append(part)
            if sum(map(len, sent)) == len(audio):
                done.set()
        task = asyncio.create_task(stream.forward(send))
        await asyncio.wait_for(done.wait(), 2)
        stream.close()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
        assert b"".join(sent) == audio
        assert 3.90 <= now[0] <= 4.01
        assert stream.report()["maximum_early_send_ms"] <= 2
    asyncio.run(run())


def test_backlog_can_elide_stationary_room_noise_but_preserves_soft_speech():
    stream = LiveAudioInput()
    ambient = b"\x38\x00" * 16000
    soft_words = b"\x55\x00" * 16000
    stream.append(ambient * 4)
    skipped = stream.quiet_elided
    assert skipped > 3 * stream.bytes_per_second
    stream.append(soft_words)
    assert stream.quiet_elided == skipped
