'use strict';

/* =========================================================
   Snakebite: game logic
   Sections: config > DOM > state > setup > game rules >
             spawning > rendering > input > start-up
   ========================================================= */

/* ---------- Config ---------- */
const GRID_SIZE = 20;               // board is 20 x 20 cells
const START_LENGTH = 3;
const SPEEDUP_PER_POINT = 3;        // ms faster per point
const ROTTEN_SAFE_DISTANCE = 3;     // rotten apples never spawn this close to the head
const STORAGE_KEY = 'snakebite-best-score';

const DIRECTIONS = {
  up:    { x: 0,  y: -1 },
  down:  { x: 0,  y: 1 },
  left:  { x: -1, y: 0 },
  right: { x: 1,  y: 0 },
};
const OPPOSITE = { up: 'down', down: 'up', left: 'right', right: 'left' };
const KEY_TO_DIRECTION = {
  arrowup: 'up', w: 'up',
  arrowdown: 'down', s: 'down',
  arrowleft: 'left', a: 'left',
  arrowright: 'right', d: 'right',
};

const colors = {};                  // filled from the active theme's CSS variables
const SPEEDS = {                    // base = starting delay, min = fastest allowed (ms per move)
  slow:   { base: 200, min: 110 },
  normal: { base: 150, min: 70 },
  fast:   { base: 110, min: 50 },
};
const SETTINGS_KEY = 'snakebite-settings';

/* ---------- DOM ---------- */
const canvas = document.getElementById('board');
const ctx = canvas.getContext('2d');
const boardWrap = document.getElementById('board-wrap');
const scoreEl = document.getElementById('score');
const bestEl = document.getElementById('best');
const finalScoreEl = document.getElementById('final-score');
const reasonEl = document.getElementById('reason');
const newBestEl = document.getElementById('new-best');
const pauseBtn = document.getElementById('pause-btn');
const settingsBtn = document.getElementById('settings-btn');
const settingsDialog = document.getElementById('settings');

/* ---------- State ---------- */
let gameState = 'start';            // 'start' | 'playing' | 'paused' | 'gameover'
let snake = [];                     // array of {x, y}; snake[0] is the head
let direction = 'right';            // direction used for the last move
let inputQueue = [];                // buffered turns (max 2) so quick taps aren't lost
let score = 0;
let bestScore = loadBestScore();
let greenApple = null;
let rottenApple = null;
let lastTick = 0;
let cell = 0;                       // cell size in canvas pixels
let settings = { theme: 'arcade', speed: 'normal', walls: 'solid', grid: 'on', ...loadSettings() };

function loadSettings() {
  try { return JSON.parse(localStorage.getItem(SETTINGS_KEY)) || {}; }
  catch { return {}; }
}

function readThemeColors() {        // canvas can't use CSS directly, so copy the theme's values
  const css = getComputedStyle(document.documentElement);
  const get = (name) => css.getPropertyValue(name).trim();
  colors.background = get('--c-board');
  colors.grid = get('--c-grid');
  colors.snake = get('--c-snake');
  colors.snakeHead = get('--c-snake-head');
  colors.apple = get('--c-apple');
  colors.rotten = get('--c-rotten');
}

function applySettings() {
  document.documentElement.dataset.theme = settings.theme;
  readThemeColors();
  document.querySelectorAll('.seg button').forEach((button) => {
    const isActive = settings[button.parentElement.dataset.setting] === button.dataset.value;
    button.classList.toggle('active', isActive);
    button.setAttribute('aria-pressed', isActive);
  });
  try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings)); } catch { /* ignore */ }
}

/* ---------- Small helpers ---------- */
const sameCell = (a, b) => a !== null && b !== null && a.x === b.x && a.y === b.y;
const cellKey = (c) => `${c.x},${c.y}`;
const randomItem = (list) => list[Math.floor(Math.random() * list.length)];

function loadBestScore() {
  try { return Number(localStorage.getItem(STORAGE_KEY)) || 0; }
  catch { return 0; }               // storage can be blocked (private mode)
}

function saveBestScore() {
  try { localStorage.setItem(STORAGE_KEY, String(bestScore)); } catch { /* ignore */ }
}

