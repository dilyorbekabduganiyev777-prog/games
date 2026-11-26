"""Main entry point for VOID DODGER, a 2D space arcade game built with Pygame."""

from __future__ import annotations

import json
import math
import os
import random
import sys
from enum import Enum, auto

import pygame

import settings
from entities import (
    Asteroid,
    EnergyCrystal,
    FloatingText,
    Particle,
    Player,
    ShockwaveRing,
    Starfield,
)
from sounds import SoundManager


class GameState(Enum):
    """High-level game screens."""

    START = auto()
    PLAYING = auto()
    GAME_OVER = auto()


def load_high_score() -> int:
    """Load persisted high score from disk, returning 0 on first run or error."""
    try:
        if os.path.exists(settings.HIGHSCORE_FILE):
            with open(settings.HIGHSCORE_FILE, "r", encoding="utf-8") as fh:
                data = json.load(fh)
            value = int(data.get("high_score", 0))
            return max(0, value)
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        pass
    return 0


def save_high_score(high_score: int) -> None:
    """Persist high score safely to disk."""
    try:
        with open(settings.HIGHSCORE_FILE, "w", encoding="utf-8") as fh:
            json.dump({"high_score": int(high_score)}, fh)
    except OSError:
        pass


class SpaceArcadeGame:
    """Coordinates game states, spawning, collisions, HUD, and rendering."""

    def __init__(self) -> None:
        pygame.mixer.pre_init(frequency=22050, size=-16, channels=1, buffer=512)
        pygame.init()

        self.screen = pygame.display.set_mode(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT)
        )
        self.world_surface = pygame.Surface(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT)
        )
        pygame.display.set_caption(settings.TITLE)
        self.clock = pygame.time.Clock()

        # Fonts (system monospace/sans with built-in Pygame fallback)
        self.font_title = pygame.font.SysFont("bahnschrift,segoeui,arial", 54, bold=True)
        self.font_heading = pygame.font.SysFont("bahnschrift,segoeui,arial", 34, bold=True)
        self.font_hud = pygame.font.SysFont("consolas,couriernew,monospace", 20, bold=True)
        self.font_hud_small = pygame.font.SysFont("consolas,couriernew,monospace", 14, bold=True)
        self.font_body = pygame.font.SysFont("segoeui,arial,sans-serif", 18)
        self.font_prompt = pygame.font.SysFont("consolas,couriernew,monospace", 22, bold=True)
        self.font_popup = pygame.font.SysFont("consolas,couriernew,monospace", 16, bold=True)

        self.sounds = SoundManager()
        self.starfield = Starfield(settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT)
        self.player = Player()

        # Demo icons for the start screen legend
        self._demo_asteroid = Asteroid(speed_bonus=0.0)
        self._demo_asteroid.radius = 15.0
        self._demo_crystal = EnergyCrystal()

        self.state = GameState.START
        self.high_score = load_high_score()
        self.new_high_score = False
        self.score = 0
        self.elapsed_time = 0.0
        self.survival_accum = 0.0
        self.crystals_collected = 0
        self.ui_time = 0.0

        self.asteroids: list[Asteroid] = []
        self.crystals: list[EnergyCrystal] = []
        self.particles: list[Particle] = []
        self.shockwaves: list[ShockwaveRing] = []
        self.floating_texts: list[FloatingText] = []

        self.asteroid_spawn_timer = 0.4
        self.crystal_spawn_timer = random.uniform(
            settings.CRYSTAL_SPAWN_INTERVAL_MIN, settings.CRYSTAL_SPAWN_INTERVAL_MAX
        )
        self.shake_timer = 0.0
        self.shake_intensity = 0.0
        self.running = True

    def start_new_run(self) -> None:
        """Reset gameplay state and begin a fresh run."""
        self.player.reset()
        self.asteroids.clear()
        self.crystals.clear()
        self.particles.clear()
        self.shockwaves.clear()
        self.floating_texts.clear()

        self.score = 0
        self.elapsed_time = 0.0
        self.survival_accum = 0.0
        self.crystals_collected = 0
        self.new_high_score = False
        self.asteroid_spawn_timer = 0.35
        self.crystal_spawn_timer = random.uniform(4.5, 8.0)
        self.shake_timer = 0.0
        self.shake_intensity = 0.0

        self.state = GameState.PLAYING
        self.sounds.play("start")

    def _trigger_shake(self, duration: float, intensity: float) -> None:
        self.shake_timer = max(self.shake_timer, duration)
        self.shake_intensity = max(self.shake_intensity, intensity)

    def _spawn_burst(
        self,
        x: float,
        y: float,
        colors: tuple[tuple[int, int, int], ...],
        count: int,
        speed_range: tuple[float, float],
        radius_range: tuple[float, float] = (2.0, 5.0),
        life_range: tuple[float, float] = (0.28, 0.72),
    ) -> None:
        for _ in range(count):
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(*speed_range)
            self.particles.append(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    radius=random.uniform(*radius_range),
                    color=random.choice(colors),
                    life=random.uniform(*life_range),
                    drag=0.94,
                )
            )

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    self.running = False
                elif event.key == pygame.K_m:
                    self.sounds.toggle_mute()
                elif self.state == GameState.START and event.key == pygame.K_SPACE:
                    self.start_new_run()
                elif self.state == GameState.GAME_OVER and event.key == pygame.K_r:
                    self.start_new_run()

    def _get_move_direction(self) -> int:
        keys = pygame.key.get_pressed()
        left = keys[pygame.K_LEFT] or keys[pygame.K_a]
        right = keys[pygame.K_RIGHT] or keys[pygame.K_d]
        return int(right) - int(left)

    def _update(self, dt: float) -> None:
        self.ui_time += dt

        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        # Update persistent visual effects across all states
        for particle in self.particles:
            particle.update(dt)
        self.particles = [p for p in self.particles if p.alive]

        for ring in self.shockwaves:
            ring.update(dt)
        self.shockwaves = [r for r in self.shockwaves if r.alive]

        for popup in self.floating_texts:
            popup.update(dt)
        self.floating_texts = [t for t in self.floating_texts if t.alive]

        if self.state == GameState.START:
            self.starfield.update(dt, horizontal_drift=0.0)
            self._demo_asteroid.angle += 1.1 * dt
            self._demo_crystal.age += dt
            return

        if self.state == GameState.GAME_OVER:
            self.starfield.update(dt * 0.45, horizontal_drift=0.0)
            for asteroid in self.asteroids:
                asteroid.update(dt * 0.45)
            self.asteroids = [a for a in self.asteroids if not a.off_screen]
            return

        # --- PLAYING STATE ---
        move_dir = self._get_move_direction()
        shield_expired = self.player.update(dt, move_dir, self.particles)
        if shield_expired:
            self.sounds.play("shield_down")

        pan_norm = (self.player.x / settings.SCREEN_WIDTH - 0.5) * 2.0
        self.starfield.update(
            dt, horizontal_drift=-self.player.vx * 0.14, pan_norm=pan_norm
        )

        # +1 score for each full second survived
        self.elapsed_time += dt
        self.survival_accum += dt
        while self.survival_accum >= 1.0:
            self.survival_accum -= 1.0
            self._add_score(1)

        # Spawn asteroids with gradually increasing speed and frequency
        self.asteroid_spawn_timer -= dt
        if self.asteroid_spawn_timer <= 0.0:
            speed_bonus = self.elapsed_time * settings.ASTEROID_SPEED_GROWTH_PER_SEC
            self.asteroids.append(Asteroid(speed_bonus=speed_bonus))
            interval = max(
                settings.ASTEROID_SPAWN_MIN,
                settings.ASTEROID_SPAWN_START
                - self.elapsed_time * settings.ASTEROID_SPAWN_DECAY_PER_SEC,
            )
            self.asteroid_spawn_timer = interval * random.uniform(0.75, 1.22)

        # Occasionally spawn glowing energy crystals
        self.crystal_spawn_timer -= dt
        if self.crystal_spawn_timer <= 0.0:
            self.crystals.append(EnergyCrystal())
            self.crystal_spawn_timer = random.uniform(
                settings.CRYSTAL_SPAWN_INTERVAL_MIN,
                settings.CRYSTAL_SPAWN_INTERVAL_MAX,
            )

        # Update falling objects
        for asteroid in self.asteroids:
            asteroid.update(dt)
        self.asteroids = [a for a in self.asteroids if not a.off_screen]

        for crystal in self.crystals:
            crystal.update(dt, self.particles)
        self.crystals = [c for c in self.crystals if not c.off_screen]

        self._check_collisions()

    def _add_score(self, points: int) -> None:
        self.score += points
        if self.score > self.high_score:
            self.high_score = self.score
            self.new_high_score = True

    def _check_collisions(self) -> None:
        px = self.player.x
        py = self.player.y + 2.0
        pr = self.player.hitbox_radius

        # Energy crystal pickups
        remaining_crystals: list[EnergyCrystal] = []
        for crystal in self.crystals:
            if crystal.collides_with(px, py, settings.PLAYER_HITBOX_RADIUS + 4.0):
                self._add_score(settings.CRYSTAL_BONUS_POINTS)
                self.crystals_collected += 1
                self.player.activate_shield(settings.SHIELD_DURATION)
                self.sounds.play("crystal")
                self._spawn_burst(
                    crystal.x,
                    crystal.y,
                    (settings.COLOR_CYAN, settings.COLOR_GREEN, settings.COLOR_WHITE),
                    count=18,
                    speed_range=(60.0, 190.0),
                    radius_range=(2.0, 4.5),
                    life_range=(0.25, 0.55),
                )
                self.shockwaves.append(
                    ShockwaveRing(crystal.x, crystal.y, 48.0, settings.COLOR_CYAN, 0.30)
                )
                self.floating_texts.append(
                    FloatingText(
                        crystal.x,
                        crystal.y - 10.0,
                        f"+{settings.CRYSTAL_BONUS_POINTS} SHIELD!",
                        settings.COLOR_CYAN,
                        self.font_popup,
                        life=1.05,
                    )
                )
            else:
                remaining_crystals.append(crystal)
        self.crystals = remaining_crystals

        # Asteroid hazards
        remaining_asteroids: list[Asteroid] = []
        for asteroid in self.asteroids:
            if asteroid.collides_with(px, py, pr):
                if self.player.has_shield:
                    # Shield shatters the asteroid harmlessly
                    self.sounds.play("deflect")
                    self._trigger_shake(0.16, 4.5)
                    self._spawn_burst(
                        asteroid.x,
                        asteroid.y,
                        (settings.COLOR_CYAN, settings.COLOR_WHITE, asteroid.rim_color),
                        count=20,
                        speed_range=(70.0, 220.0),
                        radius_range=(2.0, 5.0),
                        life_range=(0.22, 0.52),
                    )
                    self.shockwaves.append(
                        ShockwaveRing(
                            asteroid.x,
                            asteroid.y,
                            asteroid.radius + 26.0,
                            settings.COLOR_CYAN,
                            0.28,
                        )
                    )
                    self.floating_texts.append(
                        FloatingText(
                            asteroid.x,
                            asteroid.y - 8.0,
                            "SHIELD DEFLECT!",
                            settings.COLOR_WHITE,
                            self.font_popup,
                            life=0.75,
                        )
                    )
                    continue
                else:
                    # Player ship destroyed -> Game Over
                    self.player.alive = False
                    self.sounds.play("explosion")
                    self._trigger_shake(0.45, 11.0)
                    self._spawn_burst(
                        self.player.x,
                        self.player.y,
                        (
                            settings.COLOR_RED,
                            settings.COLOR_ORANGE,
                            settings.COLOR_GOLD,
                            settings.COLOR_WHITE,
                        ),
                        count=48,
                        speed_range=(45.0, 320.0),
                        radius_range=(2.5, 6.5),
                        life_range=(0.40, 1.05),
                    )
                    self.shockwaves.append(
                        ShockwaveRing(
                            self.player.x, self.player.y, 92.0, settings.COLOR_ORANGE, 0.45
                        )
                    )
                    save_high_score(self.high_score)
                    self.state = GameState.GAME_OVER
                    remaining_asteroids.append(asteroid)
                    break
            remaining_asteroids.append(asteroid)

        if self.state == GameState.PLAYING:
            self.asteroids = remaining_asteroids

    def _draw_hud(self) -> None:
        """Render the top HUD bar showing Score, High Score, and Shield status."""
        hud_height = 54
        bar = pygame.Surface((settings.SCREEN_WIDTH, hud_height), pygame.SRCALPHA)
        bar.fill(settings.COLOR_HUD_BG)
        self.screen.blit(bar, (0, 0))
        pygame.draw.line(
            self.screen,
            settings.COLOR_HUD_BORDER,
            (0, hud_height),
            (settings.SCREEN_WIDTH, hud_height),
            2,
        )

        # Score (left)
        score_surf = self.font_hud.render(f"SCORE: {self.score}", True, settings.COLOR_WHITE)
        self.screen.blit(score_surf, (20, 16))

        # High Score (center)
        hi_color = settings.COLOR_GOLD if self.new_high_score else settings.COLOR_CYAN
        hi_label = f"HIGH SCORE: {self.high_score}"
        hi_surf = self.font_hud.render(hi_label, True, hi_color)
        hi_rect = hi_surf.get_rect(center=(settings.SCREEN_WIDTH // 2 - 20, 27))
        self.screen.blit(hi_surf, hi_rect)

        # Shield Status (right)
        if self.player.has_shield:
            ratio = min(1.0, self.player.shield_timer / settings.SHIELD_DURATION)
            is_low = self.player.shield_timer < settings.SHIELD_WARNING_TIME
            shield_color = settings.COLOR_GOLD if is_low else settings.COLOR_CYAN
            status_text = f"SHIELD: {self.player.shield_timer:0.1f}s"
            status_surf = self.font_hud.render(status_text, True, shield_color)
            self.screen.blit(status_surf, (settings.SCREEN_WIDTH - 215, 8))

            bar_x = settings.SCREEN_WIDTH - 215
            bar_y = 35
            bar_w = 188
            bar_h = 8
            pygame.draw.rect(
                self.screen, (30, 41, 59), (bar_x, bar_y, bar_w, bar_h), border_radius=4
            )
            fill_w = max(4, int(bar_w * ratio))
            pygame.draw.rect(
                self.screen, shield_color, (bar_x, bar_y, fill_w, bar_h), border_radius=4
            )
        else:
            status_surf = self.font_hud.render("SHIELD: OFF", True, settings.COLOR_MUTED)
            self.screen.blit(status_surf, (settings.SCREEN_WIDTH - 195, 16))

        # Subtle mute indicator in bottom-right corner
        sfx_label = "[M] SFX: OFF" if self.sounds.muted else "[M] SFX: ON"
        if not self.sounds.enabled:
            sfx_label = "SFX: N/A"
        sfx_surf = self.font_hud_small.render(sfx_label, True, settings.COLOR_MUTED)
        self.screen.blit(
            sfx_surf,
            (settings.SCREEN_WIDTH - sfx_surf.get_width() - 14, settings.SCREEN_HEIGHT - 24),
        )

    def _draw_start_overlay(self) -> None:
        """Render the Start Screen overlay."""
        panel_w, panel_h = 560, 390
        panel_x = (settings.SCREEN_WIDTH - panel_w) // 2
        panel_y = 95

        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (10, 16, 36, 215), (0, 0, panel_w, panel_h), border_radius=16)
        pygame.draw.rect(
            panel, (*settings.COLOR_CYAN, 190), (0, 0, panel_w, panel_h), width=2, border_radius=16
        )
        self.screen.blit(panel, (panel_x, panel_y))

        title_surf = self.font_title.render("VOID DODGER", True, settings.COLOR_WHITE)
        title_rect = title_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, panel_y + 52))
        self.screen.blit(title_surf, title_rect)

        sub_surf = self.font_body.render(
            "Dodge falling asteroids and harvest energy crystals to survive!",
            True,
            settings.COLOR_MUTED,
        )
        sub_rect = sub_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, panel_y + 96))
        self.screen.blit(sub_surf, sub_rect)

        # Mini legend with live procedural entities
        legend_y1 = panel_y + 150
        legend_y2 = panel_y + 205
        icon_x = panel_x + 76

        self._demo_asteroid.x = float(icon_x)
        self._demo_asteroid.y = float(legend_y1)
        self._demo_asteroid.draw(self.screen)
        t1 = self.font_body.render(
            "Asteroids: Speed increases every second — stay clear!",
            True,
            settings.COLOR_WHITE,
        )
        self.screen.blit(t1, (icon_x + 34, legend_y1 - 12))

        self._demo_crystal.x = float(icon_x)
        self._demo_crystal.y = float(legend_y2)
        self._demo_crystal.draw(self.screen)
        t2 = self.font_body.render(
            f"Energy Crystals: +{settings.CRYSTAL_BONUS_POINTS} Score & Temporary Shield",
            True,
            settings.COLOR_CYAN,
        )
        self.screen.blit(t2, (icon_x + 34, legend_y2 - 12))

        controls_surf = self.font_body.render(
            "Controls: LEFT / RIGHT or A / D to Move   |   Survive: +1 pt/sec",
            True,
            settings.COLOR_MUTED,
        )
        controls_rect = controls_surf.get_rect(
            center=(settings.SCREEN_WIDTH // 2, panel_y + 266)
        )
        self.screen.blit(controls_surf, controls_rect)

        hi_surf = self.font_hud.render(
            f"BEST SCORE: {self.high_score}", True, settings.COLOR_GOLD
        )
        hi_rect = hi_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, panel_y + 306))
        self.screen.blit(hi_surf, hi_rect)

        # Pulsing Start Prompt
        pulse = 0.65 + 0.35 * math.sin(self.ui_time * 4.5)
        prompt_color = (
            int(settings.COLOR_CYAN[0] * pulse + 255 * (1 - pulse) * 0.4),
            int(settings.COLOR_CYAN[1] * pulse + 255 * (1 - pulse) * 0.4),
            255,
        )
        prompt_surf = self.font_prompt.render("Press SPACE to Start", True, prompt_color)
        prompt_rect = prompt_surf.get_rect(
            center=(settings.SCREEN_WIDTH // 2, panel_y + 350)
        )
        self.screen.blit(prompt_surf, prompt_rect)

    def _draw_game_over_overlay(self) -> None:
        """Render the Game Over modal overlay with final score and restart option."""
        dim = pygame.Surface((settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT), pygame.SRCALPHA)
        dim.fill((5, 8, 18, 145))
        self.screen.blit(dim, (0, 0))

        panel_w, panel_h = 460, 320
        panel_x = (settings.SCREEN_WIDTH - panel_w) // 2
        panel_y = (settings.SCREEN_HEIGHT - panel_h) // 2 + 12

        panel = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        pygame.draw.rect(panel, (12, 18, 38, 232), (0, 0, panel_w, panel_h), border_radius=16)
        pygame.draw.rect(
            panel, (*settings.COLOR_RED, 210), (0, 0, panel_w, panel_h), width=2, border_radius=16
        )
        self.screen.blit(panel, (panel_x, panel_y))

        over_surf = self.font_heading.render("GAME OVER", True, settings.COLOR_RED)
        over_rect = over_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, panel_y + 46))
        self.screen.blit(over_surf, over_rect)

        if self.new_high_score and self.score > 0:
            badge = self.font_hud_small.render(">> NEW HIGH SCORE! <<", True, settings.COLOR_GOLD)
            badge_rect = badge.get_rect(center=(settings.SCREEN_WIDTH // 2, panel_y + 82))
            self.screen.blit(badge, badge_rect)

        final_surf = self.font_heading.render(
            f"FINAL SCORE: {self.score}", True, settings.COLOR_WHITE
        )
        final_rect = final_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, panel_y + 126))
        self.screen.blit(final_surf, final_rect)

        best_surf = self.font_hud.render(
            f"HIGH SCORE: {self.high_score}", True, settings.COLOR_GOLD
        )
        best_rect = best_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, panel_y + 172))
        self.screen.blit(best_surf, best_rect)

        stats_surf = self.font_body.render(
            f"Survived: {int(self.elapsed_time)}s   |   Crystals: {self.crystals_collected}",
            True,
            settings.COLOR_MUTED,
        )
        stats_rect = stats_surf.get_rect(center=(settings.SCREEN_WIDTH // 2, panel_y + 214))
        self.screen.blit(stats_surf, stats_rect)

        pulse = 0.65 + 0.35 * math.sin(self.ui_time * 4.8)
        restart_color = (
            int(settings.COLOR_GREEN[0] * pulse + 220 * (1 - pulse)),
            int(settings.COLOR_GREEN[1] * pulse + 255 * (1 - pulse)),
            int(settings.COLOR_GREEN[2] * pulse + 220 * (1 - pulse)),
        )
        restart_surf = self.font_prompt.render("Press R to Restart", True, restart_color)
        restart_rect = restart_surf.get_rect(
            center=(settings.SCREEN_WIDTH // 2, panel_y + 268)
        )
        self.screen.blit(restart_surf, restart_rect)

    def _render(self) -> None:
        self.world_surface.fill(settings.COLOR_BG)
        self.starfield.draw(self.world_surface)

        for ring in self.shockwaves:
            ring.draw(self.world_surface)
        for particle in self.particles:
            particle.draw(self.world_surface)
        for crystal in self.crystals:
            crystal.draw(self.world_surface)
        for asteroid in self.asteroids:
            asteroid.draw(self.world_surface)

        if self.state == GameState.START:
            bob = math.sin(self.ui_time * 3.0) * 5.0
            self.player.draw(self.world_surface, bob_offset=bob)
        else:
            self.player.draw(self.world_surface)

        for popup in self.floating_texts:
            popup.draw(self.world_surface)

        # Apply screen shake when blitting world to display
        shake_x = 0
        shake_y = 0
        if self.shake_timer > 0.0:
            mag = int(self.shake_intensity * min(1.0, self.shake_timer * 4.0))
            if mag > 0:
                shake_x = random.randint(-mag, mag)
                shake_y = random.randint(-mag, mag)

        self.screen.fill(settings.COLOR_BG)
        self.screen.blit(self.world_surface, (shake_x, shake_y))

        self._draw_hud()

        if self.state == GameState.START:
            self._draw_start_overlay()
        elif self.state == GameState.GAME_OVER:
            self._draw_game_over_overlay()

        pygame.display.flip()

    def run(self) -> None:
        """Execute the main frame-rate-independent game loop."""
        while self.running:
            dt = min(0.05, self.clock.tick(settings.FPS) / 1000.0)
            self._handle_events()
            self._update(dt)
            self._render()

        save_high_score(self.high_score)
        pygame.quit()


def main() -> None:
    """Launch the space arcade game."""
    game = SpaceArcadeGame()
    game.run()


if __name__ == "__main__":
    main()
