"""Forward live microphone PCM in order at its recorded sample rate."""

import asyncio
from array import array
import sys
import time

from .store import DomainError


class LiveAudioInput:
    bytes_per_second = 16000 * 2
    packet_bytes = 1280  # 40 ms on the desk's mono PCM16 input.

    def __init__(self, clock=time.monotonic, sleep=asyncio.sleep, *, max_seconds=60):
        self.clock, self.sleep = clock, sleep
        self.capacity = self.bytes_per_second * max_seconds
        self.queue = asyncio.Queue(maxsize=max(512, int(max_seconds * 100)))
        self.queued = self.peak = self.sent = 0
        self.quiet_run = self.quiet_elided = 0
        self.quiet_tail = None
        self.max_early = 0.0
        self.closed = False

    def append(self, pcm):
        if self.closed:
            return
        for offset in range(0, len(pcm), self.packet_bytes):
            self._append_frame(pcm[offset : offset + self.packet_bytes])

    def _append_frame(self, pcm):
        # Only compact sustained, near-digital silence when the sender is behind.
        # Keep 600 ms at the start and the newest 120 ms before the next syllable.
        samples = array("h", pcm)
        if sys.byteorder != "little":
            samples.byteswap()
        peak = max(abs(min(samples)), abs(max(samples)))
        # Browser noise suppression leaves a low analogue floor on real microphones.
        # Test both its energy and peaks. Only sustained quiet can be compacted.
        quiet = peak <= 384 and sum(value * value for value in samples) <= len(samples) * 64**2
        self.quiet_run = self.quiet_run + len(pcm) if quiet else 0
        trim = self.quiet_run > 19200 and self.queued >= 10240
        if trim and self.quiet_tail is not None:
            tail = self.quiet_tail
            remove = max(0, len(tail) + len(pcm) - 3840)
            if self.queued + len(pcm) - remove > self.capacity:
                raise DomainError("VOICE_INPUT_BACKLOG", 429)
            del tail[:remove]
            tail.extend(pcm)
            self.quiet_elided += remove
            self.queued += len(pcm) - remove
            self.peak = max(self.peak, self.queued)
            return
        if self.queue.full() or self.queued + len(pcm) > self.capacity:
            raise DomainError("VOICE_INPUT_BACKLOG", 429)
        self.quiet_tail = bytearray(pcm) if trim else None
        self.queue.put_nowait(self.quiet_tail if trim else pcm)
        self.queued += len(pcm)
        self.peak = max(self.peak, self.queued)

    def _take(self, item):
        if item is self.quiet_tail:
            self.quiet_tail = None
        return bytes(item)

    async def forward(self, send):
        next_at = None
        previous_end = None
        while not self.closed:
            pcm = self._take(await self.queue.get())
            size = self.packet_bytes
            if self.queued >= 4 * self.packet_bytes:
                # Larger, evenly spaced frames reduce timer and transport overhead
                # during a backlog without accelerating playback on the provider.
                size *= 2
                while len(pcm) < size and not self.queue.empty():
                    pcm += self._take(self.queue.get_nowait())
            for offset in range(0, len(pcm), size):
                if next_at is not None:
                    delay = next_at - self.clock()
                    if delay > 0:
                        await self.sleep(delay)
                if self.closed:
                    return
                part = pcm[offset : offset + size]
                sent_at = self.clock()
                await send(part)
                finished_at = self.clock()
                duration = len(part) / self.bytes_per_second
                if previous_end is not None:
                    self.max_early = max(self.max_early, previous_end - finished_at)
                previous_end = finished_at + duration
                # Normal WebSocket write time belongs inside the PCM interval.
                # Adding it to every interval leaves speech seconds behind on
                # a long call. Rebase after a genuine stall and never bank it.
                next_at = max(next_at if next_at is not None else sent_at, sent_at - 0.002) + duration
                if finished_at > next_at:
                    next_at = finished_at + duration
                else:
                    # Bound jitter when a fast write follows a slower one.
                    next_at = max(next_at, finished_at + duration - 0.008)
                if not self.closed:
                    self.queued -= len(part)
                self.sent += len(part)

    def close(self):
        self.closed = True
        while not self.queue.empty():
            self.queue.get_nowait()
        self.quiet_tail = None
        self.queued = 0

    def report(self):
        return {
            "forwarded_audio_seconds": round(self.sent / self.bytes_per_second, 3),
            "peak_buffer_ms": round(1000 * self.peak / self.bytes_per_second),
            "elided_quiet_seconds": round(self.quiet_elided / self.bytes_per_second, 3),
            "maximum_early_send_ms": round(1000 * self.max_early, 2),
        }
