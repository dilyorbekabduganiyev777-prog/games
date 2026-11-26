"""Game entities, procedural vector graphics, and visual effects."""

from __future__ import annotations

import math
import os
import random
from typing import Sequence

import pygame

import settings


def _rotate_points(
    points: Sequence[tuple[float, float]],
    cx: float,
    cy: float,
    angle: float,
    scale_x: float = 1.0,
) -> list[tuple[float, float]]:
    """Rotate and optionally horizontally foreshorten local 2D points around (cx, cy)."""
    cos_a = math.cos(angle)
    sin_a = math.sin(angle)
    result: list[tuple[float, float]] = []
    for px, py in points:
        sx = px * scale_x
        rx = sx * cos_a - py * sin_a + cx
        ry = sx * sin_a + py * cos_a + cy
        result.append((rx, ry))
    return result


class Starfield:
    """Space backdrop image paired with a multi-layered parallax starfield."""

    _BG_PAN_MARGIN = 16

    def __init__(self, width: int, height: int) -> None:
        self.width = width
        self.height = height
        self.stars: list[list[object]] = []
        self._bg_offset_x = 0.0
        self._bg_image = self._load_background_image(width, height, self._BG_PAN_MARGIN)
        self._nebula_surface = (
            None if self._bg_image is not None else self._build_nebula_surface(width, height)
        )

        for depth_idx, (count, speed_min, speed_max, size_range, base_color) in enumerate(
            settings.STAR_LAYERS
        ):
            depth_factor = (depth_idx + 1) / len(settings.STAR_LAYERS)
            for _ in range(count):
                x = random.uniform(0, width)
                y = random.uniform(0, height)
                speed = random.uniform(speed_min, speed_max)
                size = random.randint(size_range[0], size_range[1])
                phase = random.uniform(0, math.tau)
                twinkle_rate = random.uniform(1.5, 4.2)
                self.stars.append(
                    [x, y, speed, size, base_color, phase, twinkle_rate, depth_factor]
                )

    @staticmethod
    def _load_background_image(
        width: int, height: int, pan_margin: int
    ) -> pygame.Surface | None:
        """Load and smoothly scale the space background image if available."""
        path = settings.BACKGROUND_IMAGE_FILE
        if not os.path.exists(path):
            return None
        try:
            loaded = pygame.image.load(path)
            if pygame.display.get_surface() is not None:
                loaded = loaded.convert()
            return pygame.transform.smoothscale(
                loaded, (width + pan_margin * 2, height)
            )
        except (pygame.error, OSError):
            return None

    @staticmethod
    def _build_nebula_surface(width: int, height: int) -> pygame.Surface:
        """Pre-render subtle deep-space nebula clouds as fallback."""
        surf = pygame.Surface((width, height), pygame.SRCALPHA)
        blobs = (
            (int(width * 0.22), int(height * 0.28), 210, (30, 58, 138, 22)),
            (int(width * 0.78), int(height * 0.65), 250, (14, 116, 144, 18)),
            (int(width * 0.50), int(height * 0.15), 180, (88, 28, 135, 16)),
        )
        for bx, by, radius, rgba in blobs:
            for step in range(4, 0, -1):
                r = int(radius * (step / 4))
                alpha = max(3, rgba[3] // step)
                pygame.draw.circle(surf, (*rgba[:3], alpha), (bx, by), r)
        return surf

    def update(
        self, dt: float, horizontal_drift: float = 0.0, pan_norm: float = 0.0
    ) -> None:
        """Advance all star layers vertically with horizontal parallax drift and pan."""
        clamped_pan = max(-1.0, min(1.0, pan_norm))
        target_offset = -clamped_pan * self._BG_PAN_MARGIN
        self._bg_offset_x += (target_offset - self._bg_offset_x) * min(1.0, dt * 6.0)

        for star in self.stars:
            depth = float(star[7])
            star[0] = (float(star[0]) + horizontal_drift * depth * dt) % self.width
            star[1] = float(star[1]) + float(star[2]) * dt
            star[5] = float(star[5]) + float(star[6]) * dt
            if float(star[1]) > self.height + 4:
                star[1] = -4.0
                star[0] = random.uniform(0, self.width)

    def draw(self, surface: pygame.Surface) -> None:
        """Render space background image (or fallback nebula) and parallax stars."""
        if self._bg_image is not None:
            draw_x = int(-self._BG_PAN_MARGIN + self._bg_offset_x)
            surface.blit(self._bg_image, (draw_x, 0))
        elif self._nebula_surface is not None:
            surface.blit(self._nebula_surface, (0, 0))
        for star in self.stars:
            x = int(float(star[0]))
            y = int(float(star[1]))
            size = int(star[3])
            base_r, base_g, base_b = star[4]  # type: ignore[misc]
            phase = float(star[5])
            brightness = 0.72 + 0.28 * math.sin(phase)
            color = (
                min(255, int(base_r * brightness)),
                min(255, int(base_g * brightness)),
                min(255, int(base_b * brightness)),
            )
            if size <= 1:
                surface.fill(color, (x, y, 2, 2))
            else:
                pygame.draw.circle(surface, color, (x, y), size)


class Particle:
    """Short-lived glowing spark or debris particle."""

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        radius: float,
        color: tuple[int, int, int],
        life: float,
        drag: float = 0.96,
    ) -> None:
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.radius = radius
        self.color = color
        self.life = life
        self.max_life = max(0.01, life)
        self.drag = drag

    @property
    def alive(self) -> bool:
        return self.life > 0.0

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        damping = self.drag ** (dt * 60.0)
        self.vx *= damping
        self.vy *= damping
        self.life -= dt

    def draw(self, surface: pygame.Surface) -> None:
        if self.life <= 0:
            return
        ratio = max(0.0, self.life / self.max_life)
        r = max(1, int(self.radius * ratio))
        alpha = int(255 * ratio)
        # Use small SRCALPHA surface for smooth fade without harsh clipping
        size = r * 2 + 2
        glow = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(glow, (*self.color, alpha), (r + 1, r + 1), r)
        surface.blit(glow, (int(self.x - r - 1), int(self.y - r - 1)))


