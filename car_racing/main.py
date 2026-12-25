"""
Neon Highway - A polished arcade car racing game built with Pygame.

Controls:
    A/D or Left/Right  - Steer
    W/Up               - Accelerate
    S/Down             - Brake
    Left Shift         - Nitro
    P or Escape        - Pause
    M                  - Mute
    Enter              - Start / Restart
"""

import json
import math
import random
from array import array
from pathlib import Path

import pygame


WIDTH, HEIGHT = 1280, 720
FPS = 60
HORIZON = 155
ROAD_BOTTOM_WIDTH = 960
ROAD_TOP_WIDTH = 220
SAVE_FILE = Path(__file__).with_name("highscore.json")

SKY_TOP = (5, 9, 28)
SKY_BOTTOM = (40, 23, 72)
ROAD = (24, 27, 38)
ROAD_EDGE = (235, 239, 248)
RED = (255, 68, 91)
CYAN = (45, 224, 255)
GOLD = (255, 194, 64)
WHITE = (245, 248, 255)
BLACK = (8, 10, 18)
MUTED = (143, 151, 176)


def clamp(value, minimum, maximum):
    return max(minimum, min(maximum, value))


def lerp(a, b, amount):
    return a + (b - a) * amount


def lerp_color(a, b, amount):
    return tuple(int(lerp(a[i], b[i], amount)) for i in range(3))


def road_width_at(y):
    progress = clamp((y - HORIZON) / (HEIGHT - HORIZON), 0.0, 1.0)
    eased = progress * progress * (3.0 - 2.0 * progress)
    return lerp(ROAD_TOP_WIDTH, ROAD_BOTTOM_WIDTH, eased)


def road_center_at(y):
    return WIDTH * 0.5 + math.sin((y + 100) * 0.006) * 22 * (
        (y - HORIZON) / (HEIGHT - HORIZON)
    )


def draw_text(surface, text, font, x, y, color=WHITE, anchor="topleft"):
    image = font.render(str(text), True, color)
    rect = image.get_rect()
    if anchor == "center":
        rect.center = (x, y)
    elif anchor == "topright":
        rect.topright = (x, y)
    else:
        rect.topleft = (x, y)
    surface.blit(image, rect)
    return rect


def draw_panel(surface, rect, color=(12, 16, 35, 185), border=(75, 92, 140)):
    panel = pygame.Surface((rect.width, rect.height), pygame.SRCALPHA)
    pygame.draw.rect(panel, color, panel.get_rect(), border_radius=16)
    pygame.draw.rect(panel, border, panel.get_rect(), 2, border_radius=16)
    surface.blit(panel, rect)


class SoundManager:
    def __init__(self):
        self.enabled = True
        self.sounds = {}
        try:
            pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)
            self.sounds["crash"] = self.make_tone(90, 0.28, 0.42, slide=-55)
            self.sounds["nitro"] = self.make_tone(310, 0.22, 0.18, slide=180)
            self.sounds["near"] = self.make_tone(620, 0.12, 0.16, slide=260)
            self.sounds["start"] = self.make_tone(380, 0.16, 0.22, slide=210)
        except pygame.error as exc:
            print(f"Audio unavailable: {exc}")
            self.enabled = False

    @staticmethod
    def make_tone(frequency, duration, volume, slide=0):
        sample_rate = 22050
        samples = array("h")
        count = int(sample_rate * duration)
        for index in range(count):
            progress = index / max(1, count - 1)
            current_frequency = frequency + slide * progress
            envelope = min(1.0, index / 220) * min(1.0, (count - index) / 220)
            value = int(
                32767 * volume * envelope * math.sin(2 * math.pi * current_frequency * index / sample_rate)
            )
            samples.append(value)
        return pygame.mixer.Sound(buffer=samples.tobytes())

    def play(self, name):
        if self.enabled and name in self.sounds:
            self.sounds[name].play()

    def toggle(self):
        self.enabled = not self.enabled
        if not self.enabled:
            pygame.mixer.stop()


class Particle:
    def __init__(self, x, y, color, velocity_x, velocity_y, life, size):
        self.x = x
        self.y = y
        self.color = color
        self.vx = velocity_x
        self.vy = velocity_y
        self.life = life
        self.max_life = life
        self.size = size

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += 160 * dt
        self.life -= dt

    def draw(self, surface):
        if self.life <= 0:
            return
        alpha = int(255 * clamp(self.life / self.max_life, 0.0, 1.0))
        size = max(1, int(self.size * (self.life / self.max_life)))
        particle = pygame.Surface((size * 2 + 2, size * 2 + 2), pygame.SRCALPHA)
        pygame.draw.circle(
            particle,
            (*self.color, alpha),
            (size + 1, size + 1),
            size,
        )
        surface.blit(particle, (int(self.x - size), int(self.y - size)))


