"""Forward live microphone PCM in order at its recorded sample rate."""

import asyncio
import time

from .store import DomainError


class LiveAudioInput:
    bytes_per_second = 16000 * 2
    packet_bytes = 1280  # 40 ms on the desk's mono PCM16 input.

    def __init__(self, clock=time.monotonic, sleep=asyncio.sleep):
        self.clock, self.sleep = clock, sleep
        self.queue = asyncio.Queue(maxsize=512)
        self.queued = self.peak = self.sent = 0
        self.max_early = 0.0
        self.closed = False

    def append(self, pcm):
        if self.closed:
            return
        if self.queue.full() or self.queued + len(pcm) > 6 * self.bytes_per_second:
            raise DomainError("VOICE_INPUT_BACKLOG", 429)
        self.queue.put_nowait(pcm)
        self.queued += len(pcm)
        self.peak = max(self.peak, self.queued)

    async def forward(self, send):
        next_at = None
        previous_end = None
        while not self.closed:
            pcm = await self.queue.get()
            for offset in range(0, len(pcm), self.packet_bytes):
                if next_at is not None:
                    delay = next_at - self.clock()
                    if delay > 0:
                        await self.sleep(delay)
                if self.closed:
                    return
                part = pcm[offset : offset + self.packet_bytes]
                await send(part)
                now = self.clock()
                duration = len(part) / self.bytes_per_second
                if previous_end is not None:
                    self.max_early = max(self.max_early, previous_end - now)
                previous_end = now + duration
                # Tolerate small timer jitter without banking missed send slots.
                # A slow connection cannot later drain seconds of speech at once.
                next_at = max(next_at if next_at is not None else now, now - 0.002) + duration
                if not self.closed:
                    self.queued -= len(part)
                self.sent += len(part)

    def close(self):
        self.closed = True
        while not self.queue.empty():
            self.queue.get_nowait()
        self.queued = 0

    def report(self):
        return {
            "forwarded_audio_seconds": round(self.sent / self.bytes_per_second, 3),
            "peak_buffer_ms": round(1000 * self.peak / self.bytes_per_second),
            "maximum_early_send_ms": round(1000 * self.max_early, 2),
        }