class ShockwaveRing:
    """Expanding circular pulse ring for pickups, shield hits, and explosions."""

    def __init__(
        self,
        x: float,
        y: float,
        max_radius: float,
        color: tuple[int, int, int],
        life: float = 0.35,
    ) -> None:
        self.x = x
        self.y = y
        self.max_radius = max_radius
        self.color = color
        self.life = life
        self.max_life = max(0.01, life)

    @property
    def alive(self) -> bool:
        return self.life > 0.0

    def update(self, dt: float) -> None:
        self.life -= dt

    def draw(self, surface: pygame.Surface) -> None:
        if self.life <= 0:
            return
        progress = 1.0 - (self.life / self.max_life)
        radius = max(4, int(self.max_radius * progress))
        alpha = int(210 * (1.0 - progress))
        ring_surf = pygame.Surface((radius * 2 + 6, radius * 2 + 6), pygame.SRCALPHA)
        center = (radius + 3, radius + 3)
        pygame.draw.circle(ring_surf, (*self.color, alpha), center, radius, width=3)
        surface.blit(ring_surf, (int(self.x - center[0]), int(self.y - center[1])))


class FloatingText:
    """Floating arcade score or status popup."""

    def __init__(
        self,
        x: float,
        y: float,
        text: str,
        color: tuple[int, int, int],
        font: pygame.font.Font,
        life: float = 1.0,
    ) -> None:
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.font = font
        self.life = life
        self.max_life = max(0.01, life)

    @property
    def alive(self) -> bool:
        return self.life > 0.0

    def update(self, dt: float) -> None:
        self.y -= 44.0 * dt
        self.life -= dt

    def draw(self, surface: pygame.Surface) -> None:
        if self.life <= 0:
            return
        alpha = int(255 * min(1.0, (self.life / self.max_life) * 1.4))
        rendered = self.font.render(self.text, True, self.color)
        rendered.set_alpha(alpha)
        rect = rendered.get_rect(center=(int(self.x), int(self.y)))
        surface.blit(rendered, rect)


