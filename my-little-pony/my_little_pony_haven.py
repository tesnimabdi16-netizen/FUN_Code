import pygame
import random
import json
import os
import math

# ===========================================================
# MY LITTLE PONY HAVEN - LUNA'S WORLD
# A cozy horse-care game made with Python and Pygame.
# ============================================================

pygame.init()

WIDTH, HEIGHT = 1000, 700
FPS = 60
SAVE_FILE = "save.json"

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("My Little Pony Haven - Luna's World")
clock = pygame.time.Clock()

# ------------------------------ COLORS ------------------------------

BG = (255, 239, 232)
CREAM = (255, 250, 239)
PINK = (247, 190, 204)
DARK_PINK = (207, 112, 145)
BROWN = (130, 82, 63)
DARK_BROWN = (83, 53, 45)
WHITE = (255, 255, 255)
GREEN = (151, 194, 139)
DARK_GREEN = (88, 139, 103)
GOLD = (242, 190, 83)
BLUE = (174, 211, 235)
LIGHT_BLUE = (220, 239, 250)
GROUND = (177, 209, 157)
WOOD = (223, 173, 147)
DARK_WOOD = (165, 111, 93)

font = pygame.font.SysFont("comicsansms", 22)
small_font = pygame.font.SysFont("comicsansms", 17)
tiny_font = pygame.font.SysFont("comicsansms", 14)
big_font = pygame.font.SysFont("comicsansms", 35, bold=True)
huge_font = pygame.font.SysFont("comicsansms", 45, bold=True)

# ------------------------------ SAVE DATA ------------------------------

DEFAULT_DATA = {
    "name": "Luna",
    "coins": 100,
    "hunger": 85,
    "happiness": 85,
    "cleanliness": 85,
    "energy": 85,
    "decorations": [],
    "total_games": 0
}


def load_game():
    """Load saved progress, or start a new game if no save exists."""
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, "r", encoding="utf-8") as file:
                saved = json.load(file)

            data = DEFAULT_DATA.copy()
            if isinstance(saved, dict):
                data.update(saved)

            # Keep saved values safe and within expected ranges.
            for stat in ("hunger", "happiness", "cleanliness", "energy"):
                data[stat] = max(0, min(100, int(data.get(stat, 85))))

            data["coins"] = max(0, int(data.get("coins", 100)))
            if not isinstance(data.get("decorations"), list):
                data["decorations"] = []

            return data

        except (OSError, json.JSONDecodeError, TypeError, ValueError):
            print("Could not read save file. Starting a new game.")

    return DEFAULT_DATA.copy()


game = load_game()


def save_game():
    """Save progress safely."""
    try:
        with open(SAVE_FILE, "w", encoding="utf-8") as file:
            json.dump(game, file, indent=4)
    except OSError as error:
        print(f"Could not save the game: {error}")


# ------------------------------ GAME STATE ------------------------------

scene = "stable"
running = True
animation_time = 0.0
message = f"Welcome home! {game['name']} missed you!"
message_timer = 4.0
decay_timer = 0.0
autosave_timer = 0.0

carrots = []
player_x = WIDTH // 2
player_speed = 430
score = 0
spawn_timer = 0.0
minigame_time = 30.0
minigame_finished = False

shop_items = [
    {"name": "Flower Garden", "price": 30},
    {"name": "Pink Bed", "price": 45},
    {"name": "Water Fountain", "price": 60},
    {"name": "Golden Star", "price": 80},
    {"name": "Rainbow Arch", "price": 100},
]

# ------------------------------ HELPER FUNCTIONS ------------------------------


def draw_text(text, x, y, color=DARK_BROWN, selected_font=font):
    image = selected_font.render(str(text), True, color)
    screen.blit(image, (int(x), int(y)))


def draw_center(text, x, y, color=DARK_BROWN, selected_font=font):
    image = selected_font.render(str(text), True, color)
    screen.blit(image, image.get_rect(center=(int(x), int(y))))


def draw_button(rect, text, color=PINK, text_color=DARK_BROWN):
    button_color = color
    if rect.collidepoint(pygame.mouse.get_pos()):
        button_color = tuple(min(255, channel + 15) for channel in color)

    pygame.draw.rect(screen, button_color, rect, border_radius=14)
    pygame.draw.rect(screen, WHITE, rect, 2, border_radius=14)
    draw_center(text, rect.centerx, rect.centery, text_color, small_font)


def notify(text, duration=3.0):
    global message, message_timer
    message = text
    message_timer = duration


def clamp_stat(stat, amount):
    game[stat] = max(0, min(100, game[stat] + amount))