function getTickDelay() {
  const preset = SPEEDS[settings.speed];
  return Math.max(preset.min, preset.base - score * SPEEDUP_PER_POINT);
}

/* ---------- Game state control ---------- */
function setGameState(next) {
  gameState = next;
  boardWrap.dataset.state = next;   // CSS shows the right screen from this
  pauseBtn.disabled = next !== 'playing' && next !== 'paused';
  pauseBtn.textContent = next === 'paused' ? 'Resume' : 'Pause';
}

function resetGame() {
  const mid = Math.floor(GRID_SIZE / 2);
  snake = [];
  for (let i = 0; i < START_LENGTH; i++) snake.push({ x: mid - i, y: mid });
  direction = 'right';
  inputQueue = [];
  score = 0;
  greenApple = null;
  rottenApple = null;
  spawnGreenApple();
  spawnRottenApple();
  updateScoreDisplay();
}

function startGame() {              // also used by Restart
  resetGame();
  setGameState('playing');
  lastTick = performance.now();
}

function togglePause() {
  if (gameState === 'playing') {
    setGameState('paused');
  } else if (gameState === 'paused') {
    setGameState('playing');
    lastTick = performance.now();   // avoids an instant jump after a long pause
  }
}

function endGame(reason) {
  const isNewBest = score > bestScore;
  if (isNewBest) {
    bestScore = score;
    saveBestScore();
  }
  finalScoreEl.textContent = score;
  reasonEl.textContent = reason;
  newBestEl.hidden = !isNewBest;
  updateScoreDisplay();
  setGameState('gameover');
  boardWrap.classList.add('shake');
}

function updateScoreDisplay() {
  scoreEl.textContent = score;
  bestEl.textContent = bestScore;
  scoreEl.classList.remove('pop');
  void scoreEl.offsetWidth;         // restarts the CSS animation
  scoreEl.classList.add('pop');
}

/* ---------- Game rules ---------- */
function queueDirection(next) {
  const last = inputQueue.length ? inputQueue[inputQueue.length - 1] : direction;
  if (next === last || next === OPPOSITE[last]) return;   // ignores repeats and 180° turns
  if (inputQueue.length < 2) inputQueue.push(next);
}

function step() {                   // one move of the snake
  if (inputQueue.length) direction = inputQueue.shift();
  const d = DIRECTIONS[direction];
  const head = { x: snake[0].x + d.x, y: snake[0].y + d.y };

  if (settings.walls === 'wrap') {
    head.x = (head.x + GRID_SIZE) % GRID_SIZE;
    head.y = (head.y + GRID_SIZE) % GRID_SIZE;
  } else if (head.x < 0 || head.y < 0 || head.x >= GRID_SIZE || head.y >= GRID_SIZE) {
    return endGame('You hit the wall.');
  }
  if (sameCell(head, rottenApple)) {
    return endGame('That apple was rotten!');
  }

  const ateGreen = sameCell(head, greenApple);
  // If the snake isn't growing, its tail cell is about to be free, so moving into it is legal.
  const solidBody = ateGreen ? snake : snake.slice(0, -1);
  if (solidBody.some((segment) => sameCell(segment, head))) {
    return endGame('You bit yourself.');
  }

  snake.unshift(head);              // add the new head...
  if (!ateGreen) {
    snake.pop();                    // ...and drop the tail, unless we ate (that's the +1 growth)
    return;
  }

  score++;
  updateScoreDisplay();
  greenApple = null;
  rottenApple = null;               // the rotten apple moves each time, so it can't be camped
  spawnGreenApple();
  if (!greenApple) return endGame('You filled the whole board. You win!');
  spawnRottenApple();
}

/* ---------- Spawning ---------- */
function getFreeCells() {
  const taken = new Set(snake.map(cellKey));
  if (greenApple) taken.add(cellKey(greenApple));
  if (rottenApple) taken.add(cellKey(rottenApple));
  const free = [];
  for (let y = 0; y < GRID_SIZE; y++) {
    for (let x = 0; x < GRID_SIZE; x++) {
      if (!taken.has(`${x},${y}`)) free.push({ x, y });
    }
  }
  return free;
}

function spawnGreenApple() {
  const free = getFreeCells();
  greenApple = free.length ? randomItem(free) : null;
}