class Player:
    """Player-controlled starfighter with banking tilt, thrusters, and energy shield."""

    _WING_LOCAL = (
        (0, -18),
        (22, 16),
        (8, 12),
        (0, 20),
        (-8, 12),
        (-22, 16),
    )
    _FUSELAGE_LOCAL = (
        (0, -24),
        (9, 4),
        (5, 18),
        (-5, 18),
        (-9, 4),
    )
    _COCKPIT_LOCAL = (
        (0, -13),
        (4, -2),
        (0, 5),
        (-4, -2),
    )

    def __init__(self) -> None:
        self.x = settings.SCREEN_WIDTH / 2.0
        self.y = float(
            settings.SCREEN_HEIGHT - settings.PLAYER_BOTTOM_MARGIN - settings.PLAYER_HEIGHT // 2
        )
        self.vx = 0.0
        self.tilt = 0.0
        self.shield_timer = 0.0
        self.alive = True
        self._anim_time = 0.0
        self._thruster_accum = 0.0

    @property
    def has_shield(self) -> bool:
        return self.shield_timer > 0.0

    @property
    def hitbox_radius(self) -> float:
        if self.has_shield:
            return settings.PLAYER_HITBOX_RADIUS + 14.0
        return settings.PLAYER_HITBOX_RADIUS

    def activate_shield(self, duration: float = settings.SHIELD_DURATION) -> None:
        """Activate or extend the protective energy shield."""
        self.shield_timer = min(
            settings.SHIELD_MAX_DURATION,
            max(self.shield_timer + duration * 0.65, duration),
        )

    def reset(self) -> None:
        self.x = settings.SCREEN_WIDTH / 2.0
        self.vx = 0.0
        self.tilt = 0.0
        self.shield_timer = 0.0
        self.alive = True
        self._thruster_accum = 0.0

    def update(
        self,
        dt: float,
        move_dir: int,
        particles: list[Particle],
    ) -> bool:
        """Update ship position, tilt, thrusters, and shield. Returns True if shield just expired."""
        self._anim_time += dt
        was_shielded = self.has_shield

        target_vx = move_dir * settings.PLAYER_SPEED
        blend = min(1.0, dt * 16.0)
        self.vx += (target_vx - self.vx) * blend
        self.x += self.vx * dt

        min_x = settings.PLAYER_WIDTH / 2.0 + 12.0
        max_x = settings.SCREEN_WIDTH - settings.PLAYER_WIDTH / 2.0 - 12.0
        if self.x < min_x:
            self.x = min_x
            self.vx = 0.0
        elif self.x > max_x:
            self.x = max_x
            self.vx = 0.0

        # Smooth banking tilt proportional to horizontal velocity
        target_tilt = (self.vx / settings.PLAYER_SPEED) * 0.22
        self.tilt += (target_tilt - self.tilt) * min(1.0, dt * 14.0)

        # Spawn subtle thruster exhaust sparks
        self._thruster_accum += dt
        while self._thruster_accum >= 0.025:
            self._thruster_accum -= 0.025
            flame_color = random.choice(
                (settings.COLOR_CYAN, settings.COLOR_ORANGE, settings.COLOR_GOLD)
            )
            particles.append(
                Particle(
                    x=self.x + random.uniform(-4.0, 4.0),
                    y=self.y + 20.0,
                    vx=random.uniform(-22.0, 22.0) - self.vx * 0.12,
                    vy=random.uniform(95.0, 165.0),
                    radius=random.uniform(2.0, 3.8),
                    color=flame_color,
                    life=random.uniform(0.16, 0.28),
                    drag=0.92,
                )
            )

        if self.shield_timer > 0.0:
            self.shield_timer = max(0.0, self.shield_timer - dt)

        return was_shielded and not self.has_shield

    def draw(self, surface: pygame.Surface, bob_offset: float = 0.0) -> None:
        """Draw the geometric starship and active energy shield."""
        if not self.alive:
            return

        cy = self.y + bob_offset
        bank_scale = 1.0 - abs(self.tilt) * 0.55

        # Animated engine thruster flame
        flicker = 10.0 + 6.0 * math.sin(self._anim_time * 42.0) + random.uniform(-2.0, 2.5)
        outer_flame = _rotate_points(
            ((-6, 17), (0, 17 + flicker + 5), (6, 17)),
            self.x,
            cy,
            self.tilt,
            scale_x=bank_scale,
        )
        inner_flame = _rotate_points(
            ((-3, 17), (0, 17 + flicker), (3, 17)),
            self.x,
            cy,
            self.tilt,
            scale_x=bank_scale,
        )
        pygame.draw.polygon(surface, settings.COLOR_ORANGE, outer_flame)
        pygame.draw.polygon(surface, settings.COLOR_GOLD, inner_flame)

        # Swept wings
        wings = _rotate_points(
            self._WING_LOCAL, self.x, cy, self.tilt, scale_x=bank_scale
        )
        pygame.draw.polygon(surface, settings.COLOR_SHIP_WING, wings)
        pygame.draw.polygon(surface, settings.COLOR_SHIP_ACCENT, wings, width=2)

        # Wingtip energy stripes
        for side in (-1, 1):
            tip = _rotate_points(
                ((side * 16, 8), (side * 22, 16)),
                self.x,
                cy,
                self.tilt,
                scale_x=bank_scale,
            )
            pygame.draw.line(surface, settings.COLOR_CYAN, tip[0], tip[1], 3)

        # Central fuselage
        fuselage = _rotate_points(
            self._FUSELAGE_LOCAL, self.x, cy, self.tilt, scale_x=bank_scale
        )
        pygame.draw.polygon(surface, settings.COLOR_SHIP_BODY, fuselage)
        pygame.draw.polygon(surface, settings.COLOR_WHITE, fuselage, width=1)

        # Glowing cockpit canopy
        cockpit = _rotate_points(
            self._COCKPIT_LOCAL, self.x, cy, self.tilt, scale_x=bank_scale
        )
        pygame.draw.polygon(surface, settings.COLOR_SHIP_COCKPIT, cockpit)

        # Protective energy shield aura
        if self.has_shield:
            self._draw_shield(surface, self.x, cy)

    def _draw_shield(self, surface: pygame.Surface, cx: float, cy: float) -> None:
        """Draw pulsing hexagonal/circular protective shield dome."""
        if (
            self.shield_timer < settings.SHIELD_WARNING_TIME
            and int(self._anim_time * 12) % 2 == 1
        ):
            # Flicker during final warning window
            return

        pulse = 31.0 + 2.5 * math.sin(self._anim_time * 8.0)
        radius = int(pulse)
        shield_surf = pygame.Surface((radius * 2 + 12, radius * 2 + 12), pygame.SRCALPHA)
        center = (radius + 6, radius + 6)

        pygame.draw.circle(shield_surf, (*settings.COLOR_CYAN, 38), center, radius)
        pygame.draw.circle(
            shield_surf, (*settings.COLOR_CYAN, 195), center, radius, width=2
        )

        # Rotating energy ring nodes
        hex_pts: list[tuple[float, float]] = []
        for i in range(6):
            angle = self._anim_time * 2.2 + i * (math.tau / 6.0)
            hx = center[0] + math.cos(angle) * (radius - 4)
            hy = center[1] + math.sin(angle) * (radius - 4)
            hex_pts.append((hx, hy))
        pygame.draw.polygon(shield_surf, (*settings.COLOR_WHITE, 110), hex_pts, width=1)

        surface.blit(shield_surf, (int(cx - center[0]), int(cy - center[1])))