def draw_bar(label, value, x, y, color):
    draw_text(label, x, y, DARK_BROWN, small_font)

    bar_rect = pygame.Rect(x + 100, y + 4, 135, 15)
    pygame.draw.rect(screen, (226, 216, 207), bar_rect, border_radius=8)

    fill_width = int(bar_rect.width * max(0, min(100, value)) / 100)
    if fill_width > 0:
        fill_rect = pygame.Rect(bar_rect.x, bar_rect.y, fill_width, bar_rect.height)
        pygame.draw.rect(screen, color, fill_rect, border_radius=8)

    draw_text(f"{int(value)}%", x + 243, y - 2, DARK_BROWN, small_font)


# ------------------------------ DRAW LUNA ------------------------------


def draw_luna(x, y, scale=1.0):
    """Draw Luna using Pygame shapes. No external image files needed."""
    bob = math.sin(animation_time * 3) * 4
    x = float(x)
    y = float(y + bob)

    def ellipse(color, rect):
        px, py, width, height = rect
        pygame.draw.ellipse(
            screen, color,
            pygame.Rect(
                round(px), round(py),
                max(1, round(width)), max(1, round(height))
            )
        )

    def circle(color, pos, radius):
        pygame.draw.circle(
            screen, color,
            (round(pos[0]), round(pos[1])),
            max(1, round(radius))
        )

    coat = (190, 123, 86)
    coat_light = (205, 143, 103)
    muzzle_color = (235, 177, 143)

    # Shadow
    ellipse((206, 180, 160),
            (x - 100 * scale, y + 110 * scale, 200 * scale, 24 * scale))

    # Tail and mane behind the body
    ellipse(BROWN, (x - 95 * scale, y + 10 * scale, 60 * scale, 110 * scale))
    ellipse(DARK_PINK, (x - 60 * scale, y - 105 * scale, 115 * scale, 120 * scale))

    # Body
    ellipse(coat, (x - 85 * scale, y - 5 * scale, 175 * scale, 115 * scale))

    # Legs and hooves
    for leg_x in (-55, -15, 35, 65):
        pygame.draw.rect(
            screen, coat_light,
            pygame.Rect(
                round(x + leg_x * scale), round(y + 65 * scale),
                max(1, round(19 * scale)), max(1, round(75 * scale))
            ),
            border_radius=max(1, round(8 * scale))
        )
        pygame.draw.rect(
            screen, DARK_BROWN,
            pygame.Rect(
                round(x + leg_x * scale), round(y + 128 * scale),
                max(1, round(19 * scale)), max(1, round(12 * scale))
            ),
            border_radius=max(1, round(5 * scale))
        )

    # Neck and head
    ellipse(coat, (x + 25 * scale, y - 90 * scale, 72 * scale, 125 * scale))
    ellipse(coat_light, (x + 15 * scale, y - 130 * scale, 105 * scale, 115 * scale))

    # Ears
    pygame.draw.polygon(
        screen, coat,
        [
            (round(x + 42 * scale), round(y - 112 * scale)),
            (round(x + 39 * scale), round(y - 165 * scale)),
            (round(x + 69 * scale), round(y - 124 * scale)),
        ]
    )
    pygame.draw.polygon(
        screen, coat,
        [
            (round(x + 83 * scale), round(y - 118 * scale)),
            (round(x + 106 * scale), round(y - 155 * scale)),
            (round(x + 110 * scale), round(y - 105 * scale)),
        ]
    )

    # Pink forelock
    ellipse(DARK_PINK, (x + 18 * scale, y - 145 * scale, 100 * scale, 57 * scale))
    ellipse(PINK, (x + 58 * scale, y - 145 * scale, 58 * scale, 47 * scale))

    # Muzzle, eye, nostril and smile
    ellipse(muzzle_color, (x + 83 * scale, y - 65 * scale, 44 * scale, 32 * scale))
    circle(WHITE, (x + 91 * scale, y - 96 * scale), 13 * scale)
    circle(DARK_BROWN, (x + 96 * scale, y - 96 * scale), 7 * scale)
    circle(WHITE, (x + 98 * scale, y - 100 * scale), 3 * scale)
    circle(DARK_BROWN, (x + 116 * scale, y - 51 * scale), 2.5 * scale)

    pygame.draw.arc(
        screen, DARK_BROWN,
        pygame.Rect(
            round(x + 91 * scale), round(y - 56 * scale),
            max(1, round(25 * scale)), max(1, round(15 * scale))
        ),
        math.radians(10), math.radians(150), max(1, round(2 * scale))
    )

    # Little flower in her mane
    flower_x = x + 49 * scale
    flower_y = y - 143 * scale
    for angle in range(0, 360, 72):
        px = flower_x + math.cos(math.radians(angle)) * 9 * scale
        py = flower_y + math.sin(math.radians(angle)) * 9 * scale
        circle(PINK, (px, py), 6 * scale)
    circle(GOLD, (flower_x, flower_y), 4 * scale)


