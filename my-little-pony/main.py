import pygame
import random
import json
import os
import math

pygame.init()

# -------------------- GAME SETTINGS --------------------

WIDTH, HEIGHT = 1000, 700
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("My Little Pony Haven - Luna's World")

clock = pygame.time.Clock()
FPS = 60

# Colors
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
GREY = (180, 170, 170)

font = pygame.font.SysFont("comicsansms", 22)
small_font = pygame.font.SysFont("comicsansms", 17)
big_font = pygame.font.SysFont("comicsansms", 35, bold=True)
huge_font = pygame.font.SysFont("comicsansms", 45, bold=True)

# -------------------- SAVE SYSTEM --------------------

SAVE_FILE = "save.json"

default_data = {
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
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, "r") as file:
                saved = json.load(file)

            data = default_data.copy()
            data.update(saved)
            return data

        except (json.JSONDecodeError, OSError):
            pass

    return default_data.copy()


game = load_game()


def save_game():
    with open(SAVE_FILE, "w") as file:
        json.dump(game, file, indent=4)


# -------------------- GAME STATE --------------------

scene = "stable"
message = "Welcome home! Luna missed you!"
message_timer = 4

running = True
animation_time = 0

# Mini-game variables
carrots = []
player_x = WIDTH // 2
player_speed = 7
score = 0
spawn_timer = 0

# Decoration shop
shop_items = [
    {"name": "Flower Garden", "price": 30, "type": "flower"},
    {"name": "Pink Bed", "price": 45, "type": "bed"},
    {"name": "Water Fountain", "price": 60, "type": "fountain"},
    {"name": "Golden Star", "price": 80, "type": "star"},
    {"name": "Rainbow Arch", "price": 100, "type": "rainbow"},
]

# -------------------- DRAWING HELPERS --------------------


def draw_text(text, x, y, color=DARK_BROWN, selected_font=font):
    image = selected_font.render(str(text), True, color)
    screen.blit(image, (x, y))


def draw_center(text, x, y, color=DARK_BROWN,
                selected_font=font):
    image = selected_font.render(str(text), True, color)
    screen.blit(image, image.get_rect(center=(x, y)))


def draw_button(rect, text, color=PINK, text_color=DARK_BROWN):
    mouse = pygame.mouse.get_pos()

    button_color = color

    if rect.collidepoint(mouse):
        button_color = tuple(
            min(255, c + 15) for c in color
        )

    pygame.draw.rect(screen, button_color, rect, border_radius=14)
    pygame.draw.rect(screen, WHITE, rect, 2, border_radius=14)

    draw_center(text, rect.centerx, rect.centery,
                text_color, small_font)


def draw_bar(label, value, x, y, color):
    draw_text(label, x, y, DARK_BROWN, small_font)

    bar = pygame.Rect(x + 100, y + 4, 135, 15)

    pygame.draw.rect(screen, (226, 216, 207), bar,
                     border_radius=8)

    fill_width = int(135 * max(0, min(100, value)) / 100)

    if fill_width > 0:
        pygame.draw.rect(
            screen,
            color,
            (bar.x, bar.y, fill_width, bar.height),
            border_radius=8
        )

    draw_text(f"{int(value)}%", x + 243, y - 2,
              DARK_BROWN, small_font)


# -------------------- DRAW LUNA --------------------


