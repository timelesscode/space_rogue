import pygame
import random
import math
import sys
from enum import Enum
from dataclasses import dataclass
from typing import List, Tuple, Optional
import json

# Initialize Pygame
pygame.init()
pygame.mixer.init()

# Constants
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
FPS = 60

# Colors
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)
RED = (255, 50, 50)
GREEN = (50, 255, 50)
BLUE = (50, 50, 255)
YELLOW = (255, 255, 50)
PURPLE = (255, 50, 255)
CYAN = (50, 255, 255)
ORANGE = (255, 150, 50)
DARK_RED = (150, 0, 0)
DARK_GREEN = (0, 150, 0)
GRAY = (100, 100, 100)
LIGHT_GRAY = (200, 200, 200)

class GameState(Enum):
    MENU = 1
    PLAYING = 2
    GAME_OVER = 3
    LEVEL_UP = 4
    SHOP = 5

class PowerUpType(Enum):
    HEALTH = 1
    SHIELD = 2
    RAPID_FIRE = 3
    SPREAD_SHOT = 4
    PIERCE_SHOT = 5
    SPEED_BOOST = 6
    EXPERIENCE = 7

class EnemyType(Enum):
    BASIC = 1
    FAST = 2
    TANK = 3
    SHOOTER = 4
    BOSS = 5

@dataclass
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    color: Tuple[int, int, int]
    size: float
    lifetime: int
    max_lifetime: int
    glow: bool = False

