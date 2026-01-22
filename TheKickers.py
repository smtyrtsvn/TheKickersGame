import pygame
import math
import random

# --- AYARLAR ---
SCREEN_WIDTH = 1280
SCREEN_HEIGHT = 720
FPS = 60
TILE_SIZE = 40

# Renkler
C_BG = (30, 30, 35)
C_WALL = (70, 70, 80)
C_DOOR = (139, 69, 19)
C_PLAYER = (60, 160, 255)
C_ENEMY = (230, 70, 70)
C_TEXT = (220, 220, 220)
C_UI_BG = (20, 20, 25, 200)

# Oyun Durumları
STATE_MENU = 0
STATE_SQUAD_SELECT = 1
STATE_PLANNING = 2
STATE_SIMULATION = 3
STATE_VICTORY = 4
STATE_GAMEOVER = 5

# AI Durumları
AI_IDLE = 0
AI_PATROL = 1
AI_ALERT = 2
AI_HUNT = 3
AI_ENGAGE = 4

# --- STATS ---
UNIT_STATS = {
    'Pistol': {'range': 280, 'fov': 100, 'acc': 0.75, 'dmg': 25, 'cd': 40, 'speed': 2.5, 'ammo': 12, 'reload': 120},
    'SMG': {'range': 230, 'fov': 110, 'acc': 0.55, 'dmg': 12, 'cd': 8, 'speed': 2.3, 'ammo': 30, 'reload': 160},
    'Sniper': {'range': 650, 'fov': 35, 'acc': 0.98, 'dmg': 100, 'cd': 120, 'speed': 1.6, 'ammo': 5, 'reload': 250},
    'HMG': {'range': 400, 'fov': 80, 'acc': 0.60, 'dmg': 15, 'cd': 10, 'speed': 1.2, 'ammo': 60, 'reload': 300},
    'Shotgun': {'range': 180, 'fov': 90, 'acc': 0.45, 'dmg': 80, 'cd': 55, 'speed': 2.2, 'ammo': 8, 'reload': 180}
}

# --- HARİTALAR ---
# W: Duvar, D: Yatay Kapı, |: Dikey Kapı, P: Spawn, E: Düşman
LEVELS = [
    {
        "id": 1,
        "name": "Operasyon: Giriş",
        "map": [
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "W...P..W...........W...........W",
            "W...P..D...........|...........W",
            "W...P..W...WWWWWW..W.....E.....W",
            "WWWWWWWW...W.......W...........W",
            "W..........W...E...WWWWWDWWWWWWW",
            "W..E.......W...................W",
            "W..........WWWWWW..............W",
            "W......................E.......W",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW"
        ],
        "patrols": {}
    },
    {
        "id": 2,
        "name": "Operasyon: Labirent",
        "map": [
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
            "W P .W.........W.......W.......W",
            "W P .D.........|...E...|...E...W",
            "W P .W.WWWWWWW.W.......W.......W",
            "WWWWWW.W.....W.WWWW.WWWWWWWWWWWW",
            "W......W..E..W.W.......D.......W",
            "W.WWWWWW.....W.W.WWWWWWW.......W",
            "W.E..........D.........|...E...W",
            "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW"
        ],
        "patrols": {}
    }
]


# --- YARDIMCI SINIFLAR ---

class Button:
    def __init__(self, x, y, w, h, text, action=None, color=(60, 60, 60)):
        self.rect = pygame.Rect(x, y, w, h)
        self.text = text
        self.action = action
        self.color = color
        self.font = pygame.font.SysFont("Arial", 18, bold=True)

    def draw(self, surface):
        mp = pygame.mouse.get_pos()
        col = (min(self.color[0] + 30, 255), min(self.color[1] + 30, 255),
               min(self.color[2] + 30, 255)) if self.rect.collidepoint(mp) else self.color
        pygame.draw.rect(surface, col, self.rect, border_radius=5)
        pygame.draw.rect(surface, (200, 200, 200), self.rect, 2, border_radius=5)
        txt = self.font.render(self.text, True, C_TEXT)
        surface.blit(txt, txt.get_rect(center=self.rect.center))

    def click(self):
        if self.rect.collidepoint(pygame.mouse.get_pos()) and self.action:
            self.action()
            return True
        return False


