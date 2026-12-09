"""
Bubble Pop Adventure
====================
An intermediate-level Bubble Shooter game built with Python's standard library
(Tkinter for 60 FPS canvas graphics + wave/winsound for synthesized audio).

Learning Goals Covered in This Code:
------------------------------------
1. Hexagonal Grid Math     : Staggered even/odd row coordinates & 6-neighbor lookup.
2. Graph Algorithms (BFS)  : Flood-fill for 3+ color matching & floating cluster drops.
3. Physics & Raycasting    : Sub-stepped projectile movement, wall bounces, and aim preview.
4. Game Loop & Delta Time  : Frame-rate-independent animations at ~60 FPS using `after()`.
5. Procedural Audio (DSP)  : Generating WAV sound effects mathematically with sine waves.
6. Particle & Juice Effects: Screen shake, pop sparkles, floating score text, and gravity.

Controls:
---------
- Mouse Move        : Aim cannon
- Left Click / Up/W : Shoot bubble
- Right Click/Space : Swap current & next bubble
- Left/Right (A/D)  : Fine-tune aim with keyboard
- P                 : Pause / Resume
- M                 : Mute / Unmute sound effects
- R                 : Restart game
"""

import atexit
from collections import deque
import math
import os
import random
import struct
import tempfile
import time
import tkinter as tk
import wave

# Try importing Windows sound module; gracefully degrade on macOS/Linux.
try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    HAS_WINSOUND = False


# =============================================================================
# 1. GAME CONSTANTS & CONFIGURATION
# =============================================================================

WINDOW_TITLE = "Bubble Pop Adventure"
CANVAS_WIDTH = 740
CANVAS_HEIGHT = 660

# Playfield boundaries (left side of the canvas; right side is the HUD panel).
LEFT_WALL = 20
RIGHT_WALL = 460
PLAYFIELD_WIDTH = RIGHT_WALL - LEFT_WALL  # 440 px
TOP_MARGIN = 26
DANGER_LINE_Y = 532  # Game Over if any bubble drops below this line!

# Cannon position at the bottom center of the playfield.
CANNON_X = (LEFT_WALL + RIGHT_WALL) / 2  # 240.0
CANNON_Y = 594.0

# Hexagonal bubble geometry:
# Notice that in tight hex packing, vertical distance between rows is sqrt(3) * R.
# With R = 20, diameter = 40, and sqrt(3) * 20 ≈ 34.64 -> we use ROW_HEIGHT = 35.
BUBBLE_RADIUS = 20
COL_WIDTH = BUBBLE_RADIUS * 2       # 40 px horizontal spacing
ROW_HEIGHT = 35                     # 35 px vertical spacing
EVEN_ROW_COLS = 11                  # 11 * 40 = 440 px (fits exactly inside walls)
ODD_ROW_COLS = 10                   # Staggered right by half a bubble (20 px)
MAX_GRID_ROWS = 15

# Projectile physics
SHOT_SPEED = 780.0                  # Pixels per second
PHYSICS_SUBSTEPS = 4                # Sub-steps per frame prevent "tunneling" through bubbles
MIN_AIM_ANGLE = -math.pi + 0.18     # ~170 degrees (up-left limit)
MAX_AIM_ANGLE = -0.18               # ~10 degrees (up-right limit)

# Visual palette (Deep midnight arcade theme)
BG_COLOR = "#0B1026"
PLAYFIELD_BG = "#101736"
HUD_BG = "#141D42"
BORDER_COLOR = "#2E3F7F"
TEXT_PRIMARY = "#F4F7FF"
TEXT_MUTED = "#94A3D8"
ACCENT_GOLD = "#FFD166"
ACCENT_CYAN = "#06D6A0"
DANGER_COLOR = "#FF4D6D"

# Bubble color definitions:
# Each color has a main fill, a darker rim for depth, and a bright highlight for gloss.
BUBBLE_PALETTE = {
    "red":    {"fill": "#FF4757", "rim": "#B32433", "glow": "#FF8591", "name": "Ruby"},
    "blue":   {"fill": "#2E86DE", "rim": "#185494", "glow": "#74B9FF", "name": "Ocean"},
    "green":  {"fill": "#2ED573", "rim": "#1B8A49", "glow": "#7BED9F", "name": "Emerald"},
    "yellow": {"fill": "#FFA502", "rim": "#B86E00", "glow": "#FFD37A", "name": "Solar"},
    "purple": {"fill": "#9B59B6", "rim": "#5F2E75", "glow": "#D291EC", "name": "Cosmic"},
    "cyan":   {"fill": "#00D2D3", "rim": "#008B8C", "glow": "#7EFFF5", "name": "Neon"},
    "pink":   {"fill": "#FF6B81", "rim": "#B5384B", "glow": "#FFB3BF", "name": "Sakura"},
}
ALL_COLOR_KEYS = list(BUBBLE_PALETTE.keys())

# Level progression configurations:
# Difficulty scales via more colors, deeper starting rows, patterned gaps, and faster ceiling drops.
LEVEL_CONFIGS = [
    {"name": "Sunny Meadow",   "colors": 4, "rows": 4, "drop_every": 8, "pattern": "solid"},
    {"name": "Coral Reef",     "colors": 5, "rows": 5, "drop_every": 7, "pattern": "waves"},
    {"name": "Neon Arcade",    "colors": 5, "rows": 6, "drop_every": 6, "pattern": "checker_gaps"},
    {"name": "Volcano Core",   "colors": 6, "rows": 6, "drop_every": 6, "pattern": "chevron"},
    {"name": "Cosmic Nebula",  "colors": 6, "rows": 7, "drop_every": 5, "pattern": "pillars"},
    {"name": "Grandmaster",    "colors": 7, "rows": 7, "drop_every": 5, "pattern": "diamond"},
]


# =============================================================================
# 2. PROCEDURAL SOUND SYNTHESIZER (PURE PYTHON!)
# =============================================================================