# ------------------------------ STABLE SCENE ------------------------------


def draw_background():
    screen.fill(BG)

    # Sky and grass
    pygame.draw.rect(screen, (255, 229, 225), (0, 0, WIDTH, 480))
    pygame.draw.rect(screen, GROUND, (0, 480, WIDTH, 220))
    pygame.draw.circle(screen, (255, 221, 146), (850, 100), 55)

    # Clouds: every draw call starts with the target surface.
    for cx, cy in ((180, 105), (500, 75)):
        pygame.draw.circle(screen, WHITE, (cx, cy), 25)
        pygame.draw.circle(screen, WHITE, (cx + 25, cy - 10), 30)
        pygame.draw.circle(screen, WHITE, (cx + 55, cy), 24)

    # Stable walls
    pygame.draw.rect(screen, WOOD, (60, 240, 880, 240), border_radius=18)
    pygame.draw.rect(screen, DARK_WOOD, (60, 240, 880, 18))
    pygame.draw.rect(screen, (246, 215, 195), (80, 270, 840, 210))

    # Stable sign
    pygame.draw.rect(screen, (151, 98, 75), (370, 220, 260, 65), border_radius=12)
    pygame.draw.rect(screen, (255, 230, 207), (377, 227, 246, 51), border_radius=10)
    draw_center("LUNA'S STABLE", 500, 253, DARK_BROWN, font)

    # Fence
    for fence_x in range(0, WIDTH, 130):
        pygame.draw.rect(screen, WHITE, (fence_x, 535, 12, 85), border_radius=5)
    pygame.draw.rect(screen, WHITE, (0, 550, WIDTH, 12), border_radius=5)
    pygame.draw.rect(screen, WHITE, (0, 590, WIDTH, 12), border_radius=5)

    # Small flowers in the grass
    for flower_x in range(35, WIDTH, 85):
        pygame.draw.circle(screen, PINK, (flower_x, 625), 6)
        pygame.draw.circle(screen, GOLD, (flower_x, 625), 3)


def draw_decorations():
    for item in game["decorations"]:
        if item == "Flower Garden":
            for flower_x in (130, 190, 800, 860):
                pygame.draw.circle(screen, GOLD, (flower_x, 610), 8)
                pygame.draw.circle(screen, PINK, (flower_x, 610), 5)

        elif item == "Pink Bed":
            pygame.draw.rect(screen, PINK, (700, 410, 130, 65), border_radius=18)
            pygame.draw.rect(screen, WHITE, (713, 416, 45, 24), border_radius=10)

        elif item == "Water Fountain":
            pygame.draw.circle(screen, BLUE, (130, 455), 30)
            pygame.draw.circle(screen, WHITE, (130, 445), 12)
            pygame.draw.circle(screen, DARK_GREEN, (130, 455), 30, 3)

        elif item == "Golden Star":
            draw_center("★", 840, 330, GOLD, huge_font)

        elif item == "Rainbow Arch":
            pygame.draw.arc(screen, PINK, pygame.Rect(110, 320, 180, 150),
                            math.pi, 2 * math.pi, 9)
            pygame.draw.arc(screen, GOLD, pygame.Rect(125, 335, 150, 130),
                            math.pi, 2 * math.pi, 9)