class RacingGame:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Neon Highway")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT), pygame.SCALED)
        self.clock = pygame.time.Clock()
        self.running = True
        self.state = "menu"
        self.sound = SoundManager()
        self.fonts = {
            "tiny": pygame.font.SysFont("arial", 18),
            "small": pygame.font.SysFont("arial", 23),
            "medium": pygame.font.SysFont("arial", 32, bold=True),
            "large": pygame.font.SysFont("arial", 58, bold=True),
            "title": pygame.font.SysFont("arial", 82, bold=True),
        }
        self.high_score = self.load_high_score()
        self.reset()
        self.state = "menu"

    def load_high_score(self):
        try:
            with SAVE_FILE.open("r", encoding="utf-8") as file:
                data = json.load(file)
            return max(0, int(data.get("high_score", 0)))
        except FileNotFoundError:
            return 0
        except (OSError, json.JSONDecodeError, ValueError, TypeError) as exc:
            print(f"Could not load high score: {exc}")
            return 0

    def save_high_score(self):
        try:
            with SAVE_FILE.open("w", encoding="utf-8") as file:
                json.dump({"high_score": int(self.high_score)}, file, indent=2)
        except OSError as exc:
            print(f"Could not save high score: {exc}")

    def reset(self):
        self.player_x = WIDTH * 0.5
        self.player_y = 590
        self.speed = 185
        self.nitro = 100
        self.score = 0
        self.distance = 0
        self.level = 1
        self.lives = 3
        self.traffic = []
        self.particles = []
        self.spawn_timer = 0.9
        self.invulnerable = 0
        self.shake = 0
        self.road_offset = 0
        self.flash = 0
        self.near_miss_text = ""
        self.near_miss_timer = 0
        self.state = "playing"

    def start_game(self):
        self.reset()
        self.sound.play("start")

    def spawn_traffic(self):
        lanes = [-0.34, 0.0, 0.34]
        random.shuffle(lanes)
        count = 1 if random.random() < 0.82 else 2
        for index in range(count):
            lane = lanes[index]
            color = random.choice(
                [(64, 126, 255), (255, 196, 51), (139, 95, 255), (39, 211, 157), (230, 74, 104)]
            )
            self.traffic.append(
                {
                    "lane": lane,
                    "y": HORIZON - random.uniform(20, 120),
                    "speed": random.uniform(90, 210),
                    "color": color,
                    "passed": False,
                    "phase": random.uniform(0.0, math.tau),
                }
            )

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
                    if self.state in ("menu", "gameover"):
                        self.start_game()
                elif event.key == pygame.K_m:
                    self.sound.toggle()
                elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                    if self.state == "playing":
                        self.state = "paused"
                    elif self.state == "paused":
                        self.state = "playing"
                elif event.key == pygame.K_r and self.state == "gameover":
                    self.start_game()

    def update(self, dt):
        self.road_offset = (self.road_offset + self.speed * dt * 0.52) % 100
        self.flash = max(0.0, self.flash - dt)
        self.shake = max(0.0, self.shake - dt * 2.4)
        self.near_miss_timer = max(0.0, self.near_miss_timer - dt)
        self.invulnerable = max(0.0, self.invulnerable - dt)

        if self.state != "playing":
            return

        keys = pygame.key.get_pressed()
        steer = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (
            keys[pygame.K_a] or keys[pygame.K_LEFT]
        )
        accelerate = keys[pygame.K_w] or keys[pygame.K_UP]
        brake = keys[pygame.K_s] or keys[pygame.K_DOWN]
        nitro_active = (
            keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]
        ) and self.nitro > 0

        target_speed = 185
        if accelerate:
            target_speed = 255
        if brake:
            target_speed = 105
        if nitro_active:
            target_speed = 380
            self.nitro = max(0.0, self.nitro - 32 * dt)
            if random.random() < 0.45:
                self.add_nitro_particle()
        else:
            self.nitro = min(100.0, self.nitro + 13 * dt)

        self.speed += (target_speed - self.speed) * min(1.0, dt * 2.4)
        self.player_x += steer * (300 + self.speed * 0.45) * dt
        road_width = road_width_at(self.player_y)
        self.player_x = clamp(
            self.player_x,
            road_center_at(self.player_y) - road_width * 0.38,
            road_center_at(self.player_y) + road_width * 0.38,
        )

        self.distance += self.speed * dt / 3.6
        self.score += self.speed * dt * (0.08 + self.level * 0.008)
        self.level = 1 + int(self.distance / 650)
        self.spawn_timer -= dt
        if self.spawn_timer <= 0:
            self.spawn_traffic()
            difficulty = clamp(self.level / 12, 0.0, 0.62)
            self.spawn_timer = random.uniform(0.72, 1.32) - difficulty * 0.35

        self.update_traffic(dt)
        self.update_particles(dt)

    def add_nitro_particle(self):
        for offset in (-19, 19):
            self.particles.append(
                Particle(
                    self.player_x + offset,
                    self.player_y + 47,
                    (45, 224, 255),
                    random.uniform(-35, 35),
                    random.uniform(120, 220),
                    random.uniform(0.18, 0.35),
                    random.uniform(3, 7),
                )
            )

    def update_traffic(self, dt):
        player_rect = pygame.Rect(
            int(self.player_x - 29),
            int(self.player_y - 49),
            58,
            98,
        )
        for car in self.traffic:
            relative_speed = self.speed - car["speed"]
            car["y"] += relative_speed * dt * 0.42
            road_width = road_width_at(car["y"])
            car["x"] = (
                road_center_at(car["y"])
                + car["lane"] * road_width
                + math.sin(car["phase"] + car["y"] * 0.012) * 7
            )
            scale = lerp(0.34, 1.0, clamp((car["y"] - HORIZON) / (HEIGHT - HORIZON), 0.0, 1.0))
            rect = pygame.Rect(
                int(car["x"] - 27 * scale),
                int(car["y"] - 46 * scale),
                int(54 * scale),
                int(92 * scale),
            )
            if rect.colliderect(player_rect) and self.invulnerable <= 0:
                self.hit_car()
            elif (
                car["y"] > self.player_y + 80
                and not car["passed"]
                and abs(car["x"] - self.player_x) < 125
            ):
                car["passed"] = True
                if abs(car["x"] - self.player_x) < 82:
                    self.near_miss()

        self.traffic = [
            car for car in self.traffic if HORIZON - 130 < car["y"] < HEIGHT + 130
        ]

    def hit_car(self):
        self.lives -= 1
        self.invulnerable = 1.45
        self.shake = 0.55
        self.flash = 0.28
        self.speed *= 0.55
        self.sound.play("crash")
        for _ in range(24):
            self.particles.append(
                Particle(
                    self.player_x + random.uniform(-22, 22),
                    self.player_y + random.uniform(-35, 35),
                    random.choice([RED, GOLD, WHITE]),
                    random.uniform(-180, 180),
                    random.uniform(-170, 120),
                    random.uniform(0.35, 0.75),
                    random.uniform(3, 8),
                )
            )
        if self.lives <= 0:
            self.state = "gameover"
            self.high_score = max(self.high_score, int(self.score))
            self.save_high_score()

    def near_miss(self):
        self.score += 125
        self.near_miss_text = "NEAR MISS  +125"
        self.near_miss_timer = 1.0
        self.sound.play("near")

    def update_particles(self, dt):
        for particle in self.particles:
            particle.update(dt)
        self.particles = [particle for particle in self.particles if particle.life > 0]

    def draw(self):
        self.screen.fill(BLACK)
        offset_x = random.uniform(-self.shake * 8, self.shake * 8) if self.shake else 0
        offset_y = random.uniform(-self.shake * 5, self.shake * 5) if self.shake else 0
        world = pygame.Surface((WIDTH, HEIGHT))
        self.draw_world(world)
        self.screen.blit(world, (int(offset_x), int(offset_y)))
        if self.state == "menu":
            self.draw_menu()
        elif self.state == "playing":
            self.draw_hud()
        elif self.state == "paused":
            self.draw_hud()
            self.draw_pause()
        elif self.state == "gameover":
            self.draw_hud()
            self.draw_game_over()
        if self.flash > 0:
            overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
            overlay.fill((255, 44, 61, int(130 * self.flash / 0.28)))
            self.screen.blit(overlay, (0, 0))
        pygame.display.flip()

    def draw_world(self, surface):
        for y in range(HEIGHT):
            amount = y / HEIGHT
            color = lerp_color(SKY_TOP, SKY_BOTTOM, amount)
            pygame.draw.line(surface, color, (0, y), (WIDTH, y))

        pygame.draw.circle(surface, (255, 104, 153), (1025, 98), 47)
        pygame.draw.circle(surface, (255, 177, 111), (1025, 98), 34)
        self.draw_mountains(surface)
        self.draw_road(surface)
        self.draw_roadside(surface)
        for car in sorted(self.traffic, key=lambda item: item["y"]):
            scale = lerp(
                0.34,
                1.0,
                clamp((car["y"] - HORIZON) / (HEIGHT - HORIZON), 0.0, 1.0),
            )
            self.draw_car(surface, car["x"], car["y"], car["color"], scale, False)
        if self.state != "menu":
            alpha = 95 if self.invulnerable > 0 and int(self.invulnerable * 12) % 2 else 255
            self.draw_car(surface, self.player_x, self.player_y, RED, 1.0, True, alpha)
        for particle in self.particles:
            particle.draw(surface)
        if self.near_miss_timer > 0:
            draw_text(
                surface,
                self.near_miss_text,
                self.fonts["medium"],
                WIDTH * 0.5,
                130,
                GOLD,
                "center",
            )

    def draw_mountains(self, surface):
        pygame.draw.polygon(
            surface,
            (21, 22, 50),
            [(0, HORIZON), (0, 85), (170, 118), (290, 63), (420, 120), (570, 72), (720, 124), (920, 55), (1080, 120), (1280, 76), (1280, HORIZON)],
        )
        pygame.draw.polygon(
            surface,
            (35, 30, 66),
            [(0, HORIZON), (0, 126), (140, 94), (255, 137), (430, 100), (590, 135), (765, 95), (900, 137), (1120, 99), (1280, 130), (1280, HORIZON)],
        )

    def draw_road(self, surface):
        top_center = road_center_at(HORIZON)
        bottom_center = road_center_at(HEIGHT)
        top_width = road_width_at(HORIZON)
        bottom_width = road_width_at(HEIGHT)
        pygame.draw.polygon(
            surface,
            ROAD,
            [
                (top_center - top_width * 0.5, HORIZON),
                (top_center + top_width * 0.5, HORIZON),
                (bottom_center + bottom_width * 0.5, HEIGHT),
                (bottom_center - bottom_width * 0.5, HEIGHT),
            ],
        )
        shoulder = 34
        pygame.draw.polygon(
            surface,
            (220, 48, 78),
            [
                (top_center - top_width * 0.5 - shoulder * 0.2, HORIZON),
                (top_center - top_width * 0.5, HORIZON),
                (bottom_center - bottom_width * 0.5, HEIGHT),
                (bottom_center - bottom_width * 0.5 - shoulder, HEIGHT),
            ],
        )
        pygame.draw.polygon(
            surface,
            (220, 48, 78),
            [
                (top_center + top_width * 0.5, HORIZON),
                (top_center + top_width * 0.5 + shoulder * 0.2, HORIZON),
                (bottom_center + bottom_width * 0.5 + shoulder, HEIGHT),
                (bottom_center + bottom_width * 0.5, HEIGHT),
            ],
        )

        for boundary in (-1 / 3, 1 / 3):
            points = []
            for y in range(HORIZON, HEIGHT, 8):
                width = road_width_at(y)
                center = road_center_at(y)
                points.append((center + width * boundary, y))
            if len(points) > 1:
                pygame.draw.lines(surface, (205, 212, 225), False, points, 3)

        for index in range(12):
            y = HORIZON + ((index * 74 + self.road_offset) % (HEIGHT - HORIZON))
            next_y = min(HEIGHT, y + 42)
            width = road_width_at(y)
            next_width = road_width_at(next_y)
            center = road_center_at(y)
            next_center = road_center_at(next_y)
            for boundary in (-1 / 3, 1 / 3):
                x1 = center + width * boundary
                x2 = next_center + next_width * boundary
                pygame.draw.polygon(
                    surface,
                    (235, 238, 247),
                    [
                        (x1 - 3, y),
                        (x1 + 3, y),
                        (x2 + 5, next_y),
                        (x2 - 5, next_y),
                    ],
                )

    def draw_roadside(self, surface):
        for index in range(11):
            y = HORIZON + ((index * 72 + self.road_offset * 0.8) % (HEIGHT - HORIZON))
            progress = (y - HORIZON) / (HEIGHT - HORIZON)
            width = road_width_at(y)
            center = road_center_at(y)
            scale = 0.25 + progress * 0.9
            for side in (-1, 1):
                x = center + side * (width * 0.54 + 26 * progress)
                pygame.draw.line(
                    surface,
                    (102, 111, 134),
                    (int(x), int(y)),
                    (int(x), int(y - 30 * scale)),
                    max(1, int(3 * scale)),
                )
                pygame.draw.circle(
                    surface,
                    (116, 239, 255),
                    (int(x), int(y - 34 * scale)),
                    max(2, int(5 * scale)),
                )

    def draw_car(self, surface, x, y, color, scale=1.0, player=False, alpha=255):
        width = 58 * scale
        height = 112 * scale
        car = pygame.Surface((int(width + 24), int(height + 24)), pygame.SRCALPHA)
        cx, cy = car.get_width() * 0.5, car.get_height() * 0.5
        pygame.draw.ellipse(car, (0, 0, 0, 90), (cx - width * 0.48, cy - height * 0.43, width * 0.96, height * 0.86))
        wheel = max(2, int(8 * scale))
        for wx in (-width * 0.45, width * 0.45):
            for wy in (-height * 0.27, height * 0.27):
                pygame.draw.rect(
                    car,
                    (8, 10, 16),
                    (cx + wx - wheel * 0.5, cy + wy - wheel, wheel, wheel * 2),
                    border_radius=max(1, int(wheel * 0.35)),
                )
        body = [
            (cx - width * 0.38, cy - height * 0.42),
            (cx + width * 0.38, cy - height * 0.42),
            (cx + width * 0.48, cy - height * 0.14),
            (cx + width * 0.43, cy + height * 0.42),
            (cx - width * 0.43, cy + height * 0.42),
            (cx - width * 0.48, cy - height * 0.14),
        ]
        pygame.draw.polygon(car, color, body)
        pygame.draw.line(car, (255, 255, 255), (cx - width * 0.32, cy - height * 0.35), (cx + width * 0.32, cy - height * 0.35), max(1, int(2 * scale)))
        pygame.draw.polygon(
            car,
            (17, 26, 47),
            [
                (cx - width * 0.27, cy - height * 0.20),
                (cx + width * 0.27, cy - height * 0.20),
                (cx + width * 0.32, cy + height * 0.04),
                (cx - width * 0.32, cy + height * 0.04),
            ],
        )
        pygame.draw.polygon(
            car,
            (35, 58, 88),
            [
                (cx - width * 0.27, cy + height * 0.08),
                (cx + width * 0.27, cy + height * 0.08),
                (cx + width * 0.31, cy + height * 0.29),
                (cx - width * 0.31, cy + height * 0.29),
            ],
        )
        pygame.draw.rect(car, (255, 246, 174), (cx - width * 0.32, cy - height * 0.39, width * 0.16, height * 0.07), border_radius=3)
        pygame.draw.rect(car, (255, 246, 174), (cx + width * 0.16, cy - height * 0.39, width * 0.16, height * 0.07), border_radius=3)
        pygame.draw.rect(car, (255, 54, 74), (cx - width * 0.33, cy + height * 0.35, width * 0.16, height * 0.07), border_radius=3)
        pygame.draw.rect(car, (255, 54, 74), (cx + width * 0.17, cy + height * 0.35, width * 0.16, height * 0.07), border_radius=3)
        if player:
            pygame.draw.rect(car, CYAN, (cx - width * 0.1, cy - height * 0.06, width * 0.2, height * 0.33), border_radius=3)
        car.set_alpha(alpha)
        surface.blit(car, (int(x - car.get_width() * 0.5), int(y - car.get_height() * 0.5)))

    def draw_hud(self):
        panel_rect = pygame.Rect(22, 20, 390, 96)
        draw_panel(self.screen, panel_rect)
        draw_text(self.screen, "SCORE", self.fonts["tiny"], 42, 38, MUTED)
        draw_text(self.screen, f"{int(self.score):06d}", self.fonts["medium"], 42, 60, WHITE)
        draw_text(self.screen, "DISTANCE", self.fonts["tiny"], 210, 38, MUTED)
        draw_text(self.screen, f"{int(self.distance)} m", self.fonts["small"], 210, 65, WHITE)
        draw_text(self.screen, f"LVL {self.level}", self.fonts["small"], 350, 42, GOLD, "topright")

        nitro_rect = pygame.Rect(WIDTH - 330, 25, 308, 78)
        draw_panel(self.screen, nitro_rect)
        draw_text(self.screen, "NITRO", self.fonts["tiny"], WIDTH - 310, 40, MUTED)
        bar = pygame.Rect(WIDTH - 310, 68, 268, 16)
        pygame.draw.rect(self.screen, (38, 45, 68), bar, border_radius=8)
        fill = pygame.Rect(bar.x, bar.y, int(bar.width * self.nitro / 100), bar.height)
        pygame.draw.rect(self.screen, CYAN, fill, border_radius=8)

        lives_x = WIDTH - 330
        draw_text(self.screen, "LIVES", self.fonts["tiny"], lives_x, 108, MUTED)
        for index in range(3):
            color = RED if index < self.lives else (55, 62, 82)
            pygame.draw.polygon(
                self.screen,
                color,
                [
                    (lives_x + index * 36, 138),
                    (lives_x + 10 + index * 36, 128),
                    (lives_x + 20 + index * 36, 138),
                    (lives_x + 10 + index * 36, 154),
                ],
            )

        speed_rect = pygame.Rect(WIDTH - 240, HEIGHT - 84, 218, 62)
        draw_panel(self.screen, speed_rect)
        draw_text(self.screen, f"{int(self.speed)}", self.fonts["medium"], WIDTH - 218, HEIGHT - 73, WHITE)
        draw_text(self.screen, "KM/H", self.fonts["tiny"], WIDTH - 95, HEIGHT - 62, MUTED, "topright")

    def draw_menu(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((4, 7, 20, 145))
        self.screen.blit(overlay, (0, 0))
        draw_text(self.screen, "NEON", self.fonts["title"], WIDTH * 0.5, 176, CYAN, "center")
        draw_text(self.screen, "HIGHWAY", self.fonts["title"], WIDTH * 0.5, 252, WHITE, "center")
        draw_text(self.screen, "ARCADE RACING", self.fonts["small"], WIDTH * 0.5, 328, GOLD, "center")

        panel = pygame.Rect(WIDTH * 0.5 - 235, 390, 470, 168)
        draw_panel(self.screen, panel, (8, 13, 31, 225), (56, 78, 128))
        draw_text(self.screen, "ENTER  -  START RACE", self.fonts["medium"], WIDTH * 0.5, 426, WHITE, "center")
        draw_text(self.screen, "A / D  -  STEER", self.fonts["small"], WIDTH * 0.5, 476, MUTED, "center")
        draw_text(self.screen, "SHIFT  -  NITRO      P  -  PAUSE", self.fonts["small"], WIDTH * 0.5, 514, MUTED, "center")
        draw_text(self.screen, f"BEST  {self.high_score:06d}", self.fonts["small"], WIDTH * 0.5, 578, GOLD, "center")
        draw_text(self.screen, "M - MUTE", self.fonts["tiny"], WIDTH - 28, HEIGHT - 30, MUTED, "topright")

    def draw_pause(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((3, 6, 18, 185))
        self.screen.blit(overlay, (0, 0))
        draw_text(self.screen, "PAUSED", self.fonts["title"], WIDTH * 0.5, HEIGHT * 0.5 - 45, WHITE, "center")
        draw_text(self.screen, "Press P or Escape to continue", self.fonts["small"], WIDTH * 0.5, HEIGHT * 0.5 + 35, CYAN, "center")

    def draw_game_over(self):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((5, 7, 18, 210))
        self.screen.blit(overlay, (0, 0))
        draw_text(self.screen, "RACE OVER", self.fonts["title"], WIDTH * 0.5, 205, RED, "center")
        draw_text(self.screen, f"SCORE  {int(self.score):06d}", self.fonts["large"], WIDTH * 0.5, 315, WHITE, "center")
        draw_text(self.screen, f"DISTANCE  {int(self.distance)} m", self.fonts["medium"], WIDTH * 0.5, 382, MUTED, "center")
        draw_text(self.screen, f"BEST  {self.high_score:06d}", self.fonts["medium"], WIDTH * 0.5, 435, GOLD, "center")
        draw_text(self.screen, "ENTER - RACE AGAIN", self.fonts["medium"], WIDTH * 0.5, 510, CYAN, "center")

    def run(self):
        while self.running:
            dt = min(0.05, self.clock.tick(FPS) / 1000)
            self.handle_events()
            self.update(dt)
            self.draw()
        pygame.quit()


if __name__ == "__main__":
    RacingGame().run()
