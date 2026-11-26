"""Procedural retro arcade sound synthesis without external audio assets."""

from __future__ import annotations

import array
import math
import random
from typing import Callable

import pygame


class SoundManager:
    """Generates and plays procedural 8-bit/arcade sound effects safely."""

    def __init__(self) -> None:
        self.enabled = False
        self.muted = False
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._init_mixer_and_sounds()

    def _init_mixer_and_sounds(self) -> None:
        """Initialize pygame mixer and synthesize all sound effects."""
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            mixer_info = pygame.mixer.get_init()
            if not mixer_info:
                return
            sample_rate, fmt, channels = mixer_info
            if fmt != -16:
                pygame.mixer.quit()
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
                mixer_info = pygame.mixer.get_init()
                if not mixer_info:
                    return
                sample_rate, _, channels = mixer_info

            self._sounds["start"] = self._synthesize(
                duration=0.28,
                sample_rate=sample_rate,
                channels=channels,
                volume=0.35,
                generator=self._wave_start,
            )
            self._sounds["crystal"] = self._synthesize(
                duration=0.26,
                sample_rate=sample_rate,
                channels=channels,
                volume=0.38,
                generator=self._wave_crystal,
            )
            self._sounds["deflect"] = self._synthesize(
                duration=0.18,
                sample_rate=sample_rate,
                channels=channels,
                volume=0.38,
                generator=self._wave_deflect,
            )
            self._sounds["shield_down"] = self._synthesize(
                duration=0.24,
                sample_rate=sample_rate,
                channels=channels,
                volume=0.30,
                generator=self._wave_shield_down,
            )
            self._sounds["explosion"] = self._synthesize(
                duration=0.52,
                sample_rate=sample_rate,
                channels=channels,
                volume=0.45,
                generator=self._wave_explosion,
            )
            self.enabled = True
        except pygame.error:
            # Skip audio gracefully on systems without an active audio device.
            self.enabled = False

    def _synthesize(
        self,
        duration: float,
        sample_rate: int,
        channels: int,
        volume: float,
        generator: Callable[[float, float], float],
    ) -> pygame.mixer.Sound:
        """Build a pygame Sound from a normalized [-1.0, 1.0] waveform function."""
        total_frames = max(1, int(sample_rate * duration))
        max_amp = int(32767 * max(0.0, min(1.0, volume)))
        buf = array.array("h")

        for i in range(total_frames):
            t = i / sample_rate
            raw = max(-1.0, min(1.0, generator(t, duration)))
            sample = int(raw * max_amp)
            for _ in range(channels):
                buf.append(sample)

        sound = pygame.mixer.Sound(buffer=buf)
        return sound

    @staticmethod
    def _envelope(t: float, duration: float, attack: float = 0.01) -> float:
        """Simple attack/release amplitude envelope."""
        if t < attack and attack > 0:
            return t / attack
        progress = max(0.0, (t - attack) / max(1e-5, duration - attack))
        return max(0.0, 1.0 - progress)

    @classmethod
    def _wave_start(cls, t: float, duration: float) -> float:
        notes = (523.25, 659.25, 783.99, 1046.50)  # C5, E5, G5, C6
        idx = min(len(notes) - 1, int((t / duration) * len(notes)))
        freq = notes[idx]
        square = 1.0 if math.sin(2.0 * math.pi * freq * t) >= 0 else -1.0
        tone = 0.65 * square + 0.35 * math.sin(2.0 * math.pi * freq * t)
        return tone * cls._envelope(t, duration, attack=0.008)

    @classmethod
    def _wave_crystal(cls, t: float, duration: float) -> float:
        progress = t / duration
        freq = 740.0 + 740.0 * (progress ** 0.7)
        fundamental = math.sin(2.0 * math.pi * freq * t)
        shimmer = math.sin(2.0 * math.pi * (freq * 1.5) * t)
        return (0.65 * fundamental + 0.35 * shimmer) * cls._envelope(t, duration)

    @classmethod
    def _wave_deflect(cls, t: float, duration: float) -> float:
        progress = t / duration
        freq = 920.0 - 580.0 * progress
        phase = 2.0 * math.pi * freq * t
        tri = 2.0 / math.pi * math.asin(math.sin(phase))
        square = 1.0 if math.sin(phase * 0.5) >= 0 else -1.0
        return (0.6 * tri + 0.4 * square) * cls._envelope(t, duration, attack=0.005)

    @classmethod
    def _wave_shield_down(cls, t: float, duration: float) -> float:
        progress = t / duration
        freq = 440.0 * (1.0 - 0.62 * progress)
        tone = math.sin(2.0 * math.pi * freq * t)
        return tone * cls._envelope(t, duration, attack=0.01)

    @classmethod
    def _wave_explosion(cls, t: float, duration: float) -> float:
        progress = t / duration
        decay = (1.0 - progress) ** 1.7
        # Deterministic stepped noise blended with dropping sub-bass rumble.
        rng_state = int(t * 9500)
        noise = math.sin(rng_state * 12.9898) * 43758.5453
        noise = 2.0 * (noise - math.floor(noise)) - 1.0
        rumble_freq = 140.0 * (1.0 - 0.75 * progress)
        rumble = math.sin(2.0 * math.pi * rumble_freq * t)
        # Mild bit-crush feel using random jitter for extra crunch.
        crunch = 0.72 * noise + 0.28 * rumble + 0.08 * random.uniform(-1.0, 1.0)
        return max(-1.0, min(1.0, crunch)) * decay

    def play(self, name: str) -> None:
        """Play a named sound effect if audio is available and unmuted."""
        if not self.enabled or self.muted:
            return
        sound = self._sounds.get(name)
        if sound is not None:
            try:
                sound.play()
            except pygame.error:
                pass

    def toggle_mute(self) -> bool:
        """Toggle mute state and return the new mute status."""
        self.muted = not self.muted
        return self.muted
