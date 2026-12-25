# Neon Highway

A polished arcade racing game built with Python and Pygame. All visuals and sound effects are generated in code, so there are no external game assets to download.

## Features

- Smooth 60 FPS arcade racing
- Perspective road with animated lane markers and roadside lights
- Traffic spawning with three lanes and dynamic difficulty
- Collision detection, three lives, invulnerability flashes, and screen shake
- Nitro boost, acceleration, braking, and steering
- Score, distance, level, near-miss bonuses, and persistent high score
- Main menu, pause, game-over, and restart flows
- Procedural synthesized sound effects with a mute toggle
- Fully procedural cars, road, skyline, and particle effects

## Controls

| Action | Keys |
| --- | --- |
| Steer | `A` / `D` or Left / Right |
| Accelerate | `W` or Up |
| Brake | `S` or Down |
| Nitro | Left / Right `Shift` |
| Start / Restart | `Enter` |
| Pause / Resume | `P` or `Escape` |
| Mute / Unmute | `M` |

## Run

From this directory:

```powershell
python main.py
```

If Pygame is not installed:

```powershell
python -m pip install pygame
```

The high score is saved automatically in `highscore.json` next to the game file.