class SoundEngine:
    """
    Synthesizes arcade sound effects directly into temporary WAV files using
    Python's built-in `wave`, `struct`, and `math` modules.

    Why do this instead of loading external .mp3/.wav assets?
    - Zero external dependencies or missing asset files.
    - Great way to learn how digital audio works (sample rate, frequency sweeps,
      amplitude envelopes, and waveforms).
    """

    SAMPLE_RATE = 22050  # 22.05 kHz is crisp enough for retro/arcade SFX and fast to build.

    def __init__(self):
        self.muted = False
        self.temp_dir = tempfile.mkdtemp(prefix="bubble_pop_sfx_")
        self.sound_files = {}

        if HAS_WINSOUND:
            self._build_all_sounds()
            # Ensure temp files are cleaned up when Python exits.
            atexit.register(self.cleanup)

    def _write_wav(self, name, samples):
        """Convert normalized float samples (-1.0 to 1.0) into a 16-bit mono WAV file."""
        path = os.path.join(self.temp_dir, f"{name}.wav")
        # Clamp and scale floats to signed 16-bit integer range [-32767, 32767].
        int_samples = [
            max(-32767, min(32767, int(sample * 32767)))
            for sample in samples
        ]
        raw_bytes = struct.pack(f"<{len(int_samples)}h", *int_samples)

        with wave.open(path, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)  # 2 bytes = 16-bit audio
            wf.setframerate(self.SAMPLE_RATE)
            wf.writeframes(raw_bytes)

        self.sound_files[name] = path

    def _synth_sweep(self, duration, start_freq, end_freq, volume=0.35, wave_type="sine"):
        """Generate a frequency sweep with an exponential fade-out envelope."""
        total_samples = int(self.SAMPLE_RATE * duration)
        samples = []
        phase = 0.0

        for i in range(total_samples):
            t = i / total_samples
            # Linearly interpolate frequency over time (e.g., rising "bloop" or falling "thud").
            freq = start_freq + (end_freq - start_freq) * t
            phase += (2.0 * math.pi * freq) / self.SAMPLE_RATE

            # Smooth attack (first 5%) + exponential decay envelope prevents clicking noises.
            attack = min(1.0, t / 0.05) if t < 0.05 else 1.0
            decay = (1.0 - t) ** 1.8
            env = attack * decay * volume

            if wave_type == "sine":
                val = math.sin(phase)
            elif wave_type == "triangle":
                val = (2.0 / math.pi) * math.asin(math.sin(phase))
            else:  # Soft clipped square for retro crunch
                val = 0.7 if math.sin(phase) >= 0 else -0.7

            samples.append(val * env)
        return samples

    def _synth_notes(self, notes, note_duration=0.09, volume=0.32):
        """Chain musical frequencies together (great for combo chimes & fanfares)."""
        samples = []
        for freq in notes:
            samples.extend(
                self._synth_sweep(note_duration, freq, freq * 1.01, volume=volume, wave_type="triangle")
            )
        return samples

    def _synth_explosion(self, duration=0.28, volume=0.45):
        """Combine low bass rumble with decaying pseudo-noise for Bomb bubbles."""
        total_samples = int(self.SAMPLE_RATE * duration)
        samples = []
        phase = 0.0
        rng = random.Random(42)

        for i in range(total_samples):
            t = i / total_samples
            freq = 140.0 * (1.0 - 0.75 * t)
            phase += (2.0 * math.pi * freq) / self.SAMPLE_RATE
            bass = math.sin(phase)
            noise = rng.uniform(-1.0, 1.0)
            env = ((1.0 - t) ** 2.0) * volume
            samples.append((0.6 * bass + 0.4 * noise) * env)
        return samples

    def _build_all_sounds(self):
        """Pre-generate all sound effects once at startup so playback is instant."""
        self._write_wav("shoot", self._synth_sweep(0.09, 280, 620, volume=0.28))
        self._write_wav("bounce", self._synth_sweep(0.05, 520, 420, volume=0.22, wave_type="triangle"))
        self._write_wav("stick", self._synth_sweep(0.06, 210, 140, volume=0.24))
        self._write_wav("swap", self._synth_sweep(0.06, 440, 580, volume=0.20))

        # Three pitched pop variations so higher combos sound progressively brighter!
        self._write_wav("pop_1", self._synth_sweep(0.11, 360, 880, volume=0.35))
        self._write_wav("pop_2", self._synth_sweep(0.12, 460, 1080, volume=0.36))
        self._write_wav("pop_3", self._synth_notes([523.25, 659.25, 783.99, 1046.5], 0.065, 0.34))

        self._write_wav("bomb", self._synth_explosion(0.32, volume=0.45))
        self._write_wav("drop", self._synth_sweep(0.16, 180, 110, volume=0.30, wave_type="square"))
        self._write_wav("level_up", self._synth_notes([523.25, 659.25, 783.99, 1046.5, 1318.5], 0.09, 0.35))
        self._write_wav("game_over", self._synth_notes([392.0, 349.23, 311.13, 261.63], 0.14, 0.35))

    def play(self, name):
        """Play a synthesized sound asynchronously without freezing the game loop."""
        if self.muted or not HAS_WINSOUND:
            return
        path = self.sound_files.get(name)
        if path and os.path.exists(path):
            try:
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            except RuntimeError:
                pass  # Ignore audio device busy errors gracefully

    def cleanup(self):
        """Delete temporary WAV files on exit."""
        if HAS_WINSOUND:
            try:
                winsound.PlaySound(None, winsound.SND_PURGE)
            except RuntimeError:
                pass
        for path in self.sound_files.values():
            try:
                if os.path.exists(path):
                    os.remove(path)
            except OSError:
                pass
        try:
            if os.path.isdir(self.temp_dir):
                os.rmdir(self.temp_dir)
        except OSError:
            pass


# =============================================================================
# 3. VISUAL EFFECT ENTITIES (PARTICLES, FLOATING TEXT, FALLING BUBBLES)
# =============================================================================

class Particle:
    """A tiny glowing spark spawned when bubbles pop or explode."""

    def __init__(self, x, y, vx, vy, color, radius=4.0, life=0.45):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.color = color
        self.radius = radius
        self.life = life
        self.max_life = life

    def update(self, dt):
        """Move particle with gravity and air drag; return False when expired."""
        self.life -= dt
        if self.life <= 0:
            return False
        self.vy += 320.0 * dt  # Gentle downward gravity
        self.vx *= (1.0 - 1.8 * dt)
        self.x += self.vx * dt
        self.y += self.vy * dt
        return True

    def draw(self, canvas, ox, oy):
        ratio = max(0.0, self.life / self.max_life)
        r = max(1.0, self.radius * ratio)
        canvas.create_oval(
            self.x - r + ox, self.y - r + oy,
            self.x + r + ox, self.y + r + oy,
            fill=self.color, outline=""
        )


class Shockwave:
    """Expanding ring effect for bombs, rainbow bursts, and big combos."""

    def __init__(self, x, y, color, max_radius=85.0, life=0.32):
        self.x = x
        self.y = y
        self.color = color
        self.max_radius = max_radius
        self.life = life
        self.max_life = life

    def update(self, dt):
        self.life -= dt
        return self.life > 0

    def draw(self, canvas, ox, oy):
        progress = 1.0 - (self.life / self.max_life)
        radius = 12.0 + self.max_radius * progress
        width = max(1, int(5 * (1.0 - progress)))
        canvas.create_oval(
            self.x - radius + ox, self.y - radius + oy,
            self.x + radius + ox, self.y + radius + oy,
            outline=self.color, width=width
        )


class FloatingText:
    """Rising arcade callout text such as '+300' or 'COMBO x4!'."""

    def __init__(self, x, y, text, color=ACCENT_GOLD, size=14, life=0.95):
        self.x = x
        self.y = y
        self.text = text
        self.color = color
        self.size = size
        self.life = life
        self.max_life = life

    def update(self, dt):
        self.life -= dt
        self.y -= 44.0 * dt  # Float smoothly upward
        return self.life > 0

    def draw(self, canvas, ox, oy):
        # Drop shadow makes text pop clearly over colorful bubbles.
        canvas.create_text(
            self.x + 1 + ox, self.y + 1 + oy,
            text=self.text, fill="#050814",
            font=("Segoe UI", self.size, "bold")
        )
        canvas.create_text(
            self.x + ox, self.y + oy,
            text=self.text, fill=self.color,
            font=("Segoe UI", self.size, "bold")
        )