class Asteroid:
    """Procedural jagged asteroid falling from the top of the screen."""

    _PALETTES = (
        ((100, 116, 139), (71, 85, 105), (148, 163, 184)),  # Slate rock
        ((120, 105, 96), (87, 74, 67), (168, 152, 140)),   # Warm silicate
        ((96, 107, 132), (65, 74, 96), (140, 156, 188)),   # Iron ore
    )

    def __init__(self, speed_bonus: float) -> None:
        self.radius = float(
            random.randint(settings.ASTEROID_RADIUS_MIN, settings.ASTEROID_RADIUS_MAX)
        )
        self.x = random.uniform(
            self.radius + 12.0, settings.SCREEN_WIDTH - self.radius - 12.0
        )
        self.y = -self.radius - random.uniform(10.0, 45.0)

        # Larger asteroids fall slightly slower; speed scales up cleanly over time
        size_factor = 1.15 - 0.30 * (
            (self.radius - settings.ASTEROID_RADIUS_MIN)
            / max(1, settings.ASTEROID_RADIUS_MAX - settings.ASTEROID_RADIUS_MIN)
        )
        base_speed = random.uniform(
            settings.ASTEROID_BASE_SPEED_MIN, settings.ASTEROID_BASE_SPEED_MAX
        )
        self.vy = min(
            settings.ASTEROID_MAX_SPEED_CAP,
            (base_speed + speed_bonus) * size_factor,
        )
        self.vx = random.uniform(-26.0, 26.0)
        self.angle = random.uniform(0.0, math.tau)
        self.rot_speed = random.uniform(-2.6, 2.6)
        self.hitbox_radius = self.radius * 0.84

        palette = random.choice(self._PALETTES)
        self.fill_color, self.shadow_color, self.rim_color = palette

        # Generate jagged rocky silhouette and craters
        num_vertices = random.randint(9, 12)
        self._local_poly: list[tuple[float, float]] = []
        self._inner_poly: list[tuple[float, float]] = []
        for i in range(num_vertices):
            theta = (i / num_vertices) * math.tau + random.uniform(-0.14, 0.14)
            r = self.radius * random.uniform(0.75, 1.04)
            self._local_poly.append((math.cos(theta) * r, math.sin(theta) * r))
            self._inner_poly.append((math.cos(theta) * r * 0.56, math.sin(theta) * r * 0.56))

        self._craters: list[tuple[float, float, float]] = []
        for _ in range(random.randint(2, 3)):
            ca = random.uniform(0.0, math.tau)
            cd = random.uniform(0.15, 0.52) * self.radius
            cr = max(2.5, self.radius * random.uniform(0.13, 0.22))
            self._craters.append((math.cos(ca) * cd, math.sin(ca) * cd, cr))

    @property
    def off_screen(self) -> bool:
        return self.y - self.radius > settings.SCREEN_HEIGHT + 24

    def update(self, dt: float) -> None:
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.angle += self.rot_speed * dt

        # Gently bounce off side edges so asteroids stay in play area
        if self.x - self.radius < 4:
            self.x = self.radius + 4
            self.vx = abs(self.vx)
        elif self.x + self.radius > settings.SCREEN_WIDTH - 4:
            self.x = settings.SCREEN_WIDTH - self.radius - 4
            self.vx = -abs(self.vx)

    def collides_with(self, cx: float, cy: float, cr: float) -> bool:
        dx = self.x - cx
        dy = self.y - cy
        limit = self.hitbox_radius + cr
        return (dx * dx + dy * dy) <= (limit * limit)

    def draw(self, surface: pygame.Surface) -> None:
        outer = _rotate_points(self._local_poly, self.x, self.y, self.angle)
        inner = _rotate_points(self._inner_poly, self.x, self.y, self.angle)

        pygame.draw.polygon(surface, self.fill_color, outer)
        pygame.draw.polygon(surface, self.shadow_color, inner)
        pygame.draw.polygon(surface, self.rim_color, outer, width=2)

        cos_a = math.cos(self.angle)
        sin_a = math.sin(self.angle)
        for lx, ly, cr in self._craters:
            cx = int(lx * cos_a - ly * sin_a + self.x)
            cy = int(lx * sin_a + ly * cos_a + self.y)
            pygame.draw.circle(surface, self.shadow_color, (cx, cy), int(cr))


