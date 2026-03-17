import pygame
import random
import math
import json
from pathlib import Path

# ------------- CONFIG -------------

WIDTH, HEIGHT = 800, 900
FPS = 60

BG_COLOR = (5, 5, 15)
PLAYER_COLOR = (80, 220, 255)
ENEMY_COLOR = (255, 80, 120)
BULLET_COLOR = (255, 240, 120)
ENEMY_BULLET_COLOR = (255, 120, 80)
PARTICLE_COLORS = [(255, 255, 255), (255, 200, 100), (150, 200, 255)]

SAVE_PATH = Path("meta_save.json")

# ------------- META PROGRESSION -------------

def load_meta():
    if SAVE_PATH.exists():
        try:
            return json.load(open(SAVE_PATH, "r"))
        except Exception:
            pass
    return {
        "currency": 0,
        "permanent_damage_mult": 1.0,
        "permanent_hp_bonus": 0,
    }

def save_meta(meta):
    try:
        json.dump(meta, open(SAVE_PATH, "w"))
    except Exception:
        pass

# ------------- UTILS -------------

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

# ------------- CORE CLASSES -------------

class Particle:
    def __init__(self, pos, vel, radius, color, lifetime):
        self.pos = pygame.Vector2(pos)
        self.vel = pygame.Vector2(vel)
        self.radius = radius
        self.color = color
        self.lifetime = lifetime
        self.age = 0

    def update(self, dt):
        self.age += dt
        self.pos += self.vel * dt
        self.vel *= 0.98
        self.radius *= 0.98

    def draw(self, surf, camera_offset):
        if self.age < self.lifetime and self.radius > 0:
            alpha = max(0, 255 * (1 - self.age / self.lifetime))
            s = pygame.Surface((self.radius * 2, self.radius * 2), pygame.SRCALPHA)
            pygame.draw.circle(s, (*self.color, int(alpha)), (self.radius, self.radius), int(self.radius))
            surf.blit(s, (self.pos.x - self.radius + camera_offset[0],
                          self.pos.y - self.radius + camera_offset[1]))

    @property
    def dead(self):
        return self.age >= self.lifetime or self.radius <= 0


class ScreenShake:
    def __init__(self):
        self.timer = 0
        self.intensity = 0

    def trigger(self, intensity=8, duration=0.2):
        self.intensity = max(self.intensity, intensity)
        self.timer = max(self.timer, duration)

    def update(self, dt):
        self.timer = max(0, self.timer - dt)
        if self.timer <= 0:
            self.intensity = 0

    def get_offset(self):
        if self.timer <= 0 or self.intensity <= 0:
            return (0, 0)
        return (random.uniform(-self.intensity, self.intensity),
                random.uniform(-self.intensity, self.intensity))


class Stats:
    def __init__(self, meta):
        self.level = 1
        self.xp = 0
        self.xp_to_next = 50

        base_hp = 100 + meta["permanent_hp_bonus"]
        self.max_hp = base_hp
        self.hp = base_hp

        self.base_damage = 12
        self.damage_mult = meta["permanent_damage_mult"]
        self.fire_rate = 4.0  # shots per second
        self.move_speed = 320
        self.bullet_speed = 700

    @property
    def damage(self):
        return self.base_damage * self.damage_mult

    def add_xp(self, amount):
        self.xp += amount
        leveled = False
        while self.xp >= self.xp_to_next:
            self.xp -= self.xp_to_next
            self.level += 1
            self.xp_to_next = int(self.xp_to_next * 1.4)
            self.max_hp += 10
            self.hp = self.max_hp
            self.base_damage += 2
            self.fire_rate += 0.25
            self.move_speed += 10
            leveled = True
        return leveled


class Bullet(pygame.sprite.Sprite):
    def __init__(self, x, y, vx, vy, damage, friendly=True, color=(255, 255, 0)):
        super().__init__()
        self.image = pygame.Surface((4, 12), pygame.SRCALPHA)
        pygame.draw.rect(self.image, color, (0, 0, 4, 12), border_radius=2)
        self.rect = self.image.get_rect(center=(x, y))
        self.vel = pygame.Vector2(vx, vy)
        self.damage = damage
        self.friendly = friendly

    def update(self, dt):
        self.rect.x += self.vel.x * dt
        self.rect.y += self.vel.y * dt
        if self.rect.bottom < -50 or self.rect.top > HEIGHT + 50 or \
           self.rect.right < -50 or self.rect.left > WIDTH + 50:
            self.kill()


