"""
Space Shooter Combat Game
Single-file Pygame project. Save as `space_shooter.py` and run with:

    python space_shooter.py

Requires: pygame (install with `pip install pygame`)

Controls:
    - Arrow keys or A/D: move left/right
    - W / Up / Space: shoot
    - S / Down: special (dash / drop bomb / secondary fire depending on power-up)
    - P: pause
    - Esc / Q: quit

Features:
    - Player ship with health and lives
    - Multiple enemy types
    - Enemy bullets
    - Power-ups (rapid fire, shield, bomb)
    - Score and high score (saved to `highscore.txt`)
    - Simple level/wave progression
    - Basic particle/explosion effects

This is intentionally compact but ready-to-run. Tweak constants near the top to change difficulty and behavior.
"""

import sys
import os
import random
import math
import json
import pygame
from pygame import Rect

# ------------------ Configuration ------------------
WIDTH, HEIGHT = 800, 600
FPS = 60
PLAYER_SPEED = 5
BULLET_SPEED = -10
ENEMY_BULLET_SPEED = 4
ENEMY_SPAWN_INTERVAL = 120  # frames
WAVE_INCREASE_EVERY = 10  # enemies per wave escalation
HIGH_SCORE_FILE = 'highscore.txt'

# Colors
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
RED = (220, 20, 60)
GREEN = (50, 205, 50)
YELLOW = (255, 215, 0)
CYAN = (0, 255, 255)
ORANGE = (255, 140, 0)

# ------------------ Utility functions ------------------

def load_highscore():
    try:
        with open(HIGH_SCORE_FILE, 'r') as f:
            return int(f.read().strip())
    except Exception:
        return 0


def save_highscore(score):
    try:
        with open(HIGH_SCORE_FILE, 'w') as f:
            f.write(str(int(score)))
    except Exception:
        pass


def clamp(x, a, b):
    return max(a, min(b, x))


def point_distance(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])

# ------------------ Game classes ------------------

class Particle:
    def __init__(self, pos, vel, life, radius=3):
        self.pos = list(pos)
        self.vel = list(vel)
        self.life = life
        self.max_life = life
        self.radius = radius

    def update(self):
        self.pos[0] += self.vel[0]
        self.pos[1] += self.vel[1]
        self.life -= 1

    def draw(self, surf):
        if self.life <= 0:
            return
        a = int(255 * (self.life / self.max_life))
        color = (255, 200, 50, a)
        r = int(self.radius * (self.life / self.max_life))
        pygame.draw.circle(surf, (255, 200, 50), (int(self.pos[0]), int(self.pos[1])), max(1, r))


