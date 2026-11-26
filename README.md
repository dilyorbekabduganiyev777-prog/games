# VOID DODGER — 2D Space Arcade Game

A fast-paced 2D space arcade game built with Python and Pygame featuring a deep-space backdrop with a 3-layer parallax starfield, procedural vector graphics, escalating asteroid waves, energy crystal shields, and procedurally synthesized retro sound effects.

## Project Structure

- `game.py` — Main entry point, game loop, state management (`START`, `PLAYING`, `GAME_OVER`), HUD, and overlays.
- `entities.py` — Procedural vector entities (`Player`, `Asteroid`, `EnergyCrystal`), `Starfield`, and particle/shockwave effects.
- `sounds.py` — Procedural 16-bit retro sound synthesizer via `pygame.mixer`.
- `settings.py` — Window, color palette, and gameplay tuning constants.
- `assets/space_bg.jpg` — Cosmic space background artwork (with automatic procedural nebula fallback).
- `requirements.txt` — Python dependencies (`pygame`).

## How to Run

```bash
pip install -r requirements.txt
python game.py
```

## Controls & Rules

- **Move Left / Right**: `Arrow Left` / `Arrow Right` or `A` / `D`
- **Start Game**: `SPACE`
- **Restart After Game Over**: `R`
- **Toggle Sound Effects**: `M`
- **Quit**: `ESC`

### Scoring & Power-ups
- **Survival**: `+1` point for every second survived.
- **Energy Crystals**: `+10` bonus points and activates a temporary protective shield that deflects incoming asteroids.