# --- OYUN NESNELERİ ---

class Door:
    def __init__(self, x, y, w, h, axis):
        self.rect = pygame.Rect(x, y, w, h)
        self.axis = axis  # 'H' or 'V'
        self.is_open = False
        self.color = C_DOOR

    def interact(self):
        if not self.is_open:
            self.is_open = True
            # Kapı açılınca görsel olarak küçülür/kenara çekilir
            if self.axis == 'H':
                self.rect.width = 6
            else:
                self.rect.height = 6

    def draw(self, surface):
        col = (100, 50, 0) if self.is_open else self.color
        pygame.draw.rect(surface, col, self.rect)
        if not self.is_open:  # Kapı kolu
            pygame.draw.circle(surface, (200, 200, 200), self.rect.center, 3)


class Grenade:
    def __init__(self, start, target, thrower):
        self.pos = list(start)
        self.start = list(start)
        self.target = list(target)
        self.thrower = thrower
        self.progress = 0.0
        self.exploded = False
        self.radius = 120
        self.damage = 150

    def update(self, units, obstacles):
        if self.exploded: return True  # Remove

        self.progress += 0.04  # Hız
        if self.progress >= 1.0:
            self.progress = 1.0
            self.explode(units, obstacles)
            return True  # Patladı, silinecek

        # Lerp
        self.pos[0] = self.start[0] + (self.target[0] - self.start[0]) * self.progress
        self.pos[1] = self.start[1] + (self.target[1] - self.start[1]) * self.progress
        return False

    def explode(self, units, obstacles):
        self.exploded = True
        # Alan Hasarı
        for u in units:
            dist = math.hypot(u.pos[0] - self.pos[0], u.pos[1] - self.pos[1])
            if dist < self.radius:
                # Duvar kontrolü (Raycast)
                if not any(o.clipline(self.pos, u.pos) for o in obstacles):
                    dmg = self.damage * (1 - dist / self.radius)
                    u.take_damage(int(dmg), self.thrower)

    def draw(self, surface):
        # Yükseklik efekti
        h = 50 * math.sin(self.progress * math.pi)
        vy = self.pos[1] - h
        pygame.draw.circle(surface, (50, 100, 50), (int(self.pos[0]), int(vy)), 5)
        pygame.draw.circle(surface, (20, 20, 20), (int(self.pos[0]), int(self.pos[1])), 3)  # Gölge


class Bullet:
    def __init__(self, start, end, is_hit, target, damage, owner):
        self.pos = list(start)
        self.target = target
        self.is_hit = is_hit
        self.damage = damage
        self.owner = owner
        self.lifetime = 15
        dx, dy = end[0] - start[0], end[1] - start[1]
        dist = math.hypot(dx, dy)
        speed = 30
        self.vel = [(dx / dist) * speed, (dy / dist) * speed] if dist > 0 else [0, 0]

    def update(self):
        self.pos[0] += self.vel[0]
        self.pos[1] += self.vel[1]
        self.lifetime -= 1
        if self.lifetime <= 0 and self.is_hit and self.target.hp > 0:
            self.target.take_damage(self.damage, self.owner)
            return True
        return False

    def draw(self, surface):
        pygame.draw.line(surface, (255, 255, 100), self.pos, (self.pos[0] - self.vel[0], self.pos[1] - self.vel[1]), 2)


