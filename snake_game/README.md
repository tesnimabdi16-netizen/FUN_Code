# Snakebite 🍏

A retro-modern Snake game built with plain HTML, CSS, and JavaScript. No frameworks, no build step, no dependencies.

Eat the green apples to grow. Touch a rotten one and it's game over.

## Features

- Classic grid-based snake on an HTML canvas
- Healthy green apple: +1 score, grows the snake by exactly one segment
- Rotten apple: ends the game instantly (it relocates after every green apple)
- Speed rises with your score, capped so it stays playable
- Start, Pause/Resume, Restart, and Game Over screens
- Best score saved in `localStorage`
- Keyboard, touch swipe, and responsive layout
- Neon arcade look with glow, scanlines, and a subtle grid

## Controls

| Action | Keys |
| -------- | --------- |
| Move | Arrow keys or W A S D |
| Pause / Resume | Space |
| Mobile | Swipe on the board |

## How to run

1. Download or clone this repository.
2. Open `index.html` in any modern browser (double-click it), or use the VS Code **Live Server** extension.

## Project structure

```
snakebite/
├── index.html   # page structure and game screens
├── style.css    # design tokens, layout, animations
├── script.js    # game logic, rendering, input
└── README.md
```

## How it works

The snake is an array of `{x, y}` cells with the head first. Every tick the head moves one cell, and the tail is removed unless an apple was eaten, which is how growth works. A `requestAnimationFrame` loop draws every frame and triggers a move whenever enough time has passed.

## Future improvements

- Sound effects and a mute toggle
- Particle burst when eating an apple
- Difficulty modes (speed, number of rotten apples)[working on it]
- Wrap-around walls mode  [done] 
- On-screen D-pad for mobile
- Local top-5 leaderboard

## License

MIT