def draw_luna(x, y, scale=1.0):
    bob = math.sin(animation_time * 3) * 5

    x = int(x)
    y = int(y + bob)

    def ellipse(color, rect):
        pygame.draw.ellipse(
            screen, color,
            pygame.Rect(
                int(rect[0]), int(rect[1]),
                int(rect[2]), int(rect[3])
            )
        )

    def circle(color, pos, radius):
        pygame.draw.circle(
            screen, color,
            (int(pos[0]), int(pos[1])),
            int(radius)
        )

    # Shadow
    ellipse((206, 180, 160),
            (x - 100*scale, y + 110*scale,
             200*scale, 24*scale))

    # Tail
    ellipse(BROWN,
            (x - 95*scale, y + 10*scale,
             60*scale, 110*scale))

    # Mane behind head
    ellipse(DARK_PINK,
            (x - 60*scale, y - 105*scale,
             115*scale, 120*scale))

    # Body
    ellipse((190, 123, 86),
            (x - 85*scale, y - 5*scale,
             175*scale, 115*scale))

    # Legs
    for lx in [-55, -15, 35, 65]:
        pygame.draw.rect(
            screen,
            (160, 95, 67),
            pygame.Rect(
                int(x + lx*scale),
                int(y + 65*scale),
                int(19*scale),
                int(75*scale)
            ),
            border_radius=8
        )

        pygame.draw.rect(
            screen, DARK_BROWN,
            pygame.Rect(
                int(x + lx*scale),
                int(y + 128*scale),
                int(19*scale),
                int(12*scale)
            ),
            border_radius=5
        )

    # Neck
    ellipse((190, 123, 86),
            (x + 25*scale, y - 90*scale,
             72*scale, 125*scale))

    # Head
    ellipse((205, 139, 98),
            (x + 15*scale, y - 130*scale,
             105*scale, 115*scale))

    # Ears
    pygame.draw.polygon(
        screen, (190, 119, 95),
        [
            (int(x + 42*scale), int(y - 112*scale)),
            (int(x + 39*scale), int(y - 165*scale)),
            (int(x + 69*scale), int(y - 124*scale))
        ]
    )

    pygame.draw.polygon(
        screen, (190, 119, 95),
        [
            (int(x + 83*scale), int(y - 118*scale)),
            (int(x + 106*scale), int(y - 155*scale)),
            (int(x + 110*scale), int(y - 105*scale))
        ]
    )

    # Forelock
    ellipse(DARK_PINK,
            (x + 18*scale, y - 145*scale,
             100*scale, 57*scale))

    ellipse(PINK,
            (x + 58*scale, y - 145*scale,
             58*scale, 47*scale))

    # Muzzle
    ellipse((235, 177, 139),
            (x + 83*scale, y - 65*scale,
             44*scale, 32*scale))

    # Eye
    circle(WHITE, (x + 91*scale, y - 96*scale),
           13*scale)

    circle(DARK_BROWN, (x + 96*scale, y - 96*scale),
           7*scale)

    circle(WHITE, (x + 98*scale, y - 100*scale),
           3*scale)

    # Nostrils
    circle(DARK_BROWN, (x + 116*scale, y - 51*scale),
           2.5*scale)

    # Smile
    pygame.draw.arc(
        screen,
        DARK_BROWN,
        pygame.Rect(
            int(x + 91*scale),
            int(y - 56*scale),
            int(25*scale),
            int(15*scale)
        ),
        math.radians(10),
        math.radians(150),
        2
    )

    # Pink flower accessory
    flower_x = x + 49*scale
    flower_y = y - 143*scale

    for angle in range(0, 360, 72):
        px = flower_x + math.cos(math.radians(angle))*9*scale
        py = flower_y + math.sin(math.radians(angle))*9*scale
        circle(PINK, (px, py), 6*scale)

    circle(GOLD, (flower_x, flower_y), 4*scale)


# -------------------- STABLE BACKGROUND --------------------


def draw_background():
    screen.fill(BG)

    # Sky / wall
    pygame.draw.rect(screen, (255, 229, 225),
                     (0, 0, WIDTH, 480))

    # Ground
    pygame.draw.rect(screen, (177, 209, 157),
                     (0, 480, WIDTH, 220))

    # Sun
    pygame.draw.circle(screen, (255, 221, 146),
                       (850, 100), 55)

    # Clouds
    for cx, cy in [(180, 105), (500, 75)]:
        pygame.draw.circle(WHITE, (cx, cy), 25)
        pygame.draw.circle(WHITE, (cx + 25, cy - 10), 30)
        pygame.draw.circle(WHITE, (cx + 55, cy), 24)

    # Stable
    pygame.draw.rect(screen, (223, 173, 147),
                     (60, 240, 880, 240),
                     border_radius=18)

    pygame.draw.rect(screen, (165, 111, 93),
                     (60, 240, 880, 18))

    pygame.draw.rect(screen, (246, 215, 195),
                     (80, 270, 840, 210))

    # Stable sign
    pygame.draw.rect(screen, (151, 98, 75),
                     (370, 220, 260, 65),
                     border_radius=12)

    pygame.draw.rect(screen, (255, 230, 207),
                     (377, 227, 246, 51),
                     border_radius=10)

    draw_center("LUNA'S STABLE", 500, 253,
                DARK_BROWN, font)

    # Fence
    for fx in range(0, WIDTH, 130):
        pygame.draw.rect(screen, WHITE,
                         (fx, 535, 12, 85),
                         border_radius=5)

    pygame.draw.rect(screen, WHITE,
                     (0, 550, WIDTH, 12),
                     border_radius=5)

    pygame.draw.rect(screen, WHITE,
                     (0, 590, WIDTH, 12),
                     border_radius=5)

    # Flowers
    for fx in range(35, WIDTH, 85):
        pygame.draw.circle(PINK, (fx, 625), 6)
        pygame.draw.circle(GOLD, (fx, 625), 3)