class Unit:
    def __init__(self, u_type, team):
        self.u_type = u_type
        self.team = team
        self.pos = [0, 0]
        self.angle = 0
        self.rect = pygame.Rect(0, 0, 24, 24)

        # Load Stats
        s = UNIT_STATS.get(u_type, UNIT_STATS['Pistol'])
        self.view_range, self.fov = s['range'], s['fov']
        self.base_acc, self.damage = s['acc'], s['dmg']
        self.max_cd, self.speed = s['cd'], s['speed']
        self.max_ammo, self.reload_time = s['ammo'], s['reload']

        self.hp = 100
        self.max_hp = 100
        self.current_ammo = self.max_ammo
        self.cooldown = 0
        self.reload_timer = 0

        self.level = 1
        self.xp = 0
        self.kills = 0

        self.ai_state = AI_IDLE
        self.waypoints = []  # List of dicts: {'type': 'MOVE'|'LOOK'|'THROW', 'pos': (x,y)}
        self.patrol_path = []
        self.patrol_idx = 0
        self.last_known_pos = None
        self.alert_timer = 0
        self.in_cover = False

    def take_damage(self, dmg, attacker):
        if self.in_cover: dmg = int(dmg * 0.5)
        self.hp -= dmg

        # Refleks: Ateş edilince dön ve karşılık ver
        if self.hp > 0 and attacker:
            if self.ai_state not in [AI_ENGAGE, AI_HUNT]:
                self.turn_towards(attacker.pos)
                dist = math.hypot(attacker.pos[0] - self.pos[0], attacker.pos[1] - self.pos[1])
                if dist <= self.view_range:
                    self.ai_state = AI_ENGAGE
                    self.cooldown = 15  # Şok
                else:
                    self.ai_state = AI_ALERT
                    self.alert_timer = 120
                    self.last_known_pos = list(attacker.pos)

        if self.hp <= 0:
            self.hp = 0
            if attacker and attacker.team != self.team:
                attacker.xp += 50
                attacker.kills += 1
                if attacker.xp >= 100 * attacker.level:
                    attacker.level += 1
                    attacker.max_hp += 10
                    attacker.hp = attacker.max_hp
                    attacker.xp = 0

    def hear_noise(self, pos):
        if self.team == 'player' or self.hp <= 0: return
        dist = math.hypot(pos[0] - self.pos[0], pos[1] - self.pos[1])
        if dist < 450 and self.ai_state in [AI_IDLE, AI_PATROL]:
            self.ai_state = AI_ALERT
            self.alert_timer = 120
            self.last_known_pos = list(pos)
            self.turn_towards(pos)

    def update(self, game_ref):
        if self.hp <= 0: return
        self.rect.center = (int(self.pos[0]), int(self.pos[1]))

        if self.cooldown > 0: self.cooldown -= 1

        # Reload Logic
        if self.reload_timer > 0:
            self.reload_timer -= 1
            if self.reload_timer <= 0:
                self.current_ammo = self.max_ammo
                print(f"{self.u_type} Reloaded")
            return "RELOADING"

        if self.current_ammo <= 0:
            self.reload_timer = self.reload_time
            return "RELOADING"

        # Check Cover
        self.in_cover = self.check_cover(game_ref.get_obstacles())

        # Find Target
        target = self.find_target(game_ref.active_units, game_ref.get_obstacles())

        # AI FSM
        if target:
            self.ai_state = AI_ENGAGE
            self.last_known_pos = list(target.pos)
            self.turn_towards(target.pos)
            if self.cooldown == 0:
                if self.shoot(target, game_ref.bullets): return "SHOT"
        else:
            if self.ai_state == AI_ENGAGE:
                self.ai_state = AI_HUNT
            elif self.ai_state == AI_HUNT:
                if self.last_known_pos:
                    self.move_to(self.last_known_pos, game_ref)
                    if math.hypot(self.pos[0] - self.last_known_pos[0], self.pos[1] - self.last_known_pos[1]) < 10:
                        self.ai_state = AI_ALERT
                        self.alert_timer = 120
                        self.last_known_pos = None
            elif self.ai_state == AI_ALERT:
                self.alert_timer -= 1
                if self.alert_timer <= 0:
                    self.ai_state = AI_PATROL if self.patrol_path else AI_IDLE
            elif self.ai_state == AI_PATROL and self.patrol_path:
                dest = self.patrol_path[self.patrol_idx]
                self.move_to(dest, game_ref)
                if math.hypot(self.pos[0] - dest[0], self.pos[1] - dest[1]) < 5:
                    self.patrol_idx = (self.patrol_idx + 1) % len(self.patrol_path)

            # Oyuncu Komutları (Waypoints)
            if self.team == 'player':
                self.process_waypoints(game_ref)

        return "OK"

    def process_waypoints(self, game_ref):
        if not self.waypoints: return

        order = self.waypoints[0]  # Dict: {'type', 'pos'}
        target_pos = order['pos']

        # LOOK
        if order['type'] == 'LOOK':
            self.turn_towards(target_pos)
            if 'timer' not in order: order['timer'] = 60
            order['timer'] -= 1
            if order['timer'] <= 0: self.waypoints.pop(0)
            return

        # THROW
        if order['type'] == 'THROW':
            self.turn_towards(target_pos)
            if 'timer' not in order: order['timer'] = 60
            order['timer'] -= 1
            if order['timer'] <= 0:
                game_ref.grenades.append(Grenade(self.pos, target_pos, self))
                self.waypoints.pop(0)
            return

        # MOVE
        dist = math.hypot(target_pos[0] - self.pos[0], target_pos[1] - self.pos[1])
        if dist < 5:
            self.waypoints.pop(0)
            return

        self.move_to(target_pos, game_ref)

    def move_to(self, dest, game_ref):
        dx, dy = dest[0] - self.pos[0], dest[1] - self.pos[1]
        dist = math.hypot(dx, dy)
        if dist == 0: return

        vx, vy = (dx / dist) * self.speed, (dy / dist) * self.speed

        obstacles = game_ref.get_obstacles()

        # X Axis
        next_rect = self.rect.copy()
        next_rect.center = (self.pos[0] + vx, self.pos[1])
        idx = next_rect.collidelist(obstacles)
        if idx == -1:
            self.pos[0] += vx
        else:
            # Check interaction
            self.check_interaction(obstacles[idx], game_ref)

        # Y Axis
        next_rect.center = (self.pos[0], self.pos[1] + vy)
        idx = next_rect.collidelist(obstacles)
        if idx == -1:
            self.pos[1] += vy
        else:
            self.check_interaction(obstacles[idx], game_ref)

        self.turn_towards(dest)

    def check_interaction(self, hit_rect, game_ref):
        # Kapı mı?
        for d in game_ref.doors:
            if d.rect == hit_rect and not d.is_open:
                d.interact()

    def check_cover(self, obstacles):
        rect = self.rect.inflate(30, 30)
        return rect.collidelist(obstacles) != -1

    def turn_towards(self, target):
        angle = math.degrees(math.atan2(target[1] - self.pos[1], target[0] - self.pos[0]))
        self.angle = -angle

    def shoot(self, target, bullets):
        if self.current_ammo > 0:
            self.current_ammo -= 1
            dist = math.hypot(target.pos[0] - self.pos[0], target.pos[1] - self.pos[1])
            acc = (self.base_acc * (1 + self.level * 0.05)) / (1 + dist / self.view_range)
            if target.in_cover: acc *= 0.5

            is_hit = random.random() < acc
            bullets.append(Bullet(self.pos, target.pos, is_hit, target, self.damage, self))
            self.cooldown = self.max_cd
            return True
        return False

    def find_target(self, units, obstacles):
        best = None
        min_dist = self.view_range
        for u in units:
            if u.team == self.team or u.hp <= 0: continue
            dist = math.hypot(u.pos[0] - self.pos[0], u.pos[1] - self.pos[1])
            if dist > self.view_range: continue

            angle_to = math.degrees(math.atan2(u.pos[1] - self.pos[1], u.pos[0] - self.pos[0]))
            diff = (angle_to - (-self.angle) + 180) % 360 - 180
            if abs(diff) > self.fov / 2: continue

            if not any(o.clipline(self.pos, u.pos) for o in obstacles):
                if dist < min_dist:
                    min_dist = dist
                    best = u
        return best

    def draw_fov(self, surface, obstacles):
        if self.hp <= 0: return
        points = [tuple(self.pos)]
        step = 5
        start, end = int(self.angle - self.fov / 2), int(self.angle + self.fov / 2)

        for a in range(start, end + 1, step):
            rad = math.radians(-a)
            dx, dy = math.cos(rad), math.sin(rad)
            end_p = (self.pos[0] + dx * self.view_range, self.pos[1] + dy * self.view_range)

            min_d = self.view_range
            final_p = end_p
            for o in obstacles:
                cl = o.clipline(self.pos, end_p)
                if cl:
                    d = math.hypot(cl[0][0] - self.pos[0], cl[0][1] - self.pos[1])
                    if d < min_d:
                        min_d = d
                        final_p = cl[0]
            points.append(final_p)

        if len(points) > 2:
            col = (255, 255, 200, 40) if self.team == 'player' else (255, 50, 50, 30)
            s = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
            pygame.draw.polygon(s, col, points)
            surface.blit(s, (0, 0))

    def draw(self, surface, selected):
        if self.hp <= 0:
            pygame.draw.line(surface, (100, 0, 0), (self.pos[0] - 10, self.pos[1] - 10),
                             (self.pos[0] + 10, self.pos[1] + 10), 3)
            return

        if self.in_cover:
            pygame.draw.circle(surface, (100, 200, 255), (int(self.pos[0]), int(self.pos[1])), 18, 2)

        col = C_PLAYER if self.team == 'player' else C_ENEMY
        pygame.draw.circle(surface, col, (int(self.pos[0]), int(self.pos[1])), 12)
        if selected:
            pygame.draw.circle(surface, (255, 255, 255), (int(self.pos[0]), int(self.pos[1])), 14, 2)

        ex = self.pos[0] + math.cos(math.radians(-self.angle)) * 18
        ey = self.pos[1] + math.sin(math.radians(-self.angle)) * 18
        pygame.draw.line(surface, (200, 200, 200), self.pos, (ex, ey), 3)

        # AI Status Icon
        if self.team == 'enemy':
            icon = "?" if self.ai_state == AI_ALERT else "!" if self.ai_state == AI_ENGAGE else ">>" if self.ai_state == AI_HUNT else ""
            if icon:
                f = pygame.font.SysFont("Arial", 20, bold=True)
                surface.blit(f.render(icon, True, (255, 255, 0)), (self.pos[0], self.pos[1] - 40))

        # HP & Ammo
        pygame.draw.rect(surface, (50, 0, 0), (self.pos[0] - 15, self.pos[1] - 20, 30, 4))
        pygame.draw.rect(surface, (0, 200, 50), (self.pos[0] - 15, self.pos[1] - 20, 30 * (self.hp / self.max_hp), 4))
        if self.reload_timer > 0:
            pygame.draw.rect(surface, (255, 255, 0),
                             (self.pos[0] - 15, self.pos[1] - 26, 30 * (self.reload_timer / self.reload_time), 3))