class Bullet:
    def __init__(self, x, y, dy, owner='player'):
        self.x = x
        self.y = y
        self.dy = dy
        self.owner = owner
        self.rect = Rect(x - 3, y - 8, 6, 12)
        self.damage = 1 if owner == 'player' else 1

    def update(self):
        self.y += self.dy
        self.rect.topleft = (self.x - self.rect.width//2, self.y - self.rect.height//2)

    def draw(self, surf):
        if self.owner == 'player':
            pygame.draw.rect(surf, CYAN, self.rect)
        else:
            pygame.draw.rect(surf, ORANGE, self.rect)


class Player:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.w = 40
        self.h = 24
        self.rect = Rect(self.x - self.w//2, self.y - self.h//2, self.w, self.h)
        self.speed = PLAYER_SPEED
        self.health = 6
        self.max_health = 6
        self.lives = 3
        self.shoot_cooldown = 0
        self.rapid_fire = False
        self.rapid_fire_timer = 0
        self.shield = False
        self.shield_timer = 0
        self.bombs = 1
        self.score = 0

    def update(self, keys):
        # movement
        dx = 0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            dx -= 1
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            dx += 1
        self.x += dx * self.speed
        self.x = clamp(self.x, self.w//2, WIDTH - self.w//2)
        self.rect.center = (self.x, self.y)

        # cooldowns
        if self.shoot_cooldown > 0:
            self.shoot_cooldown -= 1
        if self.rapid_fire:
            self.rapid_fire_timer -= 1
            if self.rapid_fire_timer <= 0:
                self.rapid_fire = False
        if self.shield:
            self.shield_timer -= 1
            if self.shield_timer <= 0:
                self.shield = False

    def draw(self, surf):
        # ship body
        points = [(self.x, self.y-12), (self.x-18, self.y+12), (self.x+18, self.y+12)]
        pygame.draw.polygon(surf, WHITE, points)
        # cockpit
        pygame.draw.circle(surf, (30, 144, 255), (int(self.x), int(self.y-3)), 6)
        # shield
        if self.shield:
            pygame.draw.circle(surf, (100, 200, 255), (int(self.x), int(self.y)), 26, 2)

    def shoot(self, bullets):
        if self.shoot_cooldown > 0:
            return
        # rapid fire modifies cooldown and pattern
        if self.rapid_fire:
            self.shoot_cooldown = 6
            bullets.append(Bullet(self.x, self.y-18, BULLET_SPEED, 'player'))
            bullets.append(Bullet(self.x-10, self.y-12, BULLET_SPEED, 'player'))
            bullets.append(Bullet(self.x+10, self.y-12, BULLET_SPEED, 'player'))
        else:
            self.shoot_cooldown = 16
            bullets.append(Bullet(self.x, self.y-18, BULLET_SPEED, 'player'))

    def take_damage(self, dmg):
        if self.shield:
            return
        self.health -= dmg
        if self.health <= 0:
            self.lives -= 1
            if self.lives > 0:
                self.health = self.max_health
                self.x = WIDTH//2
            else:
                self.health = 0


class Enemy:
    def __init__(self, x, y, etype='basic'):
        self.x = x
        self.y = y
        self.etype = etype
        self.w = 34
        self.h = 24
        self.rect = Rect(self.x - self.w//2, self.y - self.h//2, self.w, self.h)
        self.health = 1
        self.speed = 1
        self.shoot_timer = random.randint(60, 180)
        if etype == 'fast':
            self.speed = 2.2
            self.health = 1
        elif etype == 'tank':
            self.speed = 0.6
            self.health = 4
        elif etype == 'shooter':
            self.speed = 0.9
            self.health = 2

    def update(self, frame_count):
        # simple downward movement with small horizontal bobbing
        self.y += self.speed
        self.x += math.sin((self.y + frame_count)/40.0) * 0.6
        self.rect.center = (self.x, self.y)
        self.shoot_timer -= 1

    def draw(self, surf):
        # draw as rotated triangle depending on type
        if self.etype == 'tank':
            pygame.draw.rect(surf, RED, self.rect)
        elif self.etype == 'fast':
            points = [(self.x, self.y-12), (self.x-14, self.y+12), (self.x+14, self.y+12)]
            pygame.draw.polygon(surf, YELLOW, points)
        else:
            points = [(self.x, self.y+12), (self.x-16, self.y-12), (self.x+16, self.y-12)]
            pygame.draw.polygon(surf, ORANGE, points)

    def maybe_shoot(self, bullets, player):
        if self.shoot_timer <= 0:
            self.shoot_timer = random.randint(60, 180)
            # aim at player roughly
            dx = player.x - self.x
            dy = player.y - self.y
            dist = max(1, math.hypot(dx, dy))
            vx = dx / dist * ENEMY_BULLET_SPEED
            vy = dy / dist * ENEMY_BULLET_SPEED
            bullets.append(EnemyBullet(self.x, self.y+12, vx, vy))


class EnemyBullet:
    def __init__(self, x, y, vx, vy):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.rect = Rect(int(x)-4, int(y)-4, 8, 8)

    def update(self):
        self.x += self.vx
        self.y += self.vy
        self.rect.center = (int(self.x), int(self.y))

    def draw(self, surf):
        pygame.draw.circle(surf, ORANGE, (int(self.x), int(self.y)), 5)


class PowerUp:
    TYPES = ['rapid_fire', 'shield', 'bomb', 'health']

    def __init__(self, x, y, ptype=None):
        self.x = x
        self.y = y
        self.ptype = ptype or random.choice(self.TYPES)
        self.rect = Rect(self.x-10, self.y-10, 20, 20)
        self.dy = 1.5

    def update(self):
        self.y += self.dy
        self.rect.topleft = (self.x-10, self.y-10)

    def draw(self, surf):
        color = CYAN
        if self.ptype == 'shield':
            color = (120, 200, 255)
        elif self.ptype == 'bomb':
            color = (180, 50, 200)
        elif self.ptype == 'health':
            color = GREEN
        pygame.draw.rect(surf, color, self.rect)
        font = pygame.font.SysFont(None, 16)
        surf.blit(font.render(self.ptype[0].upper(), True, BLACK), (self.x-6, self.y-8))


# ------------------ Main Game ------------------

def main():
    pygame.init()
    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption('Space Shooter Combat')
    clock = pygame.time.Clock()

    font = pygame.font.SysFont(None, 24)
    big_font = pygame.font.SysFont(None, 48)

    player = Player(WIDTH//2, HEIGHT-60)

    bullets = []
    enemy_bullets = []
    enemies = []
    powerups = []
    particles = []

    frame_count = 0
    spawn_timer = 0
    wave = 1
    enemy_count_this_wave = 0
    max_enemies_in_wave = 6

    highscore = load_highscore()

    paused = False
    game_over = False

    def spawn_enemy():
        x = random.randint(60, WIDTH-60)
        y = random.randint(-120, -40)
        kind = random.choices(['basic', 'fast', 'shooter', 'tank'], weights=[60,20,15,5])[0]
        enemies.append(Enemy(x, y, kind))

    def explode(x, y, size=10, count=12):
        for _ in range(count):
            ang = random.random() * math.pi * 2
            speed = random.uniform(1, 4) * (size/10)
            particles.append(Particle((x,y), (math.cos(ang)*speed, math.sin(ang)*speed), random.randint(20, 40), radius=random.randint(2,4)))

    # main loop
    while True:
        dt = clock.tick(FPS)
        frame_count += 1

        # events
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                save_highscore(highscore)
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_p:
                    paused = not paused
                if event.key == pygame.K_ESCAPE or event.key == pygame.K_q:
                    save_highscore(highscore)
                    pygame.quit()
                    sys.exit()
                if event.key == pygame.K_SPACE or event.key == pygame.K_w or event.key == pygame.K_UP:
                    if not paused and not game_over:
                        player.shoot(bullets)
                if event.key == pygame.K_s or event.key == pygame.K_DOWN:
                    # bomb / special
                    if not paused and not game_over and player.bombs > 0:
                        player.bombs -= 1
                        # clear enemy bullets and damage enemies nearby
                        expl_x, expl_y = player.x, player.y - 60
                        explode(expl_x, expl_y, size=16, count=30)
                        enemy_bullets.clear()
                        # damage enemies in radius
                        for e in enemies[:]:
                            if point_distance((e.x, e.y), (expl_x, expl_y)) < 160:
                                e.health -= 3
                                if e.health <= 0:
                                    player.score += 100
                                    explode(e.x, e.y, size=14, count=20)
                                    if random.random() < 0.25:
                                        powerups.append(PowerUp(e.x, e.y))
                                    enemies.remove(e)

        keys = pygame.key.get_pressed()
        if paused:
            # draw paused
            screen.fill(BLACK)
            text = big_font.render('PAUSED', True, WHITE)
            screen.blit(text, (WIDTH//2 - text.get_width()//2, HEIGHT//2 - 40))
            sub = font.render('Press P to resume', True, WHITE)
            screen.blit(sub, (WIDTH//2 - sub.get_width()//2, HEIGHT//2 + 10))
            pygame.display.flip()
            continue

        if not game_over:
            player.update(keys)

            # spawn logic
            spawn_timer -= 1
            if spawn_timer <= 0 and enemy_count_this_wave < max_enemies_in_wave:
                spawn_enemy()
                spawn_timer = random.randint(20, 90)
                enemy_count_this_wave += 1
            # wave complete check
            if enemy_count_this_wave >= max_enemies_in_wave and not enemies:
                wave += 1
                enemy_count_this_wave = 0
                max_enemies_in_wave += 2
                # reward player and heal small amount
                player.score += wave * 50
                player.health = min(player.max_health, player.health + 1)

            # update bullets
            for b in bullets[:]:
                b.update()
                if b.y < -20:
                    bullets.remove(b)

            for b in enemy_bullets[:]:
                b.update()
                if b.y > HEIGHT + 40 or b.x < -40 or b.x > WIDTH + 40:
                    enemy_bullets.remove(b)

            # update enemies
            for e in enemies[:]:
                e.update(frame_count)
                e.maybe_shoot(enemy_bullets, player)
                if e.y > HEIGHT + 50:
                    enemies.remove(e)

            # update powerups
            for p in powerups[:]:
                p.update()
                if p.y > HEIGHT + 20:
                    powerups.remove(p)

            # update particles
            for p in particles[:]:
                p.update()
                if p.life <= 0:
                    particles.remove(p)

            # collisions: player bullets vs enemies
            for b in bullets[:]:
                if b.owner != 'player':
                    continue
                hit = False
                for e in enemies[:]:
                    if e.rect.colliderect(b.rect):
                        e.health -= b.damage
                        try:
                            bullets.remove(b)
                        except ValueError:
                            pass
                        if e.health <= 0:
                            player.score += 100
                            explode(e.x, e.y, size=12, count=18)
                            if random.random() < 0.25:
                                powerups.append(PowerUp(e.x, e.y))
                            enemies.remove(e)
                        hit = True
                        break
                if hit:
                    continue

            # collisions: enemy bullets vs player
            for eb in enemy_bullets[:]:
                if player.rect.colliderect(eb.rect):
                    enemy_bullets.remove(eb)
                    player.take_damage(1)
                    explode(player.x, player.y, size=8, count=8)

            # collisions: enemies vs player
            for e in enemies[:]:
                if player.rect.colliderect(e.rect):
                    player.take_damage(2)
                    explode(e.x, e.y, size=10, count=20)
                    try:
                        enemies.remove(e)
                    except ValueError:
                        pass

            # collisions: player vs powerups
            for p in powerups[:]:
                if player.rect.colliderect(p.rect):
                    if p.ptype == 'rapid_fire':
                        player.rapid_fire = True
                        player.rapid_fire_timer = FPS * 8
                    elif p.ptype == 'shield':
                        player.shield = True
                        player.shield_timer = FPS * 6
                    elif p.ptype == 'bomb':
                        player.bombs += 1
                    elif p.ptype == 'health':
                        player.health = min(player.max_health, player.health + 2)
                    powerups.remove(p)

            # enemy bullets spawning from shooters
            for e in enemies:
                if e.etype == 'shooter':
                    e.maybe_shoot(enemy_bullets, player)

            # update high score
            if player.score > highscore:
                highscore = player.score

            # spawn occasional powerups
            if random.random() < 0.0015:
                powerups.append(PowerUp(random.randint(40, WIDTH-40), -10))

            # auto player shoot if holding fire key
            if keys[pygame.K_SPACE] or keys[pygame.K_w] or keys[pygame.K_UP]:
                player.shoot(bullets)

            # enemy auto-spawn to keep challenge
            if random.random() < 0.002 + wave*0.0005:
                spawn_enemy()

            # check game over
            if player.lives <= 0:
                game_over = True
                save_highscore(highscore)

        # draw
        screen.fill((8, 8, 18))

        for p in particles:
            p.draw(screen)

        for p in powerups:
            p.draw(screen)

        for b in bullets:
            b.draw(screen)

        for eb in enemy_bullets:
            eb.draw(screen)

        for e in enemies:
            e.draw(screen)

        player.draw(screen)

        # HUD
        score_surf = font.render(f'Score: {player.score}', True, WHITE)
        screen.blit(score_surf, (10, 8))
        wave_surf = font.render(f'Wave: {wave}', True, WHITE)
        screen.blit(wave_surf, (10, 34))
        hs_surf = font.render(f'High: {highscore}', True, WHITE)
        screen.blit(hs_surf, (WIDTH - hs_surf.get_width() - 10, 8))

        # health bar
        hh = 12
        pygame.draw.rect(screen, (60,60,60), (10, HEIGHT-30, 160, hh))
        health_w = int((player.health / player.max_health) * 156)
        pygame.draw.rect(screen, GREEN, (12, HEIGHT-28, health_w, hh-4))
        lives_s = font.render(f'Lives: {player.lives}  Bombs: {player.bombs}', True, WHITE)
        screen.blit(lives_s, (10, HEIGHT-54))

        if game_over:
            go = big_font.render('GAME OVER', True, RED)
            sub = font.render('Press R to restart or Q/Esc to quit', True, WHITE)
            screen.blit(go, (WIDTH//2 - go.get_width()//2, HEIGHT//2 - 40))
            screen.blit(sub, (WIDTH//2 - sub.get_width()//2, HEIGHT//2 + 10))
            # handle restart key
            keys2 = pygame.key.get_pressed()
            if keys2[pygame.K_r]:
                player = Player(WIDTH//2, HEIGHT-60)
                bullets.clear(); enemy_bullets.clear(); enemies.clear(); powerups.clear(); particles.clear()
                wave = 1; max_enemies_in_wave = 6; enemy_count_this_wave = 0; spawn_timer = 0; player.score = 0
                game_over = False

        pygame.display.flip()


if __name__ == '__main__':
    main()
 