def draw_decorations():
    for item in game["decorations"]:
        if item == "Flower Garden":
            for fx in [130, 190, 800, 860]:
                pygame.draw.circle(GOLD, (fx, 610), 8)
                pygame.draw.circle(PINK, (fx, 610), 5)

        elif item == "Pink Bed":
            pygame.draw.rect(screen, PINK,
                             (700, 410, 130, 65),
                             border_radius=18)

        elif item == "Water Fountain":
            pygame.draw.circle(BLUE, (130, 455), 30)
            pygame.draw.circle(WHITE, (130, 445), 12)

        elif item == "Golden Star":
            draw_center("*", 840, 330, GOLD, huge_font)

        elif item == "Rainbow Arch":
            pygame.draw.arc(
                screen, PINK,
                pygame.Rect(110, 320, 180, 150),
                math.pi, 2 * math.pi, 9
            )
            pygame.draw.arc(
                screen, GOLD,
                pygame.Rect(125, 335, 150, 130),
                math.pi, 2 * math.pi, 9
            )


def draw_stable():
    draw_background()
    draw_decorations()

    draw_luna(465, 410, 1.0)

    # Top panel
    pygame.draw.rect(screen, CREAM,
                     (15, 12, 970, 160),
                     border_radius=20)

    pygame.draw.rect(screen, WHITE,
                     (15, 12, 970, 160), 3,
                     border_radius=20)

    draw_text("LUNA'S LITTLE WORLD", 35, 22,
              DARK_PINK, big_font)

    draw_text(f"Coins: {game['coins']}", 810, 30,
              GOLD, font)

    draw_bar("Hunger", game["hunger"], 40, 82, GOLD)
    draw_bar("Happiness", game["happiness"], 40, 113, PINK)
    draw_bar("Cleanliness", game["cleanliness"], 510, 82, BLUE)
    draw_bar("Energy", game["energy"], 510, 113, GREEN)

    draw_center(message, WIDTH//2, 195,
                DARK_PINK, small_font)

    # Buttons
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


# -------------------- PET ACTIONS --------------------


def notify(text):
    global message, message_timer
    message = text
    message_timer = 3


def increase_stat(stat, amount):
    game[stat] = min(100, game[stat] + amount)


def feed():
    if game["hunger"] >= 100:
        notify("Luna is already full!")
        return

    game["hunger"] = min(100, game["hunger"] + 25)
    game["happiness"] = min(100, game["happiness"] + 5)
    game["coins"] = max(0, game["coins"] - 3)

    notify("Yummy! Luna loves her carrots!")


def brush():
    increase_stat("cleanliness", 30)
    increase_stat("happiness", 8)
    notify("Luna looks so beautiful!")


def play():
    if game["energy"] < 15:
        notify("Luna is tired. Let her sleep!")
        return

    increase_stat("happiness", 20)
    game["energy"] = max(0, game["energy"] - 15)

    notify("Yay! Luna loves playing with you!")


def sleep():
    increase_stat("energy", 35)
    increase_stat("happiness", 5)
    notify("Sweet dreams, little Luna!")


# -------------------- DECORATION SHOP --------------------