# --- GAME CONTROLLER ---

class Game:
    def __init__(self):
        pygame.init()
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        pygame.display.set_caption("Tactical Ops: Final Version")
        self.clock = pygame.time.Clock()
        self.font = pygame.font.SysFont("Verdana", 14)

        self.roster = [Unit('SMG', 'player'), Unit('Pistol', 'player'), Unit('Sniper', 'player'), Unit('HMG', 'player'),
                       Unit('Shotgun', 'player')]
        self.squad = []
        self.state = STATE_MENU
        self.setup_ui()

    def setup_ui(self):
        cx, cy = SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2
        self.btn_start = Button(cx - 100, cy, 200, 50, "OYUNA BAŞLA", lambda: self.enter_squad_select(0))
        self.btn_run = Button(SCREEN_WIDTH - 180, SCREEN_HEIGHT - 60, 160, 40, "SİMÜLASYON (SPC)", self.start_sim,
                              (0, 100, 0))
        self.btn_stop = Button(SCREEN_WIDTH - 180, SCREEN_HEIGHT - 60, 160, 40, "DURDUR / DÜZELT",
                               self.restore_snapshot, (150, 50, 50))
        self.btn_next = Button(cx - 100, cy + 50, 200, 50, "SONRAKİ BÖLÜM", self.next_level)
        self.btn_menu = Button(cx - 100, cy + 110, 200, 50, "MENÜ", lambda: setattr(self, 'state', STATE_MENU))

    def enter_squad_select(self, idx):
        if idx >= len(LEVELS):
            self.state = STATE_MENU
            return
        self.level_idx = idx
        self.squad = []
        self.state = STATE_SQUAD_SELECT
        self.parse_level(idx, dry=True)

    def parse_level(self, idx, dry=False):
        data = LEVELS[idx]
        self.walls, self.doors, self.grenades = [], [], []
        self.spawn_points, self.enemies = [], []

        for r, row in enumerate(data['map']):
            for c, char in enumerate(row):
                x, y = c * TILE_SIZE, r * TILE_SIZE
                if char == 'W':
                    self.walls.append(pygame.Rect(x, y, TILE_SIZE, TILE_SIZE))
                elif char == 'D':
                    self.doors.append(Door(x, y, TILE_SIZE, 10, 'H'))
                elif char == '|':
                    self.doors.append(Door(x, y, 10, TILE_SIZE, 'V'))
                elif char == 'P':
                    self.spawn_points.append((x + 20, y + 20))
                elif not dry and char in ['E', '1', '2']:
                    ut = 'SMG' if char == 'E' else 'Sniper' if char == '1' else 'HMG'
                    en = Unit(ut, 'enemy')
                    en.pos = [x + 20, y + 20]
                    en.angle = 180
                    if str(char) in data.get('patrols', {}):
                        en.patrol_path = [[p[0] * TILE_SIZE + 20, p[1] * TILE_SIZE + 20] for p in
                                          data['patrols'][str(char)]]
                        en.ai_state = AI_PATROL
                    self.enemies.append(en)

    def deploy_squad(self):
        self.parse_level(self.level_idx, dry=False)
        self.active_units = self.enemies + self.squad
        self.bullets = []

        for i, u in enumerate(self.squad):
            if i < len(self.spawn_points):
                u.pos = list(self.spawn_points[i])
                u.rect.center = (int(u.pos[0]), int(u.pos[1]))
                u.waypoints, u.angle = [], 0
                u.hp = u.max_hp
                u.current_ammo = u.max_ammo

        self.state = STATE_PLANNING
        self.selected_unit = None
        self.dragging = False

    def get_obstacles(self):
        obs = list(self.walls)
        obs.extend([d.rect for d in self.doors if not d.is_open])
        return obs

    def create_snapshot(self):
        self.snapshot = []
        for u in self.active_units:
            import copy
            # Deep copy waypoints
            wps = copy.deepcopy(u.waypoints)
            self.snapshot.append({
                'ref': u, 'pos': list(u.pos), 'hp': u.hp, 'ammo': u.current_ammo,
                'angle': u.angle, 'wps': wps, 'ai': u.ai_state, 'pi': u.patrol_idx
            })

    def restore_snapshot(self):
        if not hasattr(self, 'snapshot'): return
        for data in self.snapshot:
            u = data['ref']
            u.pos = list(data['pos'])
            u.rect.center = (int(u.pos[0]), int(u.pos[1]))
            u.hp = data['hp']
            u.current_ammo = data['ammo']
            u.angle = data['angle']
            u.waypoints = copy.deepcopy(data['wps'])
            u.ai_state = data['ai']
            u.patrol_idx = data['pi']
            u.cooldown, u.reload_timer, u.alert_timer = 0, 0, 0
            u.last_known_pos, u.in_cover = None, False

        self.bullets, self.grenades = [], []
        self.state = STATE_PLANNING

    def start_sim(self):
        self.create_snapshot()
        self.state = STATE_SIMULATION

    def next_level(self):
        self.enter_squad_select(self.level_idx + 1)

    def handle_input(self):
        import copy
        for event in pygame.event.get():
            if event.type == pygame.QUIT: return False

            if self.state == STATE_MENU and event.type == pygame.MOUSEBUTTONDOWN:
                self.btn_start.click()

            elif self.state == STATE_SQUAD_SELECT and event.type == pygame.MOUSEBUTTONDOWN:
                mp = pygame.mouse.get_pos()
                for i, u in enumerate(self.roster):
                    if pygame.Rect(50, 50 + i * 60, 300, 50).collidepoint(mp):
                        if u in self.squad:
                            self.squad.remove(u)
                        elif len(self.squad) < len(self.spawn_points):
                            self.squad.append(u)

                if pygame.Rect(SCREEN_WIDTH - 250, SCREEN_HEIGHT - 80, 200, 50).collidepoint(mp) and self.squad:
                    self.deploy_squad()

            elif self.state == STATE_PLANNING:
                if event.type == pygame.MOUSEBUTTONDOWN:
                    if self.btn_run.click(): continue
                    mp = pygame.mouse.get_pos()

                    if event.button == 1:  # Select
                        clk = None
                        for u in self.squad:
                            if u.rect.collidepoint(mp): clk = u
                        self.selected_unit = clk
                        self.dragging = bool(clk)

                    elif event.button == 3 and self.selected_unit:  # Orders
                        keys = pygame.key.get_pressed()
                        if keys[pygame.K_LSHIFT]:
                            self.selected_unit.waypoints.append({'type': 'LOOK', 'pos': mp})
                        elif keys[pygame.K_g]:
                            self.selected_unit.waypoints.append({'type': 'THROW', 'pos': mp})
                        else:
                            self.selected_unit.waypoints.append({'type': 'MOVE', 'pos': mp})

                elif event.type == pygame.MOUSEBUTTONUP:
                    self.dragging = False
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_SPACE: self.start_sim()
                    if event.key == pygame.K_c and self.selected_unit: self.selected_unit.waypoints = []

            elif self.state == STATE_SIMULATION:
                if event.type == pygame.MOUSEBUTTONDOWN: self.btn_stop.click()

            elif self.state in [STATE_VICTORY, STATE_GAMEOVER] and event.type == pygame.MOUSEBUTTONDOWN:
                if self.state == STATE_VICTORY:
                    self.btn_next.click()
                else:
                    self.btn_menu.click()

        if self.state == STATE_PLANNING and self.dragging and self.selected_unit:
            mx, my = pygame.mouse.get_pos()
            self.selected_unit.pos = [float(mx), float(my)]
            self.selected_unit.rect.center = (mx, my)

        return True

    def update(self):
        if self.state == STATE_SIMULATION:
            if not any(u.hp > 0 for u in self.enemies): self.state = STATE_VICTORY
            if not any(u.hp > 0 for u in self.squad): self.state = STATE_GAMEOVER

            for u in self.active_units:
                res = u.update(self)
                if res == "SHOT":
                    # Noise
                    pygame.draw.circle(self.screen, (255, 255, 255), (int(u.pos[0]), int(u.pos[1])), 100, 1)
                    for eu in self.active_units:
                        if eu.team == 'enemy': eu.hear_noise(u.pos)

            for b in self.bullets:
                if b.update(): pass
                if b.lifetime <= 0: self.bullets.remove(b)

            for g in self.grenades:
                if g.update(self.active_units, self.walls): self.grenades.remove(g)

    def draw(self):
        self.screen.fill(C_BG)

        if self.state == STATE_MENU:
            t = pygame.font.SysFont("Impact", 80).render("TACTICAL OPS", True, C_TEXT)
            self.screen.blit(t, (SCREEN_WIDTH // 2 - t.get_width() // 2, 200))
            self.btn_start.draw(self.screen)

        elif self.state == STATE_SQUAD_SELECT:
            self.screen.blit(self.font.render("EKİP SEÇİMİ", True, C_TEXT), (50, 20))
            for i, u in enumerate(self.roster):
                col = (0, 100, 0) if u in self.squad else (60, 60, 60)
                pygame.draw.rect(self.screen, col, (50, 50 + i * 60, 300, 50), border_radius=5)
                self.screen.blit(self.font.render(f"{u.u_type} (Lvl {u.level})", True, C_TEXT), (60, 65 + i * 60))
            if self.squad:
                pygame.draw.rect(self.screen, (0, 200, 0), (SCREEN_WIDTH - 250, SCREEN_HEIGHT - 80, 200, 50))
                self.screen.blit(self.font.render("DEPLOY", True, (0, 0, 0)), (SCREEN_WIDTH - 180, SCREEN_HEIGHT - 65))

        elif self.state in [STATE_PLANNING, STATE_SIMULATION, STATE_VICTORY, STATE_GAMEOVER]:
            # Map
            for w in self.walls: pygame.draw.rect(self.screen, C_WALL, w)
            for d in self.doors: d.draw(self.screen)

            # Entities
            obs = self.get_obstacles()
            for u in self.active_units: u.draw_fov(self.screen, obs)
            for g in self.grenades: g.draw(self.screen)
            for b in self.bullets: b.draw(self.screen)
            for u in self.active_units: u.draw(self.screen, u == self.selected_unit)

            # Paths
            if self.state == STATE_PLANNING:
                for u in self.squad:
                    if u.waypoints:
                        pts = [tuple(u.pos)] + [tuple(w['pos']) for w in u.waypoints]
                        if len(pts) > 1:
                            pygame.draw.lines(self.screen, (100, 200, 255), False, pts, 2)
                            for w in u.waypoints:
                                col = (255, 100, 100) if w['type'] == 'THROW' else (100, 255, 100) if w[
                                                                                                          'type'] == 'LOOK' else (
                                    100, 200, 255)
                                pygame.draw.circle(self.screen, col, (int(w['pos'][0]), int(w['pos'][1])), 4)

            # UI
            if self.state == STATE_PLANNING:
                self.btn_run.draw(self.screen)
                h = self.font.render("[Sol]: Seç | [Sağ]: Git | [Shift+Sağ]: Bak | [G+Sağ]: Bomba | [C]: Sil", True,
                                     (150, 150, 150))
                self.screen.blit(h, (20, SCREEN_HEIGHT - 30))
            elif self.state == STATE_SIMULATION:
                self.btn_stop.draw(self.screen)

            if self.state in [STATE_VICTORY, STATE_GAMEOVER]:
                txt = "GÖREV BAŞARILI" if self.state == STATE_VICTORY else "GÖREV BAŞARISIZ"
                col = (0, 255, 0) if self.state == STATE_VICTORY else (255, 0, 0)
                t = pygame.font.SysFont("Impact", 60).render(txt, True, col)
                self.screen.blit(t, (SCREEN_WIDTH // 2 - t.get_width() // 2, 300))
                if self.state == STATE_VICTORY:
                    self.btn_next.draw(self.screen)
                else:
                    self.btn_menu.draw(self.screen)

        pygame.display.flip()

    def run(self):
        run = True
        while run:
            run = self.handle_input()
            self.update()
            self.draw()
            self.clock.tick(FPS)
        pygame.quit()


if __name__ == "__main__":
    import copy  # Needed for snapshot

    Game().run()