class EnergyCrystal:
    """Glowing energy crystal that grants bonus points and activates a shield."""

    _OUTER_GEM = (
        (0, -16),
        (11, -3),
        (7, 13),
        (0, 17),
        (-7, 13),
        (-11, -3),
    )
    _INNER_CORE = (
        (0, -9),
        (5, -1),
        (0, 10),
        (-5, -1),
    )

    def __init__(self) -> None:
        self.radius = settings.CRYSTAL_RADIUS
        self.base_x = random.uniform(42.0, settings.SCREEN_WIDTH - 42.0)
        self.x = self.base_x
        self.y = -28.0
        self.vy = random.uniform(settings.CRYSTAL_SPEED_MIN, settings.CRYSTAL_SPEED_MAX)
        self.age = random.uniform(0.0, 2.0)
        self.sway_phase = random.uniform(0.0, math.tau)
        self._sparkle_accum = 0.0

    @property
    def off_screen(self) -> bool:
        return self.y - self.radius > settings.SCREEN_HEIGHT + 24

    def update(self, dt: float, particles: list[Particle]) -> None:
        self.age += dt
        self.y += self.vy * dt
        self.x = self.base_x + math.sin(self.age * 2.8 + self.sway_phase) * 20.0
        self.x = max(24.0, min(settings.SCREEN_WIDTH - 24.0, self.x))

        self._sparkle_accum += dt
        if self._sparkle_accum >= 0.09:
            self._sparkle_accum = 0.0
            particles.append(
                Particle(
                    x=self.x + random.uniform(-6.0, 6.0),
                    y=self.y - 6.0,
                    vx=random.uniform(-16.0, 16.0),
                    vy=random.uniform(-35.0, -10.0),
                    radius=random.uniform(1.8, 3.0),
                    color=random.choice((settings.COLOR_CYAN, settings.COLOR_GREEN)),
                    life=random.uniform(0.25, 0.42),
                    drag=0.95,
                )
            )

    def collides_with(self, cx: float, cy: float, cr: float) -> bool:
        dx = self.x - cx
        dy = self.y - cy
        limit = self.radius + cr + 4.0
        return (dx * dx + dy * dy) <= (limit * limit)

    def draw(self, surface: pygame.Surface) -> None:
        pulse = 1.0 + 0.14 * math.sin(self.age * 6.5)
        halo_radius = int(23 * pulse)
        halo = pygame.Surface((halo_radius * 2 + 4, halo_radius * 2 + 4), pygame.SRCALPHA)
        center = (halo_radius + 2, halo_radius + 2)
        pygame.draw.circle(halo, (*settings.COLOR_CYAN, 48), center, halo_radius)
        pygame.draw.circle(halo, (*settings.COLOR_GREEN, 70), center, int(halo_radius * 0.65))
        surface.blit(halo, (int(self.x - center[0]), int(self.y - center[1])))

        tilt = 0.16 * math.sin(self.age * 3.4)
        outer = _rotate_points(self._OUTER_GEM, self.x, self.y, tilt)
        inner = _rotate_points(self._INNER_CORE, self.x, self.y, tilt)

        pygame.draw.polygon(surface, settings.COLOR_CYAN, outer)
        pygame.draw.polygon(surface, settings.COLOR_WHITE, outer, width=2)
        pygame.draw.polygon(surface, settings.COLOR_WHITE, inner)