def draw_shop():
    screen.fill((255, 235, 230))

    draw_center("LUNA'S DECORATION SHOP",
                WIDTH//2, 70, DARK_PINK, big_font)

    draw_center(
        f"Your coins: {game['coins']}",
        WIDTH//2, 120, GOLD, font
    )

    for i, item in enumerate(shop_items):
        y = 170 + i * 90

        rect = pygame.Rect(180, y, 640, 70)

        pygame.draw.rect(screen, CREAM, rect,
                         border_radius=14)

        draw_text(item["name"], 210, y + 20)

        owned = item["name"] in game["decorations"]

        if owned:
            draw_text("OWNED", 650, y + 22,
                      DARK_GREEN, small_font)
        else:
            draw_text(f"{item['price']} coins",
                      610, y + 22, GOLD, small_font)

            draw_button(
                pygame.Rect(730, y + 13, 75, 45),
                "Buy", GREEN
            )

    draw_button(pygame.Rect(30, 620, 130, 50),
                "Back", PINK)


def buy_item(index):
    item = shop_items[index]

    if item["name"] in game["decorations"]:
        notify("You already own this decoration!")
        return

    if game["coins"] < item["price"]:
        notify("Not enough coins! Play a mini-game.")
        return

    game["coins"] -= item["price"]
    game["decorations"].append(item["name"])

    notify(f"You bought {item['name']}!")


# -------------------- CARROT CATCH MINI-GAME --------------------


def start_minigame():
    global scene, carrots, score, player_x, spawn_timer

    if game["energy"] < 10:
        notify("Luna needs some rest first!")
        return

    scene = "minigame"
    carrots = []
    score = 0
    player_x = WIDTH // 2
    spawn_timer = 0


def draw_minigame():
    screen.fill((192, 222, 244))

    draw_center("CARROT CATCH!", WIDTH//2, 55,
                DARK_PINK, big_font)

    draw_center("Move with LEFT and RIGHT arrow keys!",
                WIDTH//2, 100, DARK_BROWN, small_font)

    draw_text(f"Carrots: {score}", 30, 30,
              DARK_BROWN, font)

    # Ground
    pygame.draw.rect(screen, GREEN,
                     (0, 600, WIDTH, 100))

    # Player basket
    pygame.draw.ellipse(
        screen, (181, 115, 73),
        (player_x - 45, 545, 90, 55)
    )

    pygame.draw.arc(
        screen, DARK_BROWN,
        pygame.Rect(player_x - 30, 520, 60, 55),
        0, math.pi, 4
    )

    # Falling carrots
    for carrot in carrots:
        pygame.draw.ellipse(
            (240, 135, 70),
            (int(carrot["x"]), int(carrot["y"]), 20, 30)
        )

        pygame.draw.polygon(
            GREEN,
            [
                (int(carrot["x"] + 10), int(carrot["y"])),
                (int(carrot["x"] + 3), int(carrot["y"] - 10)),
                (int(carrot["x"] + 15), int(carrot["y"] - 7))
            ]
        )

    draw_button(
        pygame.Rect(20, 625, 130, 50),
        "Exit", PINK
    )


def update_minigame(dt):
    global score, spawn_timer

    keys = pygame.key.get_pressed()

    if keys[pygame.K_LEFT]:
        move = player_speed
        globals()["player_x"] = max(
            45, player_x - move
        )

    if keys[pygame.K_RIGHT]:
        globals()["player_x"] = min(
            WIDTH - 45, player_x + player_speed
        )

    spawn_timer += dt

    if spawn_timer > 0.75:
        carrots.append({
            "x": random.randint(30, WIDTH - 50),
            "y": -30
        })
        spawn_timer = 0

    for carrot in carrots[:]:
        carrot["y"] += 260 * dt

        carrot_rect = pygame.Rect(
            int(carrot["x"]), int(carrot["y"]), 20, 30
        )

        basket_rect = pygame.Rect(
            player_x - 45, 545, 90, 55
        )

        if carrot_rect.colliderect(basket_rect):
            carrots.remove(carrot)
            score += 1

        elif carrot["y"] > HEIGHT:
            carrots.remove(carrot)


# -------------------- MAIN GAME LOOP --------------------


last_decay = 0

while running:

    dt = clock.tick(FPS) / 1000
    animation_time += dt

    if message_timer > 0:
        message_timer -= dt
    else:
        message = "Luna is happy to see you!"

    # Slowly decrease pet needs during play
    last_decay += dt

    if last_decay >= 20:
        if scene == "stable":
            game["hunger"] = max(0, game["hunger"] - 1)
            game["happiness"] = max(0, game["happiness"] - 1)
            game["cleanliness"] = max(0, game["cleanliness"] - 1)
            game["energy"] = max(0, game["energy"] - 1)

        last_decay = 0

    if scene == "minigame":
        update_minigame(dt)

    # -------------------- EVENTS --------------------

    for event in pygame.event.get():

        if event.type == pygame.QUIT:
            save_game()
            running = False

        if event.type == pygame.MOUSEBUTTONDOWN:

            mx, my = event.pos

            if scene == "stable":

                if pygame.Rect(30, 625, 130, 55).collidepoint(mx, my):
                    feed()

                elif pygame.Rect(175, 625, 130, 55).collidepoint(mx, my):
                    brush()

                elif pygame.Rect(320, 625, 130, 55).collidepoint(mx, my):
                    play()

                elif pygame.Rect(465, 625, 130, 55).collidepoint(mx, my):
                    sleep()

                elif pygame.Rect(610, 625, 165, 55).collidepoint(mx, my):
                    start_minigame()

                elif pygame.Rect(790, 625, 175, 55).collidepoint(mx, my):
                    scene = "shop"

            elif scene == "shop":

                if pygame.Rect(30, 620, 130, 50).collidepoint(mx, my):
                    scene = "stable"

                for i in range(len(shop_items)):
                    y = 170 + i * 90

                    buy_rect = pygame.Rect(
                        730, y + 13, 75, 45
                    )

                    if buy_rect.collidepoint(mx, my):
                        buy_item(i)

            elif scene == "minigame":

                if pygame.Rect(20, 625, 130, 50).collidepoint(mx, my):

                    game["coins"] += score * 3
                    game["happiness"] = min(
                        100, game["happiness"] + 10
                    )
                    game["energy"] = max(
                        0, game["energy"] - 10
                    )
                    game["total_games"] += 1

                    notify(
                        f"Great job! You earned {score * 3} coins!"
                    )

                    scene = "stable"

    # -------------------- DRAW SCENES --------------------

    if scene == "stable":
        draw_stable()

    elif scene == "shop":
        draw_shop()

    elif scene == "minigame":
        draw_minigame()

    pygame.display.flip()

    # Autosave
    if pygame.time.get_ticks() % 5000 < 20:
        save_game()


save_game()
pygame.quit()