class FallingBubble:
    """
    A disconnected bubble that drops off the board with gravity before popping!
    This happens when you cut off the support connecting a cluster to the ceiling.
    """

    def __init__(self, x, y, color_key):
        self.x = x
        self.y = y
        self.color_key = color_key
        self.vx = random.uniform(-75.0, 75.0)
        self.vy = random.uniform(-90.0, -20.0)  # Slight upward hop before falling

    def update(self, dt):
        self.vy += 820.0 * dt  # Strong arcade gravity
        self.x += self.vx * dt
        self.y += self.vy * dt
        # Bounce gently off side walls while falling.
        if self.x - BUBBLE_RADIUS < LEFT_WALL:
            self.x = LEFT_WALL + BUBBLE_RADIUS
            self.vx = abs(self.vx) * 0.7
        elif self.x + BUBBLE_RADIUS > RIGHT_WALL:
            self.x = RIGHT_WALL - BUBBLE_RADIUS
            self.vx = -abs(self.vx) * 0.7
        return self.y < DANGER_LINE_Y + 45


# =============================================================================
# 4. HEXAGONAL BUBBLE GRID & GRAPH ALGORITHMS
# =============================================================================

class BubbleGrid:
    """
    Manages the staggered hexagonal grid of bubbles, collision snapping,
    BFS 3-in-a-row matching, and floating-cluster detection.
    """

    def __init__(self):
        self.cells = {}          # Dict mapping (row, col) -> color_key (e.g., "red")
        self.ceiling_y = TOP_MARGIN
        self.active_colors = ALL_COLOR_KEYS[:4]

    @staticmethod
    def cols_in_row(row):
        """Even rows hold 11 bubbles; odd rows are shifted right and hold 10."""
        return EVEN_ROW_COLS if row % 2 == 0 else ODD_ROW_COLS

    def is_valid_cell(self, row, col):
        return 0 <= row < MAX_GRID_ROWS and 0 <= col < self.cols_in_row(row)

    def grid_to_pixel(self, row, col):
        """
        Convert (row, col) grid indices into canvas (x, y) center coordinates.
        Odd rows are offset horizontally by BUBBLE_RADIUS (half a column width).
        """
        x_offset = BUBBLE_RADIUS if (row % 2 == 1) else 0
        cx = LEFT_WALL + BUBBLE_RADIUS + x_offset + col * COL_WIDTH
        cy = self.ceiling_y + BUBBLE_RADIUS + row * ROW_HEIGHT
        return cx, cy

    def get_neighbors(self, row, col):
        """
        Return all valid adjacent (row, col) coordinates in the 6-way hex grid.
        Because odd rows shift right by +0.5 column, their upper/lower neighbor
        column offsets differ from even rows!
        """
        if row % 2 == 0:
            deltas = [
                (0, -1), (0, 1),    # Left, Right
                (-1, -1), (-1, 0),  # Top-Left, Top-Right
                (1, -1), (1, 0),    # Bottom-Left, Bottom-Right
            ]
        else:
            deltas = [
                (0, -1), (0, 1),    # Left, Right
                (-1, 0), (-1, 1),   # Top-Left, Top-Right
                (1, 0), (1, 1),     # Bottom-Left, Bottom-Right
            ]

        neighbors = []
        for dr, dc in deltas:
            nr, nc = row + dr, col + dc
            if self.is_valid_cell(nr, nc):
                neighbors.append((nr, nc))
        return neighbors

    def load_level(self, level_num):
        """Populate the grid according to the level's difficulty configuration."""
        self.cells.clear()
        self.ceiling_y = TOP_MARGIN

        # Cycle through level configs; beyond Level 6, keep scaling difficulty!
        cfg_index = min(level_num - 1, len(LEVEL_CONFIGS) - 1)
        cfg = LEVEL_CONFIGS[cfg_index]
        num_colors = min(len(ALL_COLOR_KEYS), cfg["colors"] + max(0, (level_num - 6) // 2))
        num_rows = min(9, cfg["rows"] + max(0, (level_num - 6) // 2))
        pattern = cfg["pattern"]
        self.active_colors = ALL_COLOR_KEYS[:num_colors]

        for r in range(num_rows):
            cols = self.cols_in_row(r)
            for c in range(cols):
                place = True
                if pattern == "waves":
                    place = not (r >= 2 and (r + c) % 5 == 0)
                elif pattern == "checker_gaps":
                    place = not (r >= 2 and c in (2, 7) and r % 2 == 0)
                elif pattern == "chevron":
                    mid = cols // 2
                    place = not (r >= 2 and abs(c - mid) == (r - 1) % 4)
                elif pattern == "pillars":
                    place = not (r >= 1 and c in (3, 7))
                elif pattern == "diamond":
                    mid = cols // 2
                    place = not (r >= 2 and abs(c - mid) + abs(r - 4) == 2)

                if place:
                    # Slight clustering bias makes early boards feel fair & tactical.
                    if r > 0 and random.random() < 0.35:
                        neighbor_colors = [
                            self.cells[n] for n in self.get_neighbors(r, c)
                            if n in self.cells
                        ]
                        if neighbor_colors:
                            self.cells[(r, c)] = random.choice(neighbor_colors)
                            continue
                    self.cells[(r, c)] = random.choice(self.active_colors)

        # Remove any accidentally detached bubbles created by gap patterns.
        self.find_floating_bubbles(remove=True)

    def available_colors(self):
        """Return only colors still present on the board so the player never gets impossible shots."""
        present = {color for color in self.cells.values() if color in BUBBLE_PALETTE}
        return sorted(present) if present else list(self.active_colors)

    def collides_with_grid(self, x, y):
        """Check if a moving bubble at (x, y) touches the ceiling or any placed bubble."""
        if y - BUBBLE_RADIUS <= self.ceiling_y:
            return True

        hit_dist_sq = (BUBBLE_RADIUS * 2 - 2) ** 2
        for (r, c) in self.cells:
            gx, gy = self.grid_to_pixel(r, c)
            dx = x - gx
            dy = y - gy
            if dx * dx + dy * dy <= hit_dist_sq:
                return True
        return False

    def snap_to_nearest_cell(self, x, y):
        """
        Find the closest empty hex cell to (x, y) that is anchored to either
        row 0 or at least one occupied neighbor bubble.
        """
        approx_row = max(0, min(MAX_GRID_ROWS - 1, int(round((y - self.ceiling_y - BUBBLE_RADIUS) / ROW_HEIGHT))))
        candidates = []

        for r in range(max(0, approx_row - 2), min(MAX_GRID_ROWS, approx_row + 3)):
            for c in range(self.cols_in_row(r)):
                if (r, c) in self.cells:
                    continue
                # Must connect to ceiling or an existing bubble so it never spawns mid-air.
                has_support = (r == 0) or any(n in self.cells for n in self.get_neighbors(r, c))
                if not has_support:
                    continue
                gx, gy = self.grid_to_pixel(r, c)
                dist_sq = (x - gx) ** 2 + (y - gy) ** 2
                candidates.append((dist_sq, r, c))

        if candidates:
            candidates.sort()
            _, best_r, best_c = candidates[0]
            return best_r, best_c

        # Fallback: pick any closest empty cell near the impact site.
        for r in range(MAX_GRID_ROWS):
            for c in range(self.cols_in_row(r)):
                if (r, c) not in self.cells:
                    gx, gy = self.grid_to_pixel(r, c)
                    candidates.append(((x - gx) ** 2 + (y - gy) ** 2, r, c))
        candidates.sort()
        _, best_r, best_c = candidates[0]
        return best_r, best_c

    def find_color_match(self, start_cell, target_color):
        """
        Breadth-First Search (BFS) starting from `start_cell` to collect all
        connected bubbles sharing `target_color`.
        """
        visited = {start_cell}
        queue = deque([start_cell])

        while queue:
            curr = queue.popleft()
            for nbr in self.get_neighbors(*curr):
                if nbr not in visited and self.cells.get(nbr) == target_color:
                    visited.add(nbr)
                    queue.append(nbr)
        return visited

    def find_floating_bubbles(self, remove=False):
        """
        Find all bubbles that are no longer connected to row 0 (the ceiling).
        Algorithm:
        1. Seed a BFS queue with every occupied bubble in row 0.
        2. Traverse all connected occupied neighbors -> mark as `anchored`.
        3. Any occupied cell NOT in `anchored` is floating!
        """
        anchored = set()
        queue = deque()

        for c in range(self.cols_in_row(0)):
            if (0, c) in self.cells:
                anchored.add((0, c))
                queue.append((0, c))

        while queue:
            curr = queue.popleft()
            for nbr in self.get_neighbors(*curr):
                if nbr in self.cells and nbr not in anchored:
                    anchored.add(nbr)
                    queue.append(nbr)

        floating = [cell for cell in self.cells if cell not in anchored]
        if remove:
            for cell in floating:
                del self.cells[cell]
        return floating

    def lowest_bubble_bottom(self):
        """Return the Y coordinate of the bottom edge of the lowest bubble."""
        if not self.cells:
            return self.ceiling_y
        max_row = max(r for r, _ in self.cells)
        _, cy = self.grid_to_pixel(max_row, 0)
        return cy + BUBBLE_RADIUS

    def is_empty(self):
        return len(self.cells) == 0


# =============================================================================
# 5. MAIN GAME CONTROLLER & RENDERER
# =============================================================================

class BubblePopGame:
    """
    Coordinates the game loop, user input, shooter physics, animations,
    scoring/combos, level progression, and HUD rendering.
    """

    def __init__(self, root):
        self.root = root
        self.root.title(WINDOW_TITLE)
        self.root.resizable(False, False)
        self.root.configure(bg=BG_COLOR)

        self.canvas = tk.Canvas(
            root, width=CANVAS_WIDTH, height=CANVAS_HEIGHT,
            bg=BG_COLOR, highlightthickness=0
        )
        self.canvas.pack()

        self.sound = SoundEngine()
        self.grid = BubbleGrid()

        # Pre-generate subtle starfield positions for the midnight backdrop.
        rng = random.Random(7)
        self.stars = [
            (rng.randint(LEFT_WALL + 8, RIGHT_WALL - 8),
             rng.randint(TOP_MARGIN + 8, int(CANNON_Y) - 30),
             rng.choice([1, 1, 2]),
             rng.choice(["#2C3E7A", "#3D559E", "#5B74BD"]))
            for _ in range(48)
        ]

        # Persistent session stats
        self.high_score = 0
        self.best_combo = 0

        # Active game state
        self.state = "playing"  # "playing", "paused", "level_clear", "game_over"
        self.level = 1
        self.score = 0
        self.combo = 0
        self.shots_missed = 0
        self.drop_every = 8
        self.level_banner_timer = 0.0

        # Cannon & bubble queue
        self.aim_angle = -math.pi / 2  # Straight up
        self.key_rotate_dir = 0        # -1 left, +1 right, 0 idle
        self.current_bubble = "red"
        self.next_bubble = "blue"
        self.active_shot = None        # Dict when a bubble is in flight
        self.swap_anim_timer = 0.0

        # Visual juice & animation lists
        self.particles = []
        self.shockwaves = []
        self.floating_texts = []
        self.falling_bubbles = []
        self.shake_timer = 0.0
        self.shake_intensity = 0.0
        self.pulse_time = 0.0

        self._bind_events()
        self.start_new_game()

        # Start 60 FPS loop using monotonic clock for accurate delta-time (`dt`).
        self.last_time = time.perf_counter()
        self._game_loop()

    def _bind_events(self):
        self.canvas.bind("<Motion>", self._on_mouse_move)
        self.canvas.bind("<Button-1>", self._on_left_click)
        self.canvas.bind("<Button-3>", self._on_right_click)

        self.root.bind("<space>", lambda e: self._handle_space())
        self.root.bind("<Up>", lambda e: self.fire_bubble())
        self.root.bind("<w>", lambda e: self.fire_bubble())
        self.root.bind("<W>", lambda e: self.fire_bubble())
        self.root.bind("<Return>", lambda e: self.fire_bubble())

        self.root.bind("<KeyPress-Left>", lambda e: self._set_rotate(-1))
        self.root.bind("<KeyRelease-Left>", lambda e: self._set_rotate(0))
        self.root.bind("<KeyPress-Right>", lambda e: self._set_rotate(1))
        self.root.bind("<KeyRelease-Right>", lambda e: self._set_rotate(0))
        self.root.bind("<KeyPress-a>", lambda e: self._set_rotate(-1))
        self.root.bind("<KeyRelease-a>", lambda e: self._set_rotate(0))
        self.root.bind("<KeyPress-d>", lambda e: self._set_rotate(1))
        self.root.bind("<KeyRelease-d>", lambda e: self._set_rotate(0))

        self.root.bind("<p>", lambda e: self.toggle_pause())
        self.root.bind("<P>", lambda e: self.toggle_pause())
        self.root.bind("<m>", lambda e: self.toggle_mute())
        self.root.bind("<M>", lambda e: self.toggle_mute())
        self.root.bind("<r>", lambda e: self.start_new_game())
        self.root.bind("<R>", lambda e: self.start_new_game())

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        self.sound.cleanup()
        self.root.destroy()

    # -------------------------------------------------------------------------
    # Game Lifecycle & Level Setup
    # -------------------------------------------------------------------------

    def start_new_game(self):
        self.level = 1
        self.score = 0
        self.combo = 0
        self.particles.clear()
        self.shockwaves.clear()
        self.floating_texts.clear()
        self.falling_bubbles.clear()
        self._load_level(1)

    def _load_level(self, level_num):
        self.level = level_num
        self.state = "playing"
        self.active_shot = None
        self.shots_missed = 0

        cfg_index = min(level_num - 1, len(LEVEL_CONFIGS) - 1)
        cfg = LEVEL_CONFIGS[cfg_index]
        self.drop_every = max(4, cfg["drop_every"] - max(0, (level_num - 6) // 3))

        self.grid.load_level(level_num)
        self.current_bubble = self._pick_next_bubble(allow_special=False)
        self.next_bubble = self._pick_next_bubble(allow_special=False)

        self.floating_texts.append(
            FloatingText(CANNON_X, 270, f"LEVEL {level_num}: {cfg['name'].upper()}", ACCENT_CYAN, size=15, life=1.4)
        )

    def _pick_next_bubble(self, allow_special=True):
        """
        Choose the next bubble for the shooter.
        Only picks colors that still exist on the grid!
        On Level 2+, there is a small chance to grant a Bomb or Rainbow bubble.
        """
        if allow_special and self.level >= 2 and random.random() < 0.08:
            return random.choice(["rainbow", "bomb"])
        return random.choice(self.grid.available_colors())

    # -------------------------------------------------------------------------
    # Input Handlers
    # -------------------------------------------------------------------------

    def _set_rotate(self, direction):
        self.key_rotate_dir = direction

    def _on_mouse_move(self, event):
        if self.state != "playing":
            return
        # Clicking/hovering inside the playfield updates aim angle.
        if event.x <= RIGHT_WALL + 20:
            dx = event.x - CANNON_X
            dy = min(-25.0, event.y - CANNON_Y)  # Always aim upward
            angle = math.atan2(dy, dx)
            self.aim_angle = max(MIN_AIM_ANGLE, min(MAX_AIM_ANGLE, angle))

    def _on_left_click(self, event):
        # Check if user clicked the Mute or Restart buttons on the HUD panel.
        if 485 <= event.x <= 600 and 595 <= event.y <= 632:
            self.toggle_mute()
            return
        if 610 <= event.x <= 720 and 595 <= event.y <= 632:
            self.start_new_game()
            return

        if self.state == "level_clear":
            self._advance_to_next_level()
            return
        if self.state == "game_over":
            self.start_new_game()
            return

        # Aim toward click position before firing if inside playfield.
        if event.x <= RIGHT_WALL + 10:
            self._on_mouse_move(event)
            self.fire_bubble()

    def _on_right_click(self, event):
        self.swap_bubbles()

    def _handle_space(self):
        if self.state == "level_clear":
            self._advance_to_next_level()
        elif self.state == "game_over":
            self.start_new_game()
        else:
            self.swap_bubbles()

    def toggle_pause(self):
        if self.state == "playing":
            self.state = "paused"
        elif self.state == "paused":
            self.state = "playing"

    def toggle_mute(self):
        self.sound.muted = not self.sound.muted

    def swap_bubbles(self):
        """Swap the active cannon bubble with the preview 'Next' bubble."""
        if self.state != "playing" or self.active_shot is not None:
            return
        self.current_bubble, self.next_bubble = self.next_bubble, self.current_bubble
        self.swap_anim_timer = 0.16
        self.sound.play("swap")

    def fire_bubble(self):
        """Launch the currently loaded bubble along `self.aim_angle`."""
        if self.state != "playing" or self.active_shot is not None:
            return

        vx = math.cos(self.aim_angle) * SHOT_SPEED
        vy = math.sin(self.aim_angle) * SHOT_SPEED
        # Spawn slightly ahead of the cannon barrel tip.
        start_x = CANNON_X + math.cos(self.aim_angle) * 28
        start_y = CANNON_Y + math.sin(self.aim_angle) * 28

        self.active_shot = {
            "x": start_x,
            "y": start_y,
            "vx": vx,
            "vy": vy,
            "color": self.current_bubble,
            "bounced": False,
        }

        # Advance queue immediately and pick a fresh Next bubble.
        self.current_bubble = self.next_bubble
        self.next_bubble = self._pick_next_bubble(allow_special=True)
        self.sound.play("shoot")

    # -------------------------------------------------------------------------
    # Physics, Matching & Resolution
    # -------------------------------------------------------------------------

    def _update_projectile(self, dt):
        """Move the flying bubble using sub-steps for crisp wall bounces & collisions."""
        shot = self.active_shot
        if shot is None:
            return

        sub_dt = dt / PHYSICS_SUBSTEPS
        for _ in range(PHYSICS_SUBSTEPS):
            shot["x"] += shot["vx"] * sub_dt
            shot["y"] += shot["vy"] * sub_dt

            # Reflect off left or right playfield walls!
            if shot["x"] - BUBBLE_RADIUS <= LEFT_WALL:
                shot["x"] = LEFT_WALL + BUBBLE_RADIUS
                shot["vx"] = abs(shot["vx"])
                shot["bounced"] = True
                self.sound.play("bounce")
            elif shot["x"] + BUBBLE_RADIUS >= RIGHT_WALL:
                shot["x"] = RIGHT_WALL - BUBBLE_RADIUS
                shot["vx"] = -abs(shot["vx"])
                shot["bounced"] = True
                self.sound.play("bounce")

            # Check collision with ceiling or existing grid bubbles.
            if self.grid.collides_with_grid(shot["x"], shot["y"]):
                self._resolve_shot_impact(shot)
                self.active_shot = None
                return

    def _resolve_shot_impact(self, shot):
        """Snap the shot bubble into the grid, handle bombs/rainbows, matches, and drops."""
        cell = self.grid.snap_to_nearest_cell(shot["x"], shot["y"])
        cx, cy = self.grid.grid_to_pixel(*cell)
        shot_type = shot["color"]
        bank_bonus = 50 if shot["bounced"] else 0

        popped_cells = set()
        triggered_bomb = False

        if shot_type == "bomb":
            # Bomb clears itself + all 6 surrounding neighbors!
            triggered_bomb = True
            popped_cells.add(cell)
            for nbr in self.grid.get_neighbors(*cell):
                if nbr in self.grid.cells:
                    popped_cells.add(nbr)
            self.shockwaves.append(Shockwave(cx, cy, "#FF9F43", max_radius=105.0, life=0.36))
            self._trigger_shake(7.0, 0.28)
            self.sound.play("bomb")

        elif shot_type == "rainbow":
            # Rainbow matches the best adjacent color cluster of size >= 3!
            best_match = set()
            neighbor_colors = {
                self.grid.cells[n] for n in self.grid.get_neighbors(*cell)
                if n in self.grid.cells
            }
            for color in neighbor_colors:
                self.grid.cells[cell] = color
                matched = self.grid.find_color_match(cell, color)
                if len(matched) >= 3 and len(matched) > len(best_match):
                    best_match = matched

            if best_match:
                popped_cells = best_match
                self.shockwaves.append(Shockwave(cx, cy, "#FFFFFF", max_radius=85.0))
            else:
                # If no 3+ match exists yet, transform into a neighbor's color cleanly.
                fallback_color = next(iter(neighbor_colors), random.choice(self.grid.available_colors()))
                self.grid.cells[cell] = fallback_color

        else:
            # Standard colored bubble: place it and check BFS for 3+ matches.
            self.grid.cells[cell] = shot_type
            matched = self.grid.find_color_match(cell, shot_type)
            if len(matched) >= 3:
                popped_cells = matched

        # --- Case A: Bubbles Popped! ---
        if popped_cells:
            self.combo += 1
            self.best_combo = max(self.best_combo, self.combo)

            # Spawn pop particles & remove matched bubbles from the grid.
            for p_cell in popped_cells:
                p_color = self.grid.cells.pop(p_cell, "yellow")
                px, py = self.grid.grid_to_pixel(*p_cell)
                self._spawn_pop_particles(px, py, p_color, count=10)

            # Check if popping those bubbles left any disconnected floating clusters!
            floating = self.grid.find_floating_bubbles(remove=False)
            for f_cell in floating:
                f_color = self.grid.cells.pop(f_cell)
                fx, fy = self.grid.grid_to_pixel(*f_cell)
                self.falling_bubbles.append(FallingBubble(fx, fy, f_color))

            # Score calculation: base points * combo multiplier + avalanche + bank shot!
            multiplier = 1 + (self.combo - 1) * 0.5
            pop_points = int(len(popped_cells) * 25 * multiplier)
            drop_points = int(len(floating) * 40 * multiplier)
            total_points = pop_points + drop_points + bank_bonus
            self.score += total_points
            self.high_score = max(self.high_score, self.score)

            # Audio & visual feedback proportional to impact size!
            if not triggered_bomb:
                if self.combo >= 3 or len(popped_cells) + len(floating) >= 6:
                    self.sound.play("pop_3")
                    self._trigger_shake(4.5, 0.20)
                elif self.combo == 2 or len(popped_cells) >= 4:
                    self.sound.play("pop_2")
                else:
                    self.sound.play("pop_1")

            self.floating_texts.append(FloatingText(cx, cy - 10, f"+{total_points}", ACCENT_GOLD, size=14))
            if self.combo >= 2:
                self.floating_texts.append(
                    FloatingText(cx, cy - 32, f"COMBO x{self.combo}!", ACCENT_CYAN, size=13)
                )
            if len(floating) >= 3:
                self.floating_texts.append(
                    FloatingText(CANNON_X, cy + 16, f"AVALANCHE! +{len(floating)} DROPPED", "#FF9FF3", size=12)
                )
            elif bank_bonus > 0:
                self.floating_texts.append(FloatingText(cx, cy + 16, "BANK SHOT +50!", "#74B9FF", size=11))

            # Reward a 4-combo streak by upgrading the Next bubble to a Bomb or Rainbow!
            if self.combo > 0 and self.combo % 4 == 0 and self.next_bubble not in ("bomb", "rainbow"):
                self.next_bubble = random.choice(["bomb", "rainbow"])
                self.floating_texts.append(
                    FloatingText(CANNON_X, CANNON_Y - 52, "BONUS POWER BUBBLE!", ACCENT_GOLD, size=12)
                )

            # Ensure current/next queued colors still exist on the board!
            self._sanitize_queue_colors()

        # --- Case B: No Pop (Missed Shot) ---
        else:
            self.combo = 0
            self.shots_missed += 1
            self.sound.play("stick")

            if self.shots_missed >= self.drop_every:
                self.shots_missed = 0
                self.grid.ceiling_y += ROW_HEIGHT
                self._trigger_shake(4.0, 0.22)
                self.sound.play("drop")
                self.floating_texts.append(
                    FloatingText(CANNON_X, self.grid.ceiling_y + 24, "CEILING DROPPED!", DANGER_COLOR, size=12)
                )

        # --- Check Win / Lose Conditions ---
        if self.grid.is_empty():
            bonus = 500 * self.level
            self.score += bonus
            self.high_score = max(self.high_score, self.score)
            self.state = "level_clear"
            self.level_banner_timer = 2.0
            self.sound.play("level_up")
            for _ in range(5):
                rx = random.randint(LEFT_WALL + 40, RIGHT_WALL - 40)
                ry = random.randint(100, 340)
                self._spawn_pop_particles(rx, ry, random.choice(self.grid.active_colors), count=14)
        elif self.grid.lowest_bubble_bottom() >= DANGER_LINE_Y:
            self.state = "game_over"
            self.sound.play("game_over")

    def _sanitize_queue_colors(self):
        """Replace queued colors that were completely cleared off the board."""
        if self.grid.is_empty():
            return
        avail = self.grid.available_colors()
        if self.current_bubble not in ("bomb", "rainbow") and self.current_bubble not in avail:
            self.current_bubble = random.choice(avail)
        if self.next_bubble not in ("bomb", "rainbow") and self.next_bubble not in avail:
            self.next_bubble = random.choice(avail)

    def _advance_to_next_level(self):
        self._load_level(self.level + 1)

    def _spawn_pop_particles(self, x, y, color_key, count=10):
        palette = BUBBLE_PALETTE.get(color_key, {"fill": "#FFFFFF", "glow": "#FFD166"})
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(70, 230)
            color = random.choice([palette["fill"], palette["glow"], "#FFFFFF"])
            self.particles.append(
                Particle(x, y, math.cos(angle) * speed, math.sin(angle) * speed, color,
                         radius=random.uniform(2.5, 5.0), life=random.uniform(0.28, 0.55))
            )

    def _trigger_shake(self, intensity, duration):
        self.shake_intensity = max(self.shake_intensity, intensity)
        self.shake_timer = max(self.shake_timer, duration)

    # -------------------------------------------------------------------------
    # Main Loop (Update + Render)
    # -------------------------------------------------------------------------

    def _game_loop(self):
        now = time.perf_counter()
        # Clamp `dt` to avoid huge jumps if the window was dragged or minimized.
        dt = min(0.05, now - self.last_time)
        self.last_time = now

        self._update(dt)
        self._render()

        # Schedule next frame (~16 ms ≈ 60 FPS).
        self.root.after(16, self._game_loop)

    def _update(self, dt):
        self.pulse_time += dt

        if self.state == "paused":
            return

        # Smooth keyboard cannon rotation
        if self.state == "playing" and self.key_rotate_dir != 0:
            self.aim_angle += self.key_rotate_dir * 1.85 * dt
            self.aim_angle = max(MIN_AIM_ANGLE, min(MAX_AIM_ANGLE, self.aim_angle))

        if self.swap_anim_timer > 0:
            self.swap_anim_timer = max(0.0, self.swap_anim_timer - dt)

        if self.shake_timer > 0:
            self.shake_timer = max(0.0, self.shake_timer - dt)
            if self.shake_timer == 0:
                self.shake_intensity = 0.0

        # Update flying projectile
        if self.state == "playing":
            self._update_projectile(dt)

        # Update visual effects even during transitions!
        self.particles = [p for p in self.particles if p.update(dt)]
        self.shockwaves = [s for s in self.shockwaves if s.update(dt)]
        self.floating_texts = [t for t in self.floating_texts if t.update(dt)]

        still_falling = []
        for fb in self.falling_bubbles:
            if fb.update(dt):
                still_falling.append(fb)
            else:
                # Pop into sparkles when hitting the bottom!
                self._spawn_pop_particles(fb.x, fb.y, fb.color_key, count=6)
        self.falling_bubbles = still_falling

        if self.state == "level_clear":
            self.level_banner_timer -= dt
            if self.level_banner_timer <= 0:
                self._advance_to_next_level()

    # -------------------------------------------------------------------------
    # Rendering Helpers
    # -------------------------------------------------------------------------

    def _compute_aim_path(self, max_points=30):
        """
        Raycast the aim trajectory from the cannon, reflecting off the side walls
        so the player can visualize bank shots!
        """
        points = []
        x, y = CANNON_X, CANNON_Y
        vx = math.cos(self.aim_angle)
        vy = math.sin(self.aim_angle)
        step = 18.0

        # Skip initial segment inside the cannon barrel.
        x += vx * 34.0
        y += vy * 34.0

        for _ in range(max_points):
            if x - BUBBLE_RADIUS <= LEFT_WALL:
                x = LEFT_WALL + BUBBLE_RADIUS
                vx = abs(vx)
            elif x + BUBBLE_RADIUS >= RIGHT_WALL:
                x = RIGHT_WALL - BUBBLE_RADIUS
                vx = -abs(vx)

            if self.grid.collides_with_grid(x, y):
                points.append((x, y))
                break

            points.append((x, y))
            x += vx * step
            y += vy * step
        return points

    def _draw_bubble(self, x, y, color_key, radius=BUBBLE_RADIUS, ox=0, oy=0):
        """Draw a glossy 3D-style bubble (or special Bomb/Rainbow bubble)."""
        cx, cy = x + ox, y + oy

        if color_key == "rainbow":
            # Animated cycling rainbow ring!
            hue_idx = int(self.pulse_time * 6) % len(ALL_COLOR_KEYS)
            outer_col = BUBBLE_PALETTE[ALL_COLOR_KEYS[hue_idx]]["fill"]
            mid_col = BUBBLE_PALETTE[ALL_COLOR_KEYS[(hue_idx + 2) % len(ALL_COLOR_KEYS)]]["fill"]
            inner_col = BUBBLE_PALETTE[ALL_COLOR_KEYS[(hue_idx + 4) % len(ALL_COLOR_KEYS)]]["fill"]
            self.canvas.create_oval(cx - radius, cy - radius, cx + radius, cy + radius,
                                    fill=outer_col, outline="#FFFFFF", width=2)
            self.canvas.create_oval(cx - radius * 0.68, cy - radius * 0.68,
                                    cx + radius * 0.68, cy + radius * 0.68,
                                    fill=mid_col, outline="")
            self.canvas.create_oval(cx - radius * 0.36, cy - radius * 0.36,
                                    cx + radius * 0.36, cy + radius * 0.36,
                                    fill=inner_col, outline="")
            self.canvas.create_text(cx, cy, text="★", fill="#FFFFFF", font=("Segoe UI", 11, "bold"))
            return

        if color_key == "bomb":
            pulse = 1.0 + 0.08 * math.sin(self.pulse_time * 12)
            r = radius * pulse
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r,
                                    fill="#222738", outline="#FF9F43", width=2)
            self.canvas.create_oval(cx - r * 0.55, cy - r * 0.55, cx + r * 0.15, cy + r * 0.15,
                                    fill="#3D4663", outline="")
            self.canvas.create_text(cx, cy + 1, text="💣", fill="#FFD166", font=("Segoe UI", 13))
            return

        palette = BUBBLE_PALETTE[color_key]
        # Outer rim & main body
        self.canvas.create_oval(
            cx - radius, cy - radius, cx + radius, cy + radius,
            fill=palette["fill"], outline=palette["rim"], width=2
        )
        # Soft inner crescent glow
        self.canvas.create_oval(
            cx - radius * 0.72, cy - radius * 0.72,
            cx + radius * 0.35, cy + radius * 0.35,
            fill=palette["glow"], outline=""
        )
        # Re-fill center slightly so glow looks like a smooth curved highlight
        self.canvas.create_oval(
            cx - radius * 0.55, cy - radius * 0.45,
            cx + radius * 0.72, cy + radius * 0.72,
            fill=palette["fill"], outline=""
        )
        # Crisp white specular shine dot (top-left)
        self.canvas.create_oval(
            cx - radius * 0.52, cy - radius * 0.56,
            cx - radius * 0.18, cy - radius * 0.22,
            fill="#FFFFFF", outline=""
        )

    def _render(self):
        self.canvas.delete("all")

        # Screen shake offset decays smoothly during impact frames.
        ox = oy = 0.0
        if self.shake_timer > 0:
            ox = random.uniform(-self.shake_intensity, self.shake_intensity)
            oy = random.uniform(-self.shake_intensity, self.shake_intensity)

        # 1. Playfield Background & Border
        self.canvas.create_rectangle(
            LEFT_WALL + ox, TOP_MARGIN + oy,
            RIGHT_WALL + ox, CANVAS_HEIGHT - 16 + oy,
            fill=PLAYFIELD_BG, outline=BORDER_COLOR, width=3
        )

        # Subtle starfield
        for sx, sy, sr, scol in self.stars:
            self.canvas.create_oval(sx - sr + ox, sy - sr + oy, sx + sr + ox, sy + sr + oy, fill=scol, outline="")

        # 2. Moving Ceiling Pressure Bar
        if self.grid.ceiling_y > TOP_MARGIN:
            self.canvas.create_rectangle(
                LEFT_WALL + 2 + ox, TOP_MARGIN + 2 + oy,
                RIGHT_WALL - 2 + ox, self.grid.ceiling_y + oy,
                fill="#1D2857", outline=""
            )
        self.canvas.create_line(
            LEFT_WALL + ox, self.grid.ceiling_y + oy,
            RIGHT_WALL + ox, self.grid.ceiling_y + oy,
            fill="#5F79D6", width=3
        )

        # 3. Danger Line (Game Over threshold)
        danger_flash = "#FF4D6D" if (int(self.pulse_time * 4) % 2 == 0) else "#9E2A40"
        self.canvas.create_line(
            LEFT_WALL + 4 + ox, DANGER_LINE_Y + oy,
            RIGHT_WALL - 4 + ox, DANGER_LINE_Y + oy,
            fill=danger_flash, width=2, dash=(8, 6)
        )
        self.canvas.create_text(
            RIGHT_WALL - 10 + ox, DANGER_LINE_Y - 10 + oy,
            text="DANGER LINE", anchor="e", fill=danger_flash, font=("Segoe UI", 8, "bold")
        )

        # 4. Placed Grid Bubbles
        for (r, c), color_key in self.grid.cells.items():
            gx, gy = self.grid.grid_to_pixel(r, c)
            self._draw_bubble(gx, gy, color_key, ox=ox, oy=oy)

        # 5. Aiming Dotted Trajectory
        if self.state == "playing" and self.active_shot is None:
            aim_pts = self._compute_aim_path()
            for idx, (ax, ay) in enumerate(aim_pts):
                dot_r = 3.2 if idx < len(aim_pts) - 1 else 5.0
                dot_col = "#A8C0FF" if idx < len(aim_pts) - 1 else ACCENT_GOLD
                self.canvas.create_oval(
                    ax - dot_r + ox, ay - dot_r + oy,
                    ax + dot_r + ox, ay + dot_r + oy,
                    fill=dot_col, outline=""
                )

        # 6. Cannon Base, Barrel & Loaded/Next Bubbles
        self._draw_cannon(ox, oy)

        # 7. Flying Projectile & Falling Clusters
        if self.active_shot is not None:
            self._draw_bubble(self.active_shot["x"], self.active_shot["y"],
                              self.active_shot["color"], ox=ox, oy=oy)

        for fb in self.falling_bubbles:
            self._draw_bubble(fb.x, fb.y, fb.color_key, ox=ox, oy=oy)

        # 8. Particles, Shockwaves & Floating Callouts
        for sw in self.shockwaves:
            sw.draw(self.canvas, ox, oy)
        for p in self.particles:
            p.draw(self.canvas, ox, oy)
        for ft in self.floating_texts:
            ft.draw(self.canvas, ox, oy)

        # 9. Right-Side HUD Panel
        self._draw_hud()

        # 10. State Overlays (Paused / Level Clear / Game Over)
        if self.state != "playing":
            self._draw_overlay()

    def _draw_cannon(self, ox, oy):
        # Turret barrel pointing along `self.aim_angle`
        tip_x = CANNON_X + math.cos(self.aim_angle) * 44
        tip_y = CANNON_Y + math.sin(self.aim_angle) * 44
        self.canvas.create_line(
            CANNON_X + ox, CANNON_Y + oy, tip_x + ox, tip_y + oy,
            fill="#4B62B3", width=16, capstyle=tk.ROUND
        )
        self.canvas.create_line(
            CANNON_X + ox, CANNON_Y + oy, tip_x + ox, tip_y + oy,
            fill="#8EA6FF", width=8, capstyle=tk.ROUND
        )

        # Base ring
        self.canvas.create_oval(
            CANNON_X - 28 + ox, CANNON_Y - 28 + oy,
            CANNON_X + 28 + ox, CANNON_Y + 28 + oy,
            fill="#1B2654", outline="#5B74BD", width=3
        )

        # Currently loaded bubble
        scale = 1.0 + (0.15 * (self.swap_anim_timer / 0.16)) if self.swap_anim_timer > 0 else 1.0
        self._draw_bubble(CANNON_X, CANNON_Y, self.current_bubble,
                          radius=BUBBLE_RADIUS * scale, ox=ox, oy=oy)

        # "Next" preview bubble beside the cannon
        next_x, next_y = CANNON_X - 95, CANNON_Y + 8
        self.canvas.create_text(next_x + ox, next_y - 26 + oy, text="NEXT",
                                fill=TEXT_MUTED, font=("Segoe UI", 8, "bold"))
        self._draw_bubble(next_x, next_y, self.next_bubble, radius=15, ox=ox, oy=oy)
        self.canvas.create_text(CANNON_X + 95 + ox, CANNON_Y + 8 + oy,
                                text="SPACE: Swap", fill=TEXT_MUTED, font=("Segoe UI", 8))

    def _draw_hud(self):
        hx = 476
        hw = 244
        self.canvas.create_rectangle(
            hx, TOP_MARGIN, hx + hw, CANVAS_HEIGHT - 16,
            fill=HUD_BG, outline=BORDER_COLOR, width=2
        )

        cx = hx + hw / 2
        self.canvas.create_text(cx, 54, text="BUBBLE POP", fill=ACCENT_GOLD, font=("Segoe UI", 16, "bold"))
        self.canvas.create_text(cx, 75, text="ADVENTURE", fill=ACCENT_CYAN, font=("Segoe UI", 10, "bold"))

        cfg_idx = min(self.level - 1, len(LEVEL_CONFIGS) - 1)
        lvl_name = LEVEL_CONFIGS[cfg_idx]["name"]

        # Stat cards
        self._draw_stat_box(hx + 16, 98, hw - 32, 54, "LEVEL", f"{self.level}  •  {lvl_name}", ACCENT_CYAN)
        self._draw_stat_box(hx + 16, 164, hw - 32, 60, "SCORE", f"{self.score:,}", ACCENT_GOLD, val_size=18)
        self._draw_stat_box(hx + 16, 236, hw - 32, 50, "BEST SCORE", f"{self.high_score:,}", TEXT_PRIMARY)

        combo_col = "#FF9FF3" if self.combo >= 3 else (ACCENT_CYAN if self.combo >= 1 else TEXT_MUTED)
        combo_txt = f"x{self.combo} STREAK!" if self.combo >= 2 else ("ACTIVE" if self.combo == 1 else "—")
        self._draw_stat_box(hx + 16, 298, hw - 32, 50, "COMBO", combo_txt, combo_col)

        # Ceiling pressure meter (shows shots left before ceiling lowers)
        self.canvas.create_text(hx + 20, 368, text="CEILING DROP METER", anchor="w",
                                fill=TEXT_MUTED, font=("Segoe UI", 8, "bold"))
        shots_left = self.drop_every - self.shots_missed
        self.canvas.create_text(hx + hw - 20, 368, text=f"{shots_left} misses left", anchor="e",
                                fill=DANGER_COLOR if shots_left <= 2 else TEXT_PRIMARY, font=("Segoe UI", 8, "bold"))

        pip_w = (hw - 40 - (self.drop_every - 1) * 4) / self.drop_every
        for i in range(self.drop_every):
            px1 = hx + 20 + i * (pip_w + 4)
            px2 = px1 + pip_w
            filled = i < self.shots_missed
            pip_col = DANGER_COLOR if filled else "#27356E"
            self.canvas.create_rectangle(px1, 380, px2, 392, fill=pip_col, outline="")

        # Controls guide
        self.canvas.create_text(hx + 18, 422, text="HOW TO PLAY", anchor="w",
                                fill=ACCENT_GOLD, font=("Segoe UI", 9, "bold"))
        controls = [
            "• Mouse / A,D : Aim cannon",
            "• Click / W   : Shoot bubble",
            "• Space / RMB : Swap bubble",
            "• Match 3+    : Pop & score",
            "• Cut support : Drop clusters!",
            "• ★ Rainbow   : Wildcard match",
            "• 💣 Bomb     : Area blast!",
            "• P : Pause   • R : Restart",
        ]
        y_pos = 444
        for line in controls:
            self.canvas.create_text(hx + 18, y_pos, text=line, anchor="w",
                                    fill=TEXT_PRIMARY, font=("Segoe UI", 9))
            y_pos += 18

        # Interactive Mute & Restart HUD buttons
        mute_label = "🔇 Muted (M)" if self.sound.muted else "🔊 Sound (M)"
        self.canvas.create_rectangle(485, 595, 600, 632, fill="#223069", outline="#4B62B3", width=1)
        self.canvas.create_text(542, 613, text=mute_label, fill=TEXT_PRIMARY, font=("Segoe UI", 9, "bold"))

        self.canvas.create_rectangle(610, 595, 720, 632, fill="#2B3D7D", outline="#5F79D6", width=1)
        self.canvas.create_text(665, 613, text="↻ Restart (R)", fill=TEXT_PRIMARY, font=("Segoe UI", 9, "bold"))

    def _draw_stat_box(self, x, y, w, h, label, value, val_color, val_size=12):
        self.canvas.create_rectangle(x, y, x + w, y + h, fill="#0D1430", outline="#283874", width=1)
        self.canvas.create_text(x + 10, y + 13, text=label, anchor="w", fill=TEXT_MUTED, font=("Segoe UI", 8, "bold"))
        self.canvas.create_text(x + 10, y + h - 16, text=value, anchor="w",
                                fill=val_color, font=("Segoe UI", val_size, "bold"))

    def _draw_overlay(self):
        # Semi-transparent style dark card over the playfield
        cx = (LEFT_WALL + RIGHT_WALL) / 2
        cy = 305
        self.canvas.create_rectangle(
            LEFT_WALL + 36, cy - 88, RIGHT_WALL - 36, cy + 88,
            fill="#0A0F24", outline=ACCENT_GOLD, width=3
        )

        if self.state == "paused":
            self.canvas.create_text(cx, cy - 22, text="PAUSED", fill=ACCENT_GOLD, font=("Segoe UI", 24, "bold"))
            self.canvas.create_text(cx, cy + 20, text="Press P to Resume", fill=TEXT_PRIMARY, font=("Segoe UI", 12))

        elif self.state == "level_clear":
            self.canvas.create_text(cx, cy - 30, text=f"LEVEL {self.level} CLEARED!",
                                    fill=ACCENT_CYAN, font=("Segoe UI", 20, "bold"))
            self.canvas.create_text(cx, cy + 6, text=f"Clear Bonus: +{500 * self.level} pts",
                                    fill=ACCENT_GOLD, font=("Segoe UI", 13, "bold"))
            self.canvas.create_text(cx, cy + 40, text="Click or press Space for next level...",
                                    fill=TEXT_MUTED, font=("Segoe UI", 10))

        elif self.state == "game_over":
            self.canvas.create_text(cx, cy - 42, text="GAME OVER", fill=DANGER_COLOR, font=("Segoe UI", 24, "bold"))
            self.canvas.create_text(
                cx, cy - 4,
                text=f"Score: {self.score:,}   •   Level: {self.level}   •   Best Combo: x{self.best_combo}",
                fill=TEXT_PRIMARY, font=("Segoe UI", 11, "bold")
            )
            self.canvas.create_text(cx, cy + 36, text="Click or press R / Space to Play Again",
                                    fill=ACCENT_GOLD, font=("Segoe UI", 11, "bold"))


# =============================================================================
# 6. ENTRY POINT
# =============================================================================

def main():
    root = tk.Tk()
    BubblePopGame(root)
    root.mainloop()


if __name__ == "__main__":
    main()