def draw_stable():
    draw_background()
    draw_decorations()
    draw_luna(465, 410, 1.0)

    # Status panel
    pygame.draw.rect(screen, CREAM, (15, 12, 970, 160), border_radius=20)
    pygame.draw.rect(screen, WHITE, (15, 12, 970, 160), 3, border_radius=20)

    draw_text("LUNA'S LITTLE WORLD", 35, 22, DARK_PINK, big_font)
    draw_text(f"Coins: {game['coins']}", 810, 30, GOLD, font)

    draw_bar("Hunger", game["hunger"], 40, 82, GOLD)
    draw_bar("Happiness", game["happiness"], 40, 113, PINK)
    draw_bar("Cleanliness", game["cleanliness"], 510, 82, BLUE)
    draw_bar("Energy", game["energy"], 510, 113, GREEN)

    draw_center(message, WIDTH // 2, 195, DARK_PINK, small_font)

    buttons = [
        (pygame.Rect(30, 625, 130, 55), "Feed"),
        (pygame.Rect(175, 625, 130, 55), "Brush"),
        (pygame.Rect(320, 625, 130, 55), "Play"),
        (pygame.Rect(465, 625, 130, 55), "Sleep"),
        (pygame.Rect(610, 625, 165, 55), "Mini Game"),
        (pygame.Rect(790, 625, 175, 55), "Decorate"),
    ]
    for rect, label in buttons:
        draw_button(rect, label)


# ------------------------------ PET ACTIONS ------------------------------


def feed():
    if game["hunger"] >= 100:
        notify("Luna is already full!")
        return
    if game["coins"] < 3:
        notify("You need 3 coins to buy carrots.")
        return

    game["coins"] -= 3
    clamp_stat("hunger", 25)
    clamp_stat("happiness", 5)
    notify("Yummy! Luna loves her carrots!")


def brush():
    clamp_stat("cleanliness", 30)
    clamp_stat("happiness", 8)
    notify("Luna looks so beautiful!")


def play_with_luna():
    if game["energy"] < 15:
        notify("Luna is tired. Let her sleep first!")
        return
    clamp_stat("happiness", 20)
    clamp_stat("energy", -15)
    notify("Yay! Luna loves playing with you!")


def let_luna_sleep():
    clamp_stat("energy", 35)
    clamp_stat("happiness", 5)
    notify("Sweet dreams, little Luna!")


# ------------------------------ DECORATION SHOP ------------------------------


def draw_shop():
    screen.fill((255, 235, 230))
    draw_center("LUNA'S DECORATION SHOP", WIDTH // 2, 65, DARK_PINK, big_font)
    draw_center(f"Your coins: {game['coins']}", WIDTH // 2, 112, GOLD, font)
    draw_text("Make Luna's stable feel like home!", 330, 135, DARK_BROWN, small_font)

    for index, item in enumerate(shop_items):
        y = 175 + index * 82
        row_rect = pygame.Rect(160, y, 680, 65)
        pygame.draw.rect(screen, CREAM, row_rect, border_radius=14)

        draw_text(item["name"], 185, y + 19)
        if item["name"] in game["decorations"]:
            draw_text("OWNED ✓", 680, y + 21, DARK_GREEN, small_font)
        else:
            draw_text(f"{item['price']} coins", 620, y + 21, GOLD, small_font)
            draw_button(pygame.Rect(745, y + 10, 78, 45), "Buy", GREEN)

    draw_button(pygame.Rect(30, 620, 130, 50), "Back", PINK)


def buy_item(index):
    item = shop_items[index]
    if item["name"] in game["decorations"]:
        notify("You already own this decoration!")
    elif game["coins"] < item["price"]:
        notify("Not enough coins! Play the mini-game.")
    else:
        game["coins"] -= item["price"]
        game["decorations"].append(item["name"])
        save_game()
        notify(f"You bought {item['name']}!")


# ------------------------------ CARROT CATCH MINI-GAME ------------------------------


def start_minigame():
    global scene, carrots, score, player_x, spawn_timer
    global minigame_time, minigame_finished

    if game["energy"] < 10:
        notify("Luna needs some rest before playing!")
        return

    scene = "minigame"
    carrots = []
    score = 0
    player_x = WIDTH // 2
    spawn_timer = 0.0
    minigame_time = 30.0
    minigame_finished = False


def finish_minigame():
    global scene, minigame_finished
    if minigame_finished:
        return

    minigame_finished = True
    reward = score * 3
    game["coins"] += reward
    clamp_stat("happiness", 10)
    clamp_stat("energy", -10)
    game["total_games"] += 1
    notify(f"Great job! You earned {reward} coins!")
    save_game()
    scene = "stable"


def draw_carrot(x, y):
    # Carrot body
    pygame.draw.ellipse(screen, (240, 135, 70), (round(x), round(y), 20, 30))
    # Green leaves
    pygame.draw.polygon(
        screen, GREEN,
        [
            (round(x + 10), round(y + 2)),
            (round(x + 2), round(y - 9)),
            (round(x + 9), round(y - 6)),
            (round(x + 16), round(y - 10)),
        ]
    )


def draw_minigame():
    screen.fill(LIGHT_BLUE)
    draw_center("CARROT CATCH!", WIDTH // 2, 55, DARK_PINK, big_font)
    draw_center("Move with the LEFT and RIGHT arrow keys",
                WIDTH // 2, 100, DARK_BROWN, small_font)

    draw_text(f"Carrots: {score}", 30, 30, DARK_BROWN, font)
    draw_text(f"Time: {max(0, math.ceil(minigame_time))}", 850, 30, DARK_BROWN, font)

    pygame.draw.rect(screen, GROUND, (0, 600, WIDTH, 100))

    # Basket
    basket_rect = pygame.Rect(round(player_x - 45), 545, 90, 55)
    pygame.draw.ellipse(screen, (181, 115, 73), basket_rect)
    pygame.draw.arc(screen, DARK_BROWN, pygame.Rect(player_x - 30, 520, 60, 55),
                    0, math.pi, 4)

    for carrot in carrots:
        draw_carrot(carrot["x"], carrot["y"])

    draw_button(pygame.Rect(20, 625, 130, 50), "Finish", PINK)


def update_minigame(dt):
    global player_x, spawn_timer, minigame_time

    keys = pygame.key.get_pressed()
    if keys[pygame.K_LEFT]:
        player_x -= player_speed * dt
    if keys[pygame.K_RIGHT]:
        player_x += player_speed * dt

    player_x = max(45, min(WIDTH - 45, player_x))

    minigame_time -= dt
    if minigame_time <= 0:
        finish_minigame()
        return

    spawn_timer += dt
    if spawn_timer >= 0.75:
        carrots.append({
            "x": random.randint(30, WIDTH - 50),
            "y": -30.0
        })
        spawn_timer = 0.0

    basket_rect = pygame.Rect(round(player_x - 45), 545, 90, 55)

    for carrot in carrots[:]:
        carrot["y"] += 260 * dt
        carrot_rect = pygame.Rect(
            round(carrot["x"]), round(carrot["y"]), 20, 30
        )

        if carrot_rect.colliderect(basket_rect):
            carrots.remove(carrot)
            # Every caught carrot adds one point.
            global_score_increment()
        elif carrot["y"] > HEIGHT:
            carrots.remove(carrot)


def global_score_increment():
    global score
    score += 1


# ------------------------------ MAIN LOOP ------------------------------

while running:
    dt = min(clock.tick(FPS) / 1000.0, 0.05)
    animation_time += dt

    if message_timer > 0:
        message_timer -= dt
    else:
        message = f"{game['name']} is happy to see you!"

    # Pet needs slowly decrease while the player is in the stable.
    decay_timer += dt
    if decay_timer >= 25:
        if scene == "stable":
            for stat in ("hunger", "happiness", "cleanliness", "energy"):
                clamp_stat(stat, -1)
        decay_timer = 0.0

    # Autosave every 10 seconds.
    autosave_timer += dt
    if autosave_timer >= 10:
        save_game()
        autosave_timer = 0.0

    if scene == "minigame":
        update_minigame(dt)

    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            save_game()
            running = False

        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            if scene == "minigame":
                finish_minigame()
            elif scene == "shop":
                scene = "stable"

        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mouse_x, mouse_y = event.pos

            if scene == "stable":
                if pygame.Rect(30, 625, 130, 55).collidepoint(mouse_x, mouse_y):
                    feed()
                elif pygame.Rect(175, 625, 130, 55).collidepoint(mouse_x, mouse_y):
                    brush()
                elif pygame.Rect(320, 625, 130, 55).collidepoint(mouse_x, mouse_y):
                    play_with_luna()
                elif pygame.Rect(465, 625, 130, 55).collidepoint(mouse_x, mouse_y):
                    let_luna_sleep()
                elif pygame.Rect(610, 625, 165, 55).collidepoint(mouse_x, mouse_y):
                    start_minigame()
                elif pygame.Rect(790, 625, 175, 55).collidepoint(mouse_x, mouse_y):
                    scene = "shop"

            elif scene == "shop":
                if pygame.Rect(30, 620, 130, 50).collidepoint(mouse_x, mouse_y):
                    scene = "stable"
                else:
                    for index in range(len(shop_items)):
                        y = 175 + index * 82
                        buy_rect = pygame.Rect(745, y + 10, 78, 45)
                        if buy_rect.collidepoint(mouse_x, mouse_y):
                            buy_item(index)
                            break

            elif scene == "minigame":
                if pygame.Rect(20, 625, 130, 50).collidepoint(mouse_x, mouse_y):
                    finish_minigame()

    # Draw current scene.
    if scene == "stable":
        draw_stable()
    elif scene == "shop":
        draw_shop()
    elif scene == "minigame":
        draw_minigame()

    pygame.display.flip()

save_game()
pygame.quit()