function spawnRottenApple() {
  const free = getFreeCells();
  if (!free.length) return;
  const head = snake[0];
  const farAway = free.filter(
    (c) => Math.abs(c.x - head.x) + Math.abs(c.y - head.y) > ROTTEN_SAFE_DISTANCE
  );
  rottenApple = randomItem(farAway.length ? farAway : free);
}

/* ---------- Rendering ---------- */
function resizeCanvas() {
  const dpr = window.devicePixelRatio || 1;
  const size = Math.floor(canvas.clientWidth * dpr);
  canvas.width = size;
  canvas.height = size;
  cell = size / GRID_SIZE;
}

function draw(time) {
  ctx.fillStyle = colors.background;
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  drawGrid();
  if (greenApple) drawGreenApple(greenApple, time);
  if (rottenApple) drawRottenApple(rottenApple, time);
  drawSnake();
}

function drawGrid() {
  if (settings.grid !== 'on') return;
  ctx.strokeStyle = colors.grid;
  ctx.lineWidth = 1;
  ctx.beginPath();
  for (let i = 1; i < GRID_SIZE; i++) {
    ctx.moveTo(i * cell, 0); ctx.lineTo(i * cell, canvas.height);
    ctx.moveTo(0, i * cell); ctx.lineTo(canvas.width, i * cell);
  }
  ctx.stroke();
}

function drawSnake() {
  ctx.save();
  ctx.shadowColor = colors.snake;
  ctx.shadowBlur = cell * 0.5;
  for (let i = snake.length - 1; i >= 0; i--) {   // tail first so the head is on top
    const seg = snake[i];
    const pad = cell * (i === 0 ? 0.06 : 0.1);
    ctx.globalAlpha = 1 - (i / snake.length) * 0.45;   // tail fades slightly
    ctx.fillStyle = i === 0 ? colors.snakeHead : colors.snake;
    ctx.beginPath();
    ctx.roundRect(seg.x * cell + pad, seg.y * cell + pad, cell - pad * 2, cell - pad * 2, cell * 0.28);
    ctx.fill();
  }
  ctx.restore();
  drawEyes();
}

function drawEyes() {
  const head = snake[0];
  const d = DIRECTIONS[direction];
  const cx = (head.x + 0.5) * cell;
  const cy = (head.y + 0.5) * cell;
  ctx.fillStyle = '#06210f';
  for (const side of [-1, 1]) {
    const ex = cx + d.x * cell * 0.15 + -d.y * side * cell * 0.2;
    const ey = cy + d.y * cell * 0.15 + d.x * side * cell * 0.2;
    ctx.beginPath();
    ctx.arc(ex, ey, cell * 0.09, 0, Math.PI * 2);
    ctx.fill();
  }
}