class Player(pygame.sprite.Sprite):
    def __init__(self, stats, bullets_group):
        super().__init__()
        self.base_image = pygame.Surface((40, 40), pygame.SRCALPHA)
        pygame.draw.polygon(self.base_image, PLAYER_COLOR, [(20, 0), (0, 40), (40, 40)])
        self.image = self.base_image.copy()
        self.rect = self.image.get_rect(center=(WIDTH // 2, HEIGHT - 120))
        self.stats = stats
        self.bullets_group = bullets_group
        self.shot_cooldown = 0
        self.invuln_timer = 0
        self.flash_timer = 0

    def update(self, dt, keys):
        # Movement
        vel = pygame.Vector2(0, 0)
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            vel.x -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            vel.x += 1
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            vel.y -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            vel.y += 1
        if vel.length_squared() > 0:
            vel = vel.normalize() * self.stats.move_speed
        self.rect.centerx += vel.x * dt
        self.rect.centery += vel.y * dt
        self.rect.clamp_ip(pygame.Rect(40, 40, WIDTH - 80, HEIGHT - 200))

        # Shooting
        self.shot_cooldown -= dt
        if (keys[pygame.K_SPACE] or keys[pygame.K_z]) and self.shot_cooldown <= 0:
            self.fire()
            self.shot_cooldown = 1.0 / self.stats.fire_rate

        # Timers
        self.invuln_timer = max(0, self.invuln_timer - dt)
        self.flash_timer = max(0, self.flash_timer - dt)

        # Flash effect
        if self.flash_timer > 0:
            self.image = self.base_image.copy()
            overlay = pygame.Surface(self.image.get_size(), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 120))
            self.image.blit(overlay, (0, 0))
        else:
            self.image = self.base_image

    def fire(self):
        spread = 12
        for offset in (-spread, 0, spread):
            b = Bullet(self.rect.centerx + offset, self.rect.top,
                       0, -self.stats.bullet_speed,
                       self.stats.damage, friendly=True, color=BULLET_COLOR)
            self.bullets_group.add(b)

    def take_damage(self, dmg):
        if self.invuln_timer > 0:
            return False
        self.stats.hp -= dmg
        self.invuln_timer = 0.7
        self.flash_timer = 0.15
        return True

    @property
    def dead(self):
        return self.stats.hp <= 0


class Enemy(pygame.sprite.Sprite):
    def __init__(self, x, y, hp, speed, pattern, bullets_group):
        super().__init__()
        self.base_image = pygame.Surface((36, 36), pygame.SRCALPHA)
        pygame.draw.rect(self.base_image, ENEMY_COLOR, (0, 0, 36, 36), border_radius=8)
        self.image = self.base_image.copy()
        self.rect = self.image.get_rect(center=(x, y))
        self.hp = hp
        self.speed = speed
        self.pattern = pattern
        self.bullets_group = bullets_group
        self.time = 0
        self.shoot_timer = random.uniform(0.5, 1.5)
        self.flash_timer = 0

    def update(self, dt):
        self.time += dt
        self.flash_timer = max(0, self.flash_timer - dt)

        # Movement patterns
        if self.pattern == "down":
            self.rect.y += self.speed * dt
        elif self.pattern == "sine":
            self.rect.y += self.speed * dt
            self.rect.x += math.sin(self.time * 3) * 80 * dt
        elif self.pattern == "zigzag":
            self.rect.y += self.speed * dt
            self.rect.x += math.sin(self.time * 5) * 140 * dt

        # Shooting
        self.shoot_timer -= dt
        if self.shoot_timer <= 0:
            self.shoot()
            self.shoot_timer = random.uniform(1.0, 2.0)

        # Flash
        if self.flash_timer > 0:
            self.image = self.base_image.copy()
            overlay = pygame.Surface(self.image.get_size(), pygame.SRCALPHA)
            overlay.fill((255, 255, 255, 120))
            self.image.blit(overlay, (0, 0))
        else:
            self.image = self.base_image

        if self.rect.top > HEIGHT + 60:
            self.kill()

    def shoot(self):
        # Simple aimed shot downward-ish
        cx, cy = self.rect.center
        b = Bullet(cx, cy, 0, 260, 10, friendly=False, color=ENEMY_BULLET_COLOR)
        self.bullets_group.add(b)

    def take_damage(self, dmg):
        self.hp -= dmg
        self.flash_timer = 0.1

    @property
    def dead(self):
        return self.hp <= 0


# ------------- UPGRADE SYSTEM -------------

class Upgrade:
    def __init__(self, name, desc, apply_fn):
        self.name = name
        self.desc = desc
        self.apply_fn = apply_fn

def generate_upgrades(player):
    # A small pool of upgrades
    pool = [
        Upgrade("Damage +25%", "Increase your damage by 25%.",
                lambda p: setattr(p.stats, "base_damage", p.stats.base_damage * 1.25)),
        Upgrade("Fire Rate +25%", "Shoot faster.",
                lambda p: setattr(p.stats, "fire_rate", p.stats.fire_rate * 1.25)),
        Upgrade("Move Speed +20%", "Move faster.",
                lambda p: setattr(p.stats, "move_speed", p.stats.move_speed * 1.2)),
        Upgrade("Max HP +25", "Increase your maximum HP.",
                lambda p: (setattr(p.stats, "max_hp", p.stats.max_hp + 25),
                           setattr(p.stats, "hp", p.stats.max_hp))),
        Upgrade("+1 Projectile", "Shoot an extra projectile.",
                lambda p: setattr(p, "fire", make_multi_shot(p))),
        Upgrade("Lifesteal", "Heal a bit on enemy kill.",
                lambda p: setattr(p.stats, "lifesteal", getattr(p.stats, "lifesteal", 0) + 3)),
    ]
    random.shuffle(pool)
    return pool[:3]

def make_multi_shot(player):
    # Wrap original fire to add more bullets
    old_fire = player.fire
    def new_fire():
        old_fire()
        # extra side bullets
        b1 = Bullet(player.rect.centerx - 24, player.rect.top,
                    -120, -player.stats.bullet_speed * 0.9,
                    player.stats.damage * 0.8, friendly=True, color=BULLET_COLOR)
        b2 = Bullet(player.rect.centerx + 24, player.rect.top,
                    120, -player.stats.bullet_speed * 0.9,
                    player.stats.damage * 0.8, friendly=True, color=BULLET_COLOR)
        player.bullets_group.add(b1, b2)
    return new_fire

# ------------- WAVE SYSTEM -------------

def spawn_wave(wave_index, enemies_group, bullets_group):
    # Difficulty scaling
    base_hp = 30 + wave_index * 8
    base_speed = 80 + wave_index * 5
    count = 4 + wave_index

    for i in range(count):
        x = random.randint(80, WIDTH - 80)
        y = random.randint(-300, -40)
        pattern = random.choice(["down", "sine", "zigzag"])
        hp = int(base_hp * random.uniform(0.8, 1.2))
        speed = base_speed * random.uniform(0.8, 1.2)
        e = Enemy(x, y, hp, speed, pattern, bullets_group)
        enemies_group.add(e)

# ------------- GAME SCENES -------------

class RunScene:
    def __init__(self, game, meta):
        self.game = game
        self.meta = meta
        self.all_sprites = pygame.sprite.Group()
        self.player_bullets = pygame.sprite.Group()
        self.enemy_bullets = pygame.sprite.Group()
        self.enemies = pygame.sprite.Group()
        self.particles = []

        self.stats = Stats(meta)
        self.player = Player(self.stats, self.player_bullets)
        self.all_sprites.add(self.player)

        self.wave_index = 0
        self.wave_cleared = False
        self.upgrade_choices = []
        self.selected_upgrade = -1
        self.in_upgrade_screen = False

        self.currency_earned = 0

        self.shake = ScreenShake()
        self.font_big = game.font_big
        self.font_small = game.font_small

        self.spawn_next_wave()

    def spawn_next_wave(self):
        self.wave_index += 1
        spawn_wave(self.wave_index, self.enemies, self.enemy_bullets)
        self.all_sprites.add(self.enemies, self.player_bullets, self.enemy_bullets)
        self.wave_cleared = False
        self.in_upgrade_screen = False
        self.upgrade_choices = []

    def handle_event(self, event):
        if self.in_upgrade_screen and event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            for i, rect in enumerate(self.upgrade_rects):
                if rect.collidepoint(mx, my):
                    self.apply_upgrade(i)
                    break

    def apply_upgrade(self, idx):
        if 0 <= idx < len(self.upgrade_choices):
            self.upgrade_choices[idx].apply_fn(self.player)
            self.in_upgrade_screen = False
            self.spawn_next_wave()

    def update(self, dt):
        keys = pygame.key.get_pressed()
        if not self.in_upgrade_screen:
            self.player.update(dt, keys)
            self.player_bullets.update(dt)
            self.enemy_bullets.update(dt)
            self.enemies.update(dt)

            # Collisions: player bullets vs enemies
            for bullet in list(self.player_bullets):
                hits = pygame.sprite.spritecollide(bullet, self.enemies, False)
                if hits:
                    bullet.kill()
                    for e in hits:
                        e.take_damage(bullet.damage)
                        self.spawn_hit_particles(e.rect.center)
                        if e.dead:
                            e.kill()
                            self.shake.trigger(6, 0.2)
                            self.stats.add_xp(15 + self.wave_index * 2)
                            # lifesteal
                            if hasattr(self.stats, "lifesteal"):
                                self.stats.hp = clamp(self.stats.hp + self.stats.lifesteal,
                                                      0, self.stats.max_hp)
                            self.currency_earned += 1

            # Collisions: enemy bullets vs player
            for bullet in list(self.enemy_bullets):
                if self.player.rect.colliderect(bullet.rect):
                    bullet.kill()
                    if self.player.take_damage(15):
                        self.shake.trigger(10, 0.3)
                        self.spawn_hit_particles(self.player.rect.center)
                        if self.player.dead:
                            self.game.change_scene("meta", self.meta, self.currency_earned, self.wave_index)
                            return

            # Collisions: enemies vs player
            for e in list(self.enemies):
                if self.player.rect.colliderect(e.rect):
                    if self.player.take_damage(25):
                        self.shake.trigger(12, 0.35)
                        self.spawn_hit_particles(self.player.rect.center)
                        if self.player.dead:
                            self.game.change_scene("meta", self.meta, self.currency_earned, self.wave_index)
                            return

            # Check wave cleared
            if not self.enemies and not self.in_upgrade_screen:
                self.wave_cleared = True
                self.in_upgrade_screen = True
                self.upgrade_choices = generate_upgrades(self.player)

        # Particles
        for p in list(self.particles):
            p.update(dt)
            if p.dead:
                self.particles.remove(p)

        self.shake.update(dt)

    def spawn_hit_particles(self, pos):
        for _ in range(18):
            angle = random.uniform(0, math.tau)
            speed = random.uniform(80, 260)
            vel = (math.cos(angle) * speed, math.sin(angle) * speed)
            radius = random.uniform(2, 5)
            color = random.choice(PARTICLE_COLORS)
            lifetime = random.uniform(0.3, 0.7)
            self.particles.append(Particle(pos, vel, radius, color, lifetime))

    def draw(self, surf):
        offset = self.shake.get_offset()
        surf.fill(BG_COLOR)

        # Background stars
        self.draw_starfield(surf, offset)

        # Sprites
        for sprite in self.all_sprites:
            if isinstance(sprite, Player):
                img = sprite.image
                rect = img.get_rect(center=(sprite.rect.centerx + offset[0],
                                            sprite.rect.centery + offset[1]))
                surf.blit(img, rect)
            else:
                surf.blit(sprite.image, sprite.rect.move(offset))

        # Particles
        for p in self.particles:
            p.draw(surf, offset)

        # UI
        self.draw_ui(surf)

        # Upgrade screen
        if self.in_upgrade_screen:
            self.draw_upgrade_screen(surf)

    def draw_starfield(self, surf, offset):
        # Simple parallax-ish starfield
        random.seed(0)  # deterministic
        for layer in range(3):
            count = 40
            speed = (layer + 1) * 0.2
            color = (80 + layer * 40, 80 + layer * 40, 120 + layer * 40)
            for _ in range(count):
                x = random.randint(0, WIDTH)
                y = (random.randint(0, HEIGHT) + int(self.wave_index * 40 * speed)) % HEIGHT
                pygame.draw.circle(surf, color,
                                   (int(x + offset[0] * (0.3 + 0.2 * layer)),
                                    int(y + offset[1] * (0.3 + 0.2 * layer))), 1)

    def draw_ui(self, surf):
        # HP bar
        hp_ratio = self.stats.hp / self.stats.max_hp
        bar_w = 260
        bar_h = 18
        x = 20
        y = HEIGHT - 40
        pygame.draw.rect(surf, (40, 40, 60), (x, y, bar_w, bar_h), border_radius=6)
        pygame.draw.rect(surf, (80, 220, 120), (x, y, int(bar_w * hp_ratio), bar_h), border_radius=6)
        hp_text = self.font_small.render(f"HP {int(self.stats.hp)}/{self.stats.max_hp}", True, (230, 230, 230))
        surf.blit(hp_text, (x + 6, y - 20))

        # XP bar
        xp_ratio = self.stats.xp / self.stats.xp_to_next
        bar_w2 = 200
        x2 = WIDTH - bar_w2 - 20
        y2 = HEIGHT - 40
        pygame.draw.rect(surf, (40, 40, 60), (x2, y2, bar_w2, bar_h), border_radius=6)
        pygame.draw.rect(surf, (120, 180, 255), (x2, y2, int(bar_w2 * xp_ratio), bar_h), border_radius=6)
        xp_text = self.font_small.render(f"LV {self.stats.level}", True, (230, 230, 230))
        surf.blit(xp_text, (x2, y2 - 20))

        # Wave & currency
        wave_text = self.font_small.render(f"Wave {self.wave_index}", True, (200, 200, 220))
        surf.blit(wave_text, (20, 20))
        cur_text = self.font_small.render(f"Scrap: {self.currency_earned}", True, (200, 200, 220))
        surf.blit(cur_text, (20, 44))

    def draw_upgrade_screen(self, surf):
        overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        surf.blit(overlay, (0, 0))

        title = self.font_big.render("Choose an Upgrade", True, (255, 255, 255))
        surf.blit(title, (WIDTH // 2 - title.get_width() // 2, 120))

        self.upgrade_rects = []
        card_w = 220
        card_h = 140
        gap = 40
        total_w = 3 * card_w + 2 * gap
        start_x = WIDTH // 2 - total_w // 2
        y = 260

        for i, up in enumerate(self.upgrade_choices):
            x = start_x + i * (card_w + gap)
            rect = pygame.Rect(x, y, card_w, card_h)
            self.upgrade_rects.append(rect)
            pygame.draw.rect(surf, (30, 30, 60), rect, border_radius=12)
            pygame.draw.rect(surf, (120, 120, 220), rect, 2, border_radius=12)

            name_surf = self.font_small.render(up.name, True, (255, 255, 255))
            surf.blit(name_surf, (rect.centerx - name_surf.get_width() // 2, rect.y + 16))

            # Wrap description
            desc_lines = wrap_text(up.desc, self.font_small, card_w - 20)
            dy = rect.y + 50
            for line in desc_lines:
                line_surf = self.font_small.render(line, True, (220, 220, 230))
                surf.blit(line_surf, (rect.x + 10, dy))
                dy += 20

        hint = self.font_small.render("Click a card to continue", True, (230, 230, 230))
        surf.blit(hint, (WIDTH // 2 - hint.get_width() // 2, y + card_h + 30))


class MetaScene:
    def __init__(self, game, meta, currency_earned, wave_reached):
        self.game = game
        self.meta = meta
        self.currency_earned = currency_earned
        self.wave_reached = wave_reached

        self.font_big = game.font_big
        self.font_small = game.font_small

        # Update meta
        self.meta["currency"] += currency_earned
        save_meta(self.meta)

        self.buttons = []
        self.create_buttons()

    def create_buttons(self):
        # Simple upgrade buttons
        self.buttons = []
        cx = WIDTH // 2
        y = 360
        w = 320
        h = 60
        gap = 20

        self.buttons.append({
            "rect": pygame.Rect(cx - w // 2, y, w, h),
            "label": "Permanent Damage +5% (Cost 5)",
            "type": "dmg",
            "cost": 5
        })
        self.buttons.append({
            "rect": pygame.Rect(cx - w // 2, y + h + gap, w, h),
            "label": "Permanent HP +10 (Cost 5)",
            "type": "hp",
            "cost": 5
        })
        self.buttons.append({
            "rect": pygame.Rect(cx - w // 2, y + 2 * (h + gap), w, h),
            "label": "Start New Run",
            "type": "start",
            "cost": 0
        })

    def handle_event(self, event):
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            mx, my = event.pos
            for b in self.buttons:
                if b["rect"].collidepoint(mx, my):
                    self.click_button(b)
                    break

    def click_button(self, button):
        t = button["type"]
        cost = button["cost"]
        if t == "start":
            self.game.change_scene("run", self.meta)
        elif self.meta["currency"] >= cost:
            if t == "dmg":
                self.meta["currency"] -= cost
                self.meta["permanent_damage_mult"] *= 1.05
            elif t == "hp":
                self.meta["currency"] -= cost
                self.meta["permanent_hp_bonus"] += 10
            save_meta(self.meta)

    def update(self, dt):
        pass

    def draw(self, surf):
        surf.fill((8, 8, 20))
        title = self.font_big.render("Run Over", True, (255, 255, 255))
        surf.blit(title, (WIDTH // 2 - title.get_width() // 2, 120))

        info1 = self.font_small.render(f"Wave reached: {self.wave_reached}", True, (220, 220, 230))
        surf.blit(info1, (WIDTH // 2 - info1.get_width() // 2, 190))
        info2 = self.font_small.render(f"Scrap earned this run: {self.currency_earned}", True, (220, 220, 230))
        surf.blit(info2, (WIDTH // 2 - info2.get_width() // 2, 220))
        info3 = self.font_small.render(f"Total scrap: {self.meta['currency']}", True, (220, 220, 230))
        surf.blit(info3, (WIDTH // 2 - info3.get_width() // 2, 250))

        for b in self.buttons:
            rect = b["rect"]
            pygame.draw.rect(surf, (30, 30, 60), rect, border_radius=10)
            pygame.draw.rect(surf, (120, 120, 220), rect, 2, border_radius=10)
            label = self.font_small.render(b["label"], True, (240, 240, 255))
            surf.blit(label, (rect.centerx - label.get_width() // 2,
                              rect.centery - label.get_height() // 2))


class MenuScene:
    def __init__(self, game, meta):
        self.game = game
        self.meta = meta
        self.font_big = game.font_big
        self.font_small = game.font_small

        self.title_pulse = 0

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key in (pygame.K_RETURN, pygame.K_SPACE):
            self.game.change_scene("run", self.meta)

    def update(self, dt):
        self.title_pulse += dt

    def draw(self, surf):
        surf.fill((5, 5, 20))
        title = self.font_big.render("SPACE ROGUE", True, (255, 255, 255))
        surf.blit(title, (WIDTH // 2 - title.get_width() // 2, 200))

        hint_alpha = 180 + int(math.sin(self.title_pulse * 3) * 60)
        hint_surf = self.font_small.render("Press ENTER or SPACE to start", True, (255, 255, 255))
        hint_surf.set_alpha(hint_alpha)
        surf.blit(hint_surf, (WIDTH // 2 - hint_surf.get_width() // 2, 280))

        meta_text = self.font_small.render(
            f"Total scrap: {self.meta['currency']}  |  Permanent DMG x{self.meta['permanent_damage_mult']:.2f}  "
            f"|  HP +{self.meta['permanent_hp_bonus']}",
            True, (210, 210, 230))
        surf.blit(meta_text, (WIDTH // 2 - meta_text.get_width() // 2, HEIGHT - 80))


# ------------- GAME WRAPPER -------------

def wrap_text(text, font, max_width):
    words = text.split()
    lines = []
    current = ""
    for w in words:
        test = current + (" " if current else "") + w
        if font.size(test)[0] <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines


class Game:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Space Rogue")
        self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        self.clock = pygame.time.Clock()
        self.font_big = pygame.font.SysFont("consolas", 40)
        self.font_small = pygame.font.SysFont("consolas", 20)

        self.meta = load_meta()
        self.scene = MenuScene(self, self.meta)

    def change_scene(self, name, meta, currency_earned=0, wave_reached=0):
        if name == "run":
            self.scene = RunScene(self, meta)
        elif name == "meta":
            self.scene = MetaScene(self, meta, currency_earned, wave_reached)
        elif name == "menu":
            self.scene = MenuScene(self, meta)

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                else:
                    self.scene.handle_event(event)

            self.scene.update(dt)
            self.scene.draw(self.screen)
            pygame.display.flip()

        pygame.quit()


if __name__ == "__main__":
    Game().run()