class Player:
    def __init__(self):
        self.x = SCREEN_WIDTH // 2
        self.y = SCREEN_HEIGHT - 100
        self.width = 30
        self.height = 30
        self.speed = 5
        self.base_speed = 5
        self.health = 100
        self.max_health = 100
        self.shield = 0
        self.max_shield = 50
        self.experience = 0
        self.level = 1
        self.experience_to_next = 100
        self.weapon_level = 1
        self.fire_rate = 0.25  # seconds between shots
        self.fire_timer = 0
        self.shot_type = "single"  # single, spread, pierce
        self.damage_multiplier = 1.0
        self.invulnerable = False
        self.invulnerable_timer = 0
        self.invulnerable_duration = 1.5  # seconds
        self.pulse_scale = 1.0
        self.pulse_direction = 1
        
        # Stats for upgrades
        self.kills = 0
        self.shots_fired = 0
        self.damage_dealt = 0
        
        # Color pulse for visual feedback
        self.hit_flash = 0
        
    def update(self, dt):
        self.fire_timer = max(0, self.fire_timer - dt)
        
        if self.invulnerable:
            self.invulnerable_timer -= dt
            if self.invulnerable_timer <= 0:
                self.invulnerable = False
                
        # Pulse effect for shield
        if self.shield > 0:
            self.pulse_scale += 0.05 * self.pulse_direction
            if self.pulse_scale > 1.2 or self.pulse_scale < 0.8:
                self.pulse_direction *= -1
        else:
            self.pulse_scale = 1.0
            
        # Hit flash fade
        if self.hit_flash > 0:
            self.hit_flash -= 0.1
            
    def move(self, dx, dy):
        self.x = max(self.width // 2, min(SCREEN_WIDTH - self.width // 2, self.x + dx * self.speed))
        self.y = max(self.height // 2, min(SCREEN_HEIGHT - self.height // 2, self.y + dy * self.speed))
        
    def shoot(self):
        if self.fire_timer <= 0:
            self.fire_timer = self.fire_rate
            self.shots_fired += 1
            
            if self.shot_type == "single":
                return [Bullet(self.x, self.y - self.height // 2, 0, -15, self.damage_multiplier)]
            elif self.shot_type == "spread":
                return [
                    Bullet(self.x, self.y - self.height // 2, -2, -15, self.damage_multiplier * 0.8),
                    Bullet(self.x, self.y - self.height // 2, 0, -15, self.damage_multiplier),
                    Bullet(self.x, self.y - self.height // 2, 2, -15, self.damage_multiplier * 0.8)
                ]
            elif self.shot_type == "pierce":
                return [PierceBullet(self.x, self.y - self.height // 2, 0, -15, self.damage_multiplier * 1.2)]
        return []
        
    def take_damage(self, amount):
        if self.invulnerable:
            return False
            
        # Apply shield first
        if self.shield > 0:
            self.shield -= amount
            if self.shield < 0:
                self.health += self.shield  # Shield absorbed part of the damage
                self.shield = 0
        else:
            self.health -= amount
            
        self.hit_flash = 1.0
        
        if self.health <= 0:
            self.health = 0
            return True  # Player died
            
        # Make player invulnerable briefly
        self.invulnerable = True
        self.invulnerable_timer = self.invulnerable_duration
        return False
        
    def add_experience(self, amount):
        self.experience += amount
        leveled_up = False
        while self.experience >= self.experience_to_next:
            self.experience -= self.experience_to_next
            self.level += 1
            self.experience_to_next = int(self.experience_to_next * 1.5)
            leveled_up = True
        return leveled_up
        
    def draw(self, screen, camera_shake):
        # Draw shield effect
        if self.shield > 0:
            shield_alpha = min(255, int(100 + 50 * math.sin(pygame.time.get_ticks() * 0.01)))
            shield_surf = pygame.Surface((self.width * self.pulse_scale + 10, 
                                         self.height * self.pulse_scale + 10), pygame.SRCALPHA)
            pygame.draw.circle(shield_surf, (*CYAN, shield_alpha), 
                             (shield_surf.get_width() // 2, shield_surf.get_height() // 2), 
                             self.width * self.pulse_scale // 2 + 5, 3)
            screen.blit(shield_surf, 
                       (self.x - shield_surf.get_width() // 2 + camera_shake[0], 
                        self.y - shield_surf.get_height() // 2 + camera_shake[1]))
        
        # Draw player ship
        color = WHITE
        if self.hit_flash > 0:
            color = RED
            
        # Glow effect
        for i in range(3, 0, -1):
            alpha = 50 // i
            glow_surf = pygame.Surface((self.width + i * 4, self.height + i * 4), pygame.SRCALPHA)
            pygame.draw.polygon(glow_surf, (*color, alpha), 
                              [(glow_surf.get_width() // 2, 0),
                               (0, glow_surf.get_height()),
                               (glow_surf.get_width(), glow_surf.get_height())])
            screen.blit(glow_surf, 
                       (self.x - glow_surf.get_width() // 2 + camera_shake[0], 
                        self.y - glow_surf.get_height() // 2 + camera_shake[1]))
        
        # Main ship
        points = [(self.x + camera_shake[0], self.y - self.height // 2 + camera_shake[1]),
                 (self.x - self.width // 2 + camera_shake[0], self.y + self.height // 2 + camera_shake[1]),
                 (self.x + self.width // 2 + camera_shake[0], self.y + self.height // 2 + camera_shake[1])]
        pygame.draw.polygon(screen, color, points)
        
        # Engine glow
        if pygame.time.get_ticks() % 200 < 100:  # Flicker effect
            glow_points = [(self.x - self.width // 4 + camera_shake[0], self.y + self.height // 2 + camera_shake[1]),
                          (self.x + self.width // 4 + camera_shake[0], self.y + self.height // 2 + camera_shake[1]),
                          (self.x + camera_shake[0], self.y + self.height // 2 + 10 + camera_shake[1])]
            pygame.draw.polygon(screen, ORANGE, glow_points)

class Bullet:
    def __init__(self, x, y, vx, vy, damage_mult=1.0):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.width = 4
        self.height = 8
        self.damage = 10 * damage_mult
        self.active = True
        self.trail = []
        
    def update(self):
        self.trail.append((self.x, self.y))
        if len(self.trail) > 5:
            self.trail.pop(0)
            
        self.x += self.vx
        self.y += self.vy
        if self.y < -20 or self.y > SCREEN_HEIGHT + 20 or self.x < -20 or self.x > SCREEN_WIDTH + 20:
            self.active = False
            
    def draw(self, screen, camera_shake):
        # Draw trail
        for i, pos in enumerate(self.trail):
            alpha = int(255 * (i / len(self.trail)))
            size = self.width * (i / len(self.trail))
            pygame.draw.rect(screen, (*YELLOW, alpha), 
                           (pos[0] - size // 2 + camera_shake[0], 
                            pos[1] - size // 2 + camera_shake[1], 
                            size, size))
        
        # Draw bullet
        pygame.draw.rect(screen, YELLOW, 
                        (self.x - self.width // 2 + camera_shake[0], 
                         self.y - self.height // 2 + camera_shake[1], 
                         self.width, self.height))
        
    def hit(self):
        self.active = False

class PierceBullet(Bullet):
    def __init__(self, x, y, vx, vy, damage_mult=1.0):
        super().__init__(x, y, vx, vy, damage_mult)
        self.hit_enemies = []
        self.color = PURPLE
        
    def draw(self, screen, camera_shake):
        # Draw trail
        for i, pos in enumerate(self.trail):
            alpha = int(255 * (i / len(self.trail)))
            size = self.width * (i / len(self.trail))
            pygame.draw.rect(screen, (*self.color, alpha), 
                           (pos[0] - size // 2 + camera_shake[0], 
                            pos[1] - size // 2 + camera_shake[1], 
                            size, size))
        
        # Draw bullet
        pygame.draw.rect(screen, self.color, 
                        (self.x - self.width // 2 + camera_shake[0], 
                         self.y - self.height // 2 + camera_shake[1], 
                         self.width, self.height))

class EnemyBullet:
    def __init__(self, x, y, target_x, target_y):
        self.x = x
        self.y = y
        # Calculate direction to player
        dx = target_x - x
        dy = target_y - y
        dist = math.sqrt(dx * dx + dy * dy)
        if dist > 0:
            self.vx = (dx / dist) * 5
            self.vy = (dy / dist) * 5
        else:
            self.vx = 0
            self.vy = 5
        self.width = 4
        self.height = 4
        self.damage = 5
        self.active = True
        
    def update(self):
        self.x += self.vx
        self.y += self.vy
        if self.y < -20 or self.y > SCREEN_HEIGHT + 20 or self.x < -20 or self.x > SCREEN_WIDTH + 20:
            self.active = False
            
    def draw(self, screen, camera_shake):
        pygame.draw.rect(screen, RED, 
                        (self.x - self.width // 2 + camera_shake[0], 
                         self.y - self.height // 2 + camera_shake[1], 
                         self.width, self.height))

class Enemy:
    def __init__(self, enemy_type=EnemyType.BASIC, x=None, y=None):
        self.type = enemy_type
        self.width = 30
        self.height = 30
        self.x = x if x else random.randint(self.width, SCREEN_WIDTH - self.width)
        self.y = y if y else random.randint(-100, -40)
        
        # Set properties based on type
        if enemy_type == EnemyType.BASIC:
            self.health = 30
            self.max_health = 30
            self.speed = 2
            self.value = 10
            self.color = RED
            self.shoot_chance = 0
        elif enemy_type == EnemyType.FAST:
            self.health = 15
            self.max_health = 15
            self.speed = 4
            self.value = 15
            self.color = CYAN
            self.shoot_chance = 0
        elif enemy_type == EnemyType.TANK:
            self.health = 80
            self.max_health = 80
            self.speed = 1
            self.value = 25
            self.color = DARK_RED
            self.shoot_chance = 0
        elif enemy_type == EnemyType.SHOOTER:
            self.health = 25
            self.max_health = 25
            self.speed = 1.5
            self.value = 20
            self.color = PURPLE
            self.shoot_chance = 0.02
            self.shoot_timer = 0
        elif enemy_type == EnemyType.BOSS:
            self.health = 500
            self.max_health = 500
            self.speed = 0.5
            self.value = 100
            self.color = DARK_RED
            self.shoot_chance = 0.05
            self.shoot_timer = 0
            self.width = 60
            self.height = 60
            
        self.active = True
        self.hit_flash = 0
        self.pulse_scale = 1.0
        self.pulse_dir = 1
        
    def update(self, player_x, player_y):
        self.y += self.speed
        
        # Pulse effect
        self.pulse_scale += 0.03 * self.pulse_dir
        if self.pulse_scale > 1.1 or self.pulse_scale < 0.9:
            self.pulse_dir *= -1
            
        # Hit flash fade
        if self.hit_flash > 0:
            self.hit_flash -= 0.1
            
        # Check if off screen
        if self.y > SCREEN_HEIGHT + 100:
            self.active = False
            
    def shoot(self, player_x, player_y):
        if hasattr(self, 'shoot_chance') and self.shoot_chance > 0:
            if random.random() < self.shoot_chance:
                return EnemyBullet(self.x, self.y, player_x, player_y)
        return None
        
    def take_damage(self, amount):
        self.health -= amount
        self.hit_flash = 1.0
        if self.health <= 0:
            self.active = False
            return True  # Enemy died
        return False
        
    def draw(self, screen, camera_shake):
        # Health bar
        health_percent = self.health / self.max_health
        bar_width = self.width
        bar_height = 4
        bar_x = self.x - bar_width // 2 + camera_shake[0]
        bar_y = self.y - self.height // 2 - 10 + camera_shake[1]
        
        # Background
        pygame.draw.rect(screen, DARK_RED, (bar_x, bar_y, bar_width, bar_height))
        # Health
        pygame.draw.rect(screen, GREEN, (bar_x, bar_y, bar_width * health_percent, bar_height))
        
        # Draw enemy with glow
        color = self.color
        if self.hit_flash > 0:
            color = WHITE
            
        # Glow effect
        for i in range(3, 0, -1):
            alpha = 30 // i
            glow_surf = pygame.Surface((int(self.width * self.pulse_scale) + i * 4, 
                                       int(self.height * self.pulse_scale) + i * 4), pygame.SRCALPHA)
            
            if self.type == EnemyType.BOSS:
                # Draw boss as a larger ship
                pygame.draw.polygon(glow_surf, (*color, alpha), 
                                  [(glow_surf.get_width() // 2, 0),
                                   (0, glow_surf.get_height()),
                                   (glow_surf.get_width(), glow_surf.get_height())])
            else:
                pygame.draw.ellipse(glow_surf, (*color, alpha), 
                                   glow_surf.get_rect())
                                   
            screen.blit(glow_surf, 
                       (self.x - glow_surf.get_width() // 2 + camera_shake[0], 
                        self.y - glow_surf.get_height() // 2 + camera_shake[1]))
        
        # Main enemy
        if self.type == EnemyType.BOSS:
            points = [(self.x + camera_shake[0], self.y - self.height // 2 + camera_shake[1]),
                     (self.x - self.width // 2 + camera_shake[0], self.y + self.height // 2 + camera_shake[1]),
                     (self.x + self.width // 2 + camera_shake[0], self.y + self.height // 2 + camera_shake[1])]
            pygame.draw.polygon(screen, color, points)
        else:
            pygame.draw.ellipse(screen, color, 
                              (self.x - self.width // 2 + camera_shake[0], 
                               self.y - self.height // 2 + camera_shake[1], 
                               self.width, self.height))

class PowerUp:
    def __init__(self, x, y, power_type=None):
        self.x = x
        self.y = y
        self.type = power_type if power_type else random.choice(list(PowerUpType))
        self.width = 20
        self.height = 20
        self.speed = 2
        self.active = True
        self.angle = 0
        
        # Set color based on type
        if self.type == PowerUpType.HEALTH:
            self.color = GREEN
            self.value = 25
        elif self.type == PowerUpType.SHIELD:
            self.color = CYAN
            self.value = 25
        elif self.type == PowerUpType.RAPID_FIRE:
            self.color = YELLOW
        elif self.type == PowerUpType.SPREAD_SHOT:
            self.color = PURPLE
        elif self.type == PowerUpType.PIERCE_SHOT:
            self.color = ORANGE
        elif self.type == PowerUpType.SPEED_BOOST:
            self.color = BLUE
        elif self.type == PowerUpType.EXPERIENCE:
            self.color = WHITE
            self.value = 50
            
    def update(self):
        self.y += self.speed
        self.angle += 5
        if self.y > SCREEN_HEIGHT + 50:
            self.active = False
            
    def draw(self, screen, camera_shake):
        # Draw with rotation and pulse
        size = int(self.width + 5 * math.sin(pygame.time.get_ticks() * 0.005))
        
        # Glow effect
        for i in range(3, 0, -1):
            alpha = 50 // i
            glow_surf = pygame.Surface((size + i * 4, size + i * 4), pygame.SRCALPHA)
            pygame.draw.rect(glow_surf, (*self.color, alpha), 
                           glow_surf.get_rect(), border_radius=5)
            screen.blit(glow_surf, 
                       (self.x - glow_surf.get_width() // 2 + camera_shake[0], 
                        self.y - glow_surf.get_height() // 2 + camera_shake[1]))
        
        # Main powerup
        points = []
        for i in range(4):
            angle_rad = math.radians(self.angle + i * 90)
            px = self.x + math.cos(angle_rad) * size // 2
            py = self.y + math.sin(angle_rad) * size // 2
            points.append((px + camera_shake[0], py + camera_shake[1]))
            
        pygame.draw.polygon(screen, self.color, points, 3)
        
        # Center symbol
        symbol = ""
        if self.type == PowerUpType.HEALTH:
            symbol = "❤"
        elif self.type == PowerUpType.SHIELD:
            symbol = "🛡"
        elif self.type == PowerUpType.RAPID_FIRE:
            symbol = "⚡"
        elif self.type == PowerUpType.SPREAD_SHOT:
            symbol = "✸"
        elif self.type == PowerUpType.PIERCE_SHOT:
            symbol = "→"
        elif self.type == PowerUpType.SPEED_BOOST:
            symbol = "⚡"
        elif self.type == PowerUpType.EXPERIENCE:
            symbol = "★"
            
        if symbol:
            font = pygame.font.Font(None, 20)
            text = font.render(symbol, True, WHITE)
            text_rect = text.get_rect(center=(self.x + camera_shake[0], self.y + camera_shake[1]))
            screen.blit(text, text_rect)

class ParticleSystem:
    def __init__(self):
        self.particles = []
        
    def add_explosion(self, x, y, color, count=20):
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            speed = random.uniform(2, 8)
            self.particles.append(Particle(
                x, y,
                math.cos(angle) * speed,
                math.sin(angle) * speed,
                color,
                random.uniform(2, 5),
                random.randint(20, 40),
                random.randint(20, 40),
                glow=True
            ))
            
    def add_trail(self, x, y, color):
        self.particles.append(Particle(
            x, y,
            random.uniform(-1, 1),
            random.uniform(1, 3),
            color,
            random.uniform(1, 3),
            10,
            10
        ))
        
    def update(self):
        for particle in self.particles[:]:
            particle.x += particle.vx
            particle.y += particle.vy
            particle.vy += 0.1  # Gravity
            particle.lifetime -= 1
            
            if particle.lifetime <= 0:
                self.particles.remove(particle)
                
    def draw(self, screen, camera_shake):
        for particle in self.particles:
            alpha = int(255 * (particle.lifetime / particle.max_lifetime))
            size = particle.size * (particle.lifetime / particle.max_lifetime)
            
            if particle.glow:
                for i in range(3, 0, -1):
                    glow_alpha = alpha // i
                    glow_size = size + i * 2
                    pygame.draw.circle(screen, (*particle.color, glow_alpha), 
                                     (int(particle.x + camera_shake[0]), 
                                      int(particle.y + camera_shake[1])), 
                                     int(glow_size))
            else:
                pygame.draw.circle(screen, (*particle.color, alpha), 
                                 (int(particle.x + camera_shake[0]), 
                                  int(particle.y + camera_shake[1])), 
                                 int(size))

class Game:
    def __init__(self):
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Space Shooter: Rogue-lite")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.Font(None, 36)
        self.small_font = pygame.font.Font(None, 24)
        
        self.state = GameState.MENU
        self.player = None
        self.enemies = []
        self.bullets = []
        self.enemy_bullets = []
        self.powerups = []
        self.particles = ParticleSystem()
        
        self.score = 0
        self.wave = 1
        self.enemy_spawn_timer = 0
        self.enemy_spawn_delay = 1.0
        self.max_enemies = 8
        self.boss_spawned = False
        
        # Camera shake
        self.camera_shake = [0, 0]
        self.shake_duration = 0
        self.shake_intensity = 0
        
        # Screen flash
        self.flash_alpha = 0
        
        # Game progression
        self.upgrade_points = 0
        self.shop_items = []
        
        # Colors for effects
        self.screen_shake = False
        
        # Wave progression
        self.enemies_killed_this_wave = 0
        self.enemies_needed_for_boss = 20
        
        # Initialize menu
        self.menu_options = ["Start Game", "Quit"]
        self.selected_option = 0
        
    def start_game(self):
        self.player = Player()
        self.enemies = []
        self.bullets = []
        self.enemy_bullets = []
        self.powerups = []
        self.particles = ParticleSystem()
        self.score = 0
        self.wave = 1
        self.enemy_spawn_timer = 0
        self.boss_spawned = False
        self.upgrade_points = 0
        self.state = GameState.PLAYING
        
    def add_camera_shake(self, intensity=5, duration=0.2):
        self.shake_intensity = intensity
        self.shake_duration = duration
        
    def update_camera_shake(self, dt):
        if self.shake_duration > 0:
            self.shake_duration -= dt
            self.camera_shake[0] = random.randint(-self.shake_intensity, self.shake_intensity)
            self.camera_shake[1] = random.randint(-self.shake_intensity, self.shake_intensity)
        else:
            self.camera_shake = [0, 0]
            
    def spawn_enemy(self):
        if len(self.enemies) < self.max_enemies + self.wave * 2:
            # Determine enemy type based on wave
            r = random.random()
            if self.wave >= 5 and not self.boss_spawned and self.enemies_killed_this_wave >= self.enemies_needed_for_boss:
                self.enemies.append(Enemy(EnemyType.BOSS))
                self.boss_spawned = True
            elif r < 0.5:
                self.enemies.append(Enemy(EnemyType.BASIC))
            elif r < 0.75:
                self.enemies.append(Enemy(EnemyType.FAST))
            elif r < 0.9:
                self.enemies.append(Enemy(EnemyType.TANK))
            else:
                self.enemies.append(Enemy(EnemyType.SHOOTER))
                
    def check_collisions(self):
        # Player bullets vs enemies
        for bullet in self.bullets[:]:
            for enemy in self.enemies[:]:
                if (abs(bullet.x - enemy.x) < enemy.width // 2 + bullet.width // 2 and
                    abs(bullet.y - enemy.y) < enemy.height // 2 + bullet.height // 2):
                    
                    # Handle pierce bullets
                    if isinstance(bullet, PierceBullet):
                        if enemy not in bullet.hit_enemies:
                            died = enemy.take_damage(bullet.damage)
                            bullet.hit_enemies.append(enemy)
                            if died:
                                self.score += enemy.value
                                self.enemies_killed_this_wave += 1
                                self.player.kills += 1
                                self.player.damage_dealt += enemy.max_health
                                
                                # Drop powerup
                                if random.random() < 0.2:
                                    self.powerups.append(PowerUp(enemy.x, enemy.y))
                                    
                                # Level up chance
                                if self.player.add_experience(enemy.value):
                                    self.upgrade_points += 1
                                    self.state = GameState.LEVEL_UP
                                    
                                # Screen shake and particles
                                self.add_camera_shake(8, 0.1)
                                self.particles.add_explosion(enemy.x, enemy.y, enemy.color, 15)
                    else:
                        died = enemy.take_damage(bullet.damage)
                        bullet.hit()
                        if died:
                            self.score += enemy.value
                            self.enemies_killed_this_wave += 1
                            self.player.kills += 1
                            self.player.damage_dealt += enemy.max_health
                            
                            # Drop powerup
                            if random.random() < 0.2:
                                self.powerups.append(PowerUp(enemy.x, enemy.y))
                                
                            # Level up chance
                            if self.player.add_experience(enemy.value):
                                self.upgrade_points += 1
                                self.state = GameState.LEVEL_UP
                                
                            # Screen shake and particles
                            self.add_camera_shake(8, 0.1)
                            self.particles.add_explosion(enemy.x, enemy.y, enemy.color, 15)
                        else:
                            # Hit effect
                            self.particles.add_explosion(bullet.x, bullet.y, YELLOW, 5)
                            
                    break
                    
        # Remove inactive bullets
        self.bullets = [b for b in self.bullets if b.active]
        
        # Enemy bullets vs player
        for bullet in self.enemy_bullets[:]:
            if (abs(bullet.x - self.player.x) < self.player.width // 2 + bullet.width // 2 and
                abs(bullet.y - self.player.y) < self.player.height // 2 + bullet.height // 2):
                died = self.player.take_damage(bullet.damage)
                bullet.active = False
                self.particles.add_explosion(self.player.x, self.player.y, RED, 10)
                self.add_camera_shake(10, 0.2)
                
                if died:
                    self.state = GameState.GAME_OVER
                    
        # Enemy vs player collision
        for enemy in self.enemies[:]:
            if (abs(enemy.x - self.player.x) < self.player.width // 2 + enemy.width // 2 and
                abs(enemy.y - self.player.y) < self.player.height // 2 + enemy.height // 2):
                died = self.player.take_damage(20)
                enemy.active = False
                self.particles.add_explosion(enemy.x, enemy.y, enemy.color, 20)
                self.add_camera_shake(15, 0.3)
                
                if died:
                    self.state = GameState.GAME_OVER
                    
        # Powerup collection
        for powerup in self.powerups[:]:
            if (abs(powerup.x - self.player.x) < self.player.width // 2 + powerup.width // 2 and
                abs(powerup.y - self.player.y) < self.player.height // 2 + powerup.height // 2):
                
                self.particles.add_explosion(powerup.x, powerup.y, powerup.color, 10)
                
                if powerup.type == PowerUpType.HEALTH:
                    self.player.health = min(self.player.max_health, self.player.health + powerup.value)
                elif powerup.type == PowerUpType.SHIELD:
                    self.player.shield = min(self.player.max_shield, self.player.shield + powerup.value)
                elif powerup.type == PowerUpType.RAPID_FIRE:
                    self.player.fire_rate *= 0.7
                elif powerup.type == PowerUpType.SPREAD_SHOT:
                    self.player.shot_type = "spread"
                elif powerup.type == PowerUpType.PIERCE_SHOT:
                    self.player.shot_type = "pierce"
                elif powerup.type == PowerUpType.SPEED_BOOST:
                    self.player.speed = self.player.base_speed * 1.5
                elif powerup.type == PowerUpType.EXPERIENCE:
                    if self.player.add_experience(powerup.value):
                        self.upgrade_points += 1
                        
                powerup.active = False
                
        # Remove inactive objects
        self.enemies = [e for e in self.enemies if e.active]
        self.enemy_bullets = [b for b in self.enemy_bullets if b.active]
        self.powerups = [p for p in self.powerups if p.active]
        
        # Check wave completion
        if self.boss_spawned and len(self.enemies) == 0:
            self.wave += 1
            self.boss_spawned = False
            self.enemies_killed_this_wave = 0
            self.max_enemies += 2
            
    def handle_input(self):
        keys = pygame.key.get_pressed()
        
        if self.state == GameState.PLAYING:
            # Movement
            dx, dy = 0, 0
            if keys[pygame.K_LEFT] or keys[pygame.K_a]:
                dx -= 1
            if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
                dx += 1
            if keys[pygame.K_UP] or keys[pygame.K_w]:
                dy -= 1
            if keys[pygame.K_DOWN] or keys[pygame.K_s]:
                dy += 1
                
            # Normalize diagonal movement
            if dx != 0 and dy != 0:
                dx *= 0.707
                dy *= 0.707
                
            self.player.move(dx, dy)
            
            # Shooting
            if keys[pygame.K_SPACE]:
                new_bullets = self.player.shoot()
                self.bullets.extend(new_bullets)
                
    def update(self, dt):
        if self.state == GameState.PLAYING:
            self.update_camera_shake(dt)
            
            # Update player
            self.player.update(dt)
            
            # Spawn enemies
            self.enemy_spawn_timer -= dt
            if self.enemy_spawn_timer <= 0:
                self.spawn_enemy()
                self.enemy_spawn_timer = self.enemy_spawn_delay / (1 + self.wave * 0.1)
                
            # Update entities
            for enemy in self.enemies:
                enemy.update(self.player.x, self.player.y)
                
                # Enemy shooting
                bullet = enemy.shoot(self.player.x, self.player.y)
                if bullet:
                    self.enemy_bullets.append(bullet)
                    
            for bullet in self.bullets:
                bullet.update()
                
            for bullet in self.enemy_bullets:
                bullet.update()
                
            for powerup in self.powerups:
                powerup.update()
                
            self.particles.update()
            
            # Check collisions
            self.check_collisions()
            
            # Add trail particles for player
            if random.random() < 0.3:
                self.particles.add_trail(self.player.x, self.player.y + 10, ORANGE)
                
    def draw(self):
        self.screen.fill(BLACK)
        
        # Draw starfield
        for _ in range(50):
            x = random.randint(0, SCREEN_WIDTH)
            y = random.randint(0, SCREEN_HEIGHT)
            brightness = random.randint(50, 255)
            pygame.draw.circle(self.screen, (brightness, brightness, brightness), 
                             (x + self.camera_shake[0], y + self.camera_shake[1]), 1)
        
        if self.state == GameState.MENU:
            self.draw_menu()
        elif self.state == GameState.PLAYING:
            self.draw_game()
        elif self.state == GameState.GAME_OVER:
            self.draw_game_over()
        elif self.state == GameState.LEVEL_UP:
            self.draw_level_up()
        elif self.state == GameState.SHOP:
            self.draw_shop()
            
        # Draw screen flash
        if self.flash_alpha > 0:
            flash_surf = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
            flash_surf.set_alpha(int(self.flash_alpha))
            flash_surf.fill(WHITE)
            self.screen.blit(flash_surf, (0, 0))
            self.flash_alpha *= 0.9
            
        pygame.display.flip()
        
    def draw_menu(self):
        title = self.font.render("SPACE SHOOTER", True, WHITE)
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 200))
        self.screen.blit(title, title_rect)
        
        subtitle = self.small_font.render("Rogue-lite Edition", True, CYAN)
        subtitle_rect = subtitle.get_rect(center=(SCREEN_WIDTH // 2, 250))
        self.screen.blit(subtitle, subtitle_rect)
        
        for i, option in enumerate(self.menu_options):
            color = YELLOW if i == self.selected_option else WHITE
            text = self.font.render(option, True, color)
            text_rect = text.get_rect(center=(SCREEN_WIDTH // 2, 350 + i * 50))
            self.screen.blit(text, text_rect)
            
    def draw_game(self):
        # Draw all game objects
        for enemy in self.enemies:
            enemy.draw(self.screen, self.camera_shake)
            
        for bullet in self.bullets:
            bullet.draw(self.screen, self.camera_shake)
            
        for bullet in self.enemy_bullets:
            bullet.draw(self.screen, self.camera_shake)
            
        for powerup in self.powerups:
            powerup.draw(self.screen, self.camera_shake)
            
        self.player.draw(self.screen, self.camera_shake)
        self.particles.draw(self.screen, self.camera_shake)
        
        # Draw UI
        self.draw_ui()
        
    def draw_ui(self):
        # Health bar
        bar_width = 200
        bar_height = 20
        bar_x = 10
        bar_y = 10
        
        # Health background
        pygame.draw.rect(self.screen, DARK_RED, (bar_x, bar_y, bar_width, bar_height))
        # Health
        health_width = bar_width * (self.player.health / self.player.max_health)
        pygame.draw.rect(self.screen, RED, (bar_x, bar_y, health_width, bar_height))
        
        # Shield bar
        if self.player.shield > 0:
            shield_y = bar_y + bar_height + 5
            pygame.draw.rect(self.screen, GRAY, (bar_x, shield_y, bar_width, bar_height // 2))
            shield_width = bar_width * (self.player.shield / self.player.max_shield)
            pygame.draw.rect(self.screen, CYAN, (bar_x, shield_y, shield_width, bar_height // 2))
            
        # Score and wave
        score_text = self.small_font.render(f"Score: {self.score}", True, WHITE)
        self.screen.blit(score_text, (SCREEN_WIDTH - 150, 10))
        
        wave_text = self.small_font.render(f"Wave: {self.wave}", True, WHITE)
        self.screen.blit(wave_text, (SCREEN_WIDTH - 150, 35))
        
        # Level and XP
        level_text = self.small_font.render(f"Level: {self.player.level}", True, WHITE)
        self.screen.blit(level_text, (SCREEN_WIDTH - 150, 60))
        
        # XP bar
        xp_bar_width = 100
        xp_bar_height = 5
        xp_bar_x = SCREEN_WIDTH - 150
        xp_bar_y = 85
        pygame.draw.rect(self.screen, GRAY, (xp_bar_x, xp_bar_y, xp_bar_width, xp_bar_height))
        xp_width = xp_bar_width * (self.player.experience / self.player.experience_to_next)
        pygame.draw.rect(self.screen, GREEN, (xp_bar_x, xp_bar_y, xp_width, xp_bar_height))
        
        # Weapon type
        weapon_text = self.small_font.render(f"Weapon: {self.player.shot_type}", True, WHITE)
        self.screen.blit(weapon_text, (SCREEN_WIDTH - 150, 95))
        
        # Enemies remaining
        enemies_text = self.small_font.render(f"Enemies: {len(self.enemies)}", True, WHITE)
        self.screen.blit(enemies_text, (10, 70))
        
        # Boss warning
        if not self.boss_spawned and self.enemies_killed_this_wave >= self.enemies_needed_for_boss * 0.7:
            warning_text = self.small_font.render("BOSS INCOMING!", True, RED)
            warning_rect = warning_text.get_rect(center=(SCREEN_WIDTH // 2, 50))
            # Make it pulse
            alpha = int(128 + 127 * math.sin(pygame.time.get_ticks() * 0.005))
            warning_text.set_alpha(alpha)
            self.screen.blit(warning_text, warning_rect)
            
    def draw_game_over(self):
        # Dark overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        overlay.set_alpha(200)
        overlay.fill(BLACK)
        self.screen.blit(overlay, (0, 0))
        
        # Game over text
        game_over = self.font.render("GAME OVER", True, RED)
        game_over_rect = game_over.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 50))
        self.screen.blit(game_over, game_over_rect)
        
        # Score
        score_text = self.font.render(f"Final Score: {self.score}", True, WHITE)
        score_rect = score_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
        self.screen.blit(score_text, score_rect)
        
        # Wave
        wave_text = self.font.render(f"Wave Reached: {self.wave}", True, WHITE)
        wave_rect = wave_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40))
        self.screen.blit(wave_text, wave_rect)
        
        # Restart instruction
        restart_text = self.small_font.render("Press SPACE to restart or ESC to quit", True, WHITE)
        restart_rect = restart_text.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 100))
        self.screen.blit(restart_text, restart_rect)
        
    def draw_level_up(self):
        # Dark overlay
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        overlay.set_alpha(200)
        overlay.fill(BLACK)
        self.screen.blit(overlay, (0, 0))
        
        title = self.font.render("LEVEL UP!", True, YELLOW)
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 200))
        self.screen.blit(title, title_rect)
        
        points_text = self.small_font.render(f"Upgrade Points: {self.upgrade_points}", True, WHITE)
        points_rect = points_text.get_rect(center=(SCREEN_WIDTH // 2, 250))
        self.screen.blit(points_text, points_rect)
        
        upgrades = [
            ("1. Health +20", self.player.max_health + 20),
            ("2. Shield +20", self.player.max_shield + 20),
            ("3. Damage +20%", self.player.damage_multiplier + 0.2),
            ("4. Fire Rate -10%", max(0.1, self.player.fire_rate * 0.9)),
            ("5. Speed +1", self.player.base_speed + 1)
        ]
        
        for i, (text, _) in enumerate(upgrades):
            color = WHITE
            y = 300 + i * 40
            upgrade_text = self.small_font.render(text, True, color)
            upgrade_rect = upgrade_text.get_rect(center=(SCREEN_WIDTH // 2, y))
            self.screen.blit(upgrade_text, upgrade_rect)
            
        instruction = self.small_font.render("Press 1-5 to upgrade", True, CYAN)
        instruction_rect = instruction.get_rect(center=(SCREEN_WIDTH // 2, 550))
        self.screen.blit(instruction, instruction_rect)
        
    def draw_shop(self):
        # Shop screen
        overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT))
        overlay.set_alpha(200)
        overlay.fill(BLACK)
        self.screen.blit(overlay, (0, 0))
        
        title = self.font.render("SHOP", True, YELLOW)
        title_rect = title.get_rect(center=(SCREEN_WIDTH // 2, 100))
        self.screen.blit(title, title_rect)
        
        score_text = self.small_font.render(f"Credits: {self.score}", True, WHITE)
        score_rect = score_text.get_rect(center=(SCREEN_WIDTH // 2, 150))
        self.screen.blit(score_text, score_rect)
        
        # Shop items
        items = [
            ("Health Pack - 50", 50, PowerUpType.HEALTH),
            ("Shield - 75", 75, PowerUpType.SHIELD),
            ("Rapid Fire - 100", 100, PowerUpType.RAPID_FIRE),
            ("Spread Shot - 150", 150, PowerUpType.SPREAD_SHOT),
            ("Pierce Shot - 200", 200, PowerUpType.PIERCE_SHOT),
            ("Speed Boost - 100", 100, PowerUpType.SPEED_BOOST)
        ]
        
        for i, (text, cost, _) in enumerate(items):
            color = WHITE if self.score >= cost else GRAY
            y = 200 + i * 40
            item_text = self.small_font.render(text, True, color)
            item_rect = item_text.get_rect(center=(SCREEN_WIDTH // 2, y))
            self.screen.blit(item_text, item_rect)
            
        instruction = self.small_font.render("Press 1-6 to buy, ESC to exit", True, CYAN)
        instruction_rect = instruction.get_rect(center=(SCREEN_WIDTH // 2, 550))
        self.screen.blit(instruction, instruction_rect)
        
    def run(self):
        running = True
        dt = 1.0 / FPS
        
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    if self.state == GameState.MENU:
                        if event.key == pygame.K_UP:
                            self.selected_option = (self.selected_option - 1) % len(self.menu_options)
                        elif event.key == pygame.K_DOWN:
                            self.selected_option = (self.selected_option + 1) % len(self.menu_options)
                        elif event.key == pygame.K_RETURN:
                            if self.selected_option == 0:
                                self.start_game()
                            elif self.selected_option == 1:
                                running = False
                    elif self.state == GameState.PLAYING:
                        if event.key == pygame.K_ESCAPE:
                            self.state = GameState.MENU
                    elif self.state == GameState.GAME_OVER:
                        if event.key == pygame.K_SPACE:
                            self.start_game()
                        elif event.key == pygame.K_ESCAPE:
                            self.state = GameState.MENU
                    elif self.state == GameState.LEVEL_UP:
                        if event.key in [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5]:
                            if self.upgrade_points > 0:
                                index = event.key - pygame.K_1
                                if index == 0:  # Health
                                    self.player.max_health += 20
                                    self.player.health += 20
                                elif index == 1:  # Shield
                                    self.player.max_shield += 20
                                    self.player.shield += 20
                                elif index == 2:  # Damage
                                    self.player.damage_multiplier += 0.2
                                elif index == 3:  # Fire Rate
                                    self.player.fire_rate *= 0.9
                                elif index == 4:  # Speed
                                    self.player.base_speed += 1
                                    self.player.speed = self.player.base_speed
                                    
                                self.upgrade_points -= 1
                                if self.upgrade_points == 0:
                                    self.state = GameState.PLAYING
                    elif self.state == GameState.SHOP:
                        if event.key in [pygame.K_1, pygame.K_2, pygame.K_3, pygame.K_4, pygame.K_5, pygame.K_6]:
                            items = [
                                (50, PowerUpType.HEALTH),
                                (75, PowerUpType.SHIELD),
                                (100, PowerUpType.RAPID_FIRE),
                                (150, PowerUpType.SPREAD_SHOT),
                                (200, PowerUpType.PIERCE_SHOT),
                                (100, PowerUpType.SPEED_BOOST)
                            ]
                            index = event.key - pygame.K_1
                            if 0 <= index < len(items):
                                cost, p_type = items[index]
                                if self.score >= cost:
                                    self.score -= cost
                                    self.powerups.append(PowerUp(self.player.x, self.player.y - 50, p_type))
                        elif event.key == pygame.K_ESCAPE:
                            self.state = GameState.PLAYING
                            
            self.handle_input()
            self.update(dt)
            self.draw()
            self.clock.tick(FPS)
            
        pygame.quit()
        sys.exit()

if __name__ == "__main__":
    game = Game()
    game.run()