function drawGreenApple(a, time) {
  const cx = (a.x + 0.5) * cell;
  const cy = (a.y + 0.56) * cell;
  const r = cell * 0.34 * (1 + 0.05 * Math.sin(time / 220));   // gentle pulse

  ctx.save();
  ctx.shadowColor = colors.apple;
  ctx.shadowBlur = cell * 0.7;
  ctx.fillStyle = colors.apple;
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.restore();

  ctx.fillStyle = 'rgba(255,255,255,0.55)';                      // shine
  ctx.beginPath();
  ctx.arc(cx - r * 0.38, cy - r * 0.38, r * 0.2, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = '#8a5a2b';                                   // stem
  ctx.lineWidth = cell * 0.07;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(cx, cy - r * 0.9);
  ctx.lineTo(cx + cell * 0.04, cy - r * 1.4);
  ctx.stroke();

  ctx.fillStyle = '#17c964';                                     // leaf
  ctx.beginPath();
  ctx.ellipse(cx + cell * 0.15, cy - r * 1.25, cell * 0.12, cell * 0.06, -0.5, 0, Math.PI * 2);
  ctx.fill();
}

function drawRottenApple(a, time) {
  const r = cell * 0.34;
  ctx.save();
  ctx.translate((a.x + 0.5) * cell, (a.y + 0.56) * cell);
  ctx.rotate(Math.sin(time / 300) * 0.07);                       // sickly wobble

  ctx.shadowColor = colors.rotten;
  ctx.shadowBlur = cell * 0.6;
  ctx.fillStyle = colors.rotten;
  ctx.beginPath();
  ctx.arc(0, 0, r, 0, Math.PI * 2);
  ctx.fill();
  ctx.shadowBlur = 0;

  ctx.fillStyle = '#2b0a3d';                                     // dark rot spots
  for (const [sx, sy, sr] of [[-0.12, 0.08, 0.09], [0.14, -0.04, 0.07], [0.03, 0.18, 0.06]]) {
    ctx.beginPath();
    ctx.arc(sx * cell, sy * cell, sr * cell, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.fillStyle = '#9bbf2a';                                     // mold patch
  ctx.beginPath();
  ctx.arc(-0.1 * cell, -0.14 * cell, 0.06 * cell, 0, Math.PI * 2);
  ctx.fill();

  ctx.strokeStyle = '#4a3320';                                   // crooked stem
  ctx.lineWidth = cell * 0.07;
  ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(0, -r * 0.9);
  ctx.quadraticCurveTo(-cell * 0.08, -r * 1.2, cell * 0.06, -r * 1.45);
  ctx.stroke();
  ctx.restore();
}

/* ---------- Main loop ---------- */
function loop(time) {
  if (gameState === 'playing' && time - lastTick >= getTickDelay()) {
    lastTick = time;
    step();
  }
  draw(time);
  requestAnimationFrame(loop);
}

/* ---------- Input ---------- */
document.addEventListener('keydown', (event) => {
  if (settingsDialog.open) return;   // let the settings menu use the keyboard normally
  const key = event.key.toLowerCase();

  if (key === ' ') {
    event.preventDefault();         // stops page scroll AND stops Space "clicking" a focused button
    if (!event.repeat) togglePause();
    return;
  }

  const dir = KEY_TO_DIRECTION[key];
  if (dir) {
    event.preventDefault();         // stops arrow keys scrolling the page
    if (gameState === 'playing') queueDirection(dir);
  }
});

document.addEventListener('keyup', (event) => {
  if (event.key === ' ' && !settingsDialog.open) event.preventDefault();   // some browsers fire the button click on keyup
});

// Buttons: one handler, each button names its action in data-action
const actions = { start: startGame, restart: startGame, pause: togglePause, resume: togglePause };
document.querySelectorAll('[data-action]').forEach((button) => {
  button.addEventListener('click', () => {
    actions[button.dataset.action]();
    button.blur();                  // so keyboard play never fights a focused button
  });
});

// Settings: open pauses the game; each option button updates one setting
settingsBtn.addEventListener('click', () => {
  if (gameState === 'playing') togglePause();
  settingsDialog.showModal();
  settingsBtn.blur();
});
document.querySelectorAll('.seg button').forEach((button) => {
  button.addEventListener('click', () => {
    settings[button.parentElement.dataset.setting] = button.dataset.value;
    applySettings();
  });
});

// Touch: swipe on the board to steer
let touchStart = null;
canvas.addEventListener('touchstart', (e) => {
  const t = e.changedTouches[0];
  touchStart = { x: t.clientX, y: t.clientY };
}, { passive: true });

canvas.addEventListener('touchend', (e) => {
  if (!touchStart || gameState !== 'playing') return;
  const t = e.changedTouches[0];
  const dx = t.clientX - touchStart.x;
  const dy = t.clientY - touchStart.y;
  touchStart = null;
  if (Math.max(Math.abs(dx), Math.abs(dy)) < 24) return;   // ignore taps
  if (Math.abs(dx) > Math.abs(dy)) queueDirection(dx > 0 ? 'right' : 'left');
  else queueDirection(dy > 0 ? 'down' : 'up');
});

// Auto-pause if the tab is hidden
document.addEventListener('visibilitychange', () => {
  if (document.hidden && gameState === 'playing') togglePause();
});

boardWrap.addEventListener('animationend', () => boardWrap.classList.remove('shake'));
window.addEventListener('resize', resizeCanvas);

/* ---------- Start-up ---------- */
applySettings();
resetGame();                        // so a snake is visible behind the start screen
setGameState('start');
resizeCanvas();
requestAnimationFrame(loop);
