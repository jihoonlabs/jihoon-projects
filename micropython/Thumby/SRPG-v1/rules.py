"""Small, hardware-independent rules for the Thumby SRPG prototype."""

MAP_WIDTH = 15
MAP_HEIGHT = 10
BASE_TILE = (0, 0)
BASE_MAX_HP = 1000
BASE_GUARD = 50
SMALL, MEDIUM, LARGE = range(3)
SKILLS = ("AIM", "EVA")
SKILL_BONUS = 20
COVER_ARMOR = 30
COVER_EVADE = -5
SUPPORT_EN_COST = 8
SUPPORT_HP = 120
SUPPORT_EN = 10
AI_LEVEL_CAP = 10
AI_XP_STEP = 4
AI_XP_CAP = (AI_LEVEL_CAP-1)*AI_XP_STEP
AI_HP_STEP = 20
CHARGE_MAX = 2
MECH_SIZES = {
    "RV": SMALL, "RZ": MEDIUM, "RF": LARGE, "RK": SMALL,
    "SG": LARGE, "SM": MEDIUM, "ST": SMALL, "SB": SMALL,
    "RL": MEDIUM, "SX": LARGE,
}
MAP_TERRAIN = (
    "...............",
    "..#.......#....",
    "...............",
    "....##.........",
    "...............",
    ".........##....",
    "...............",
    "...#...........",
    "...............",
    "...............",
)

MISSIONS = (
    ("기지 방어", "적 부대를 격파하고 기지를 지킨다."),
    ("적 기지 공격", "적 기지의 방어선을 돌파한다."),
    ("봉쇄 돌파", "아군 부대를 포위망 밖으로 이동시킨다."),
    ("최종 점령", "최종 목표 지점을 점령한다."),
)


def infantry_weapons(powers):
    """Shared infantry trio; every deployment receives fresh ammo records."""
    dagger, burst, pistol = powers
    return [
        {"name": "DAGGER", "short": "DAG", "power": dagger, "range": 1,
         "style": "blade", "effect": "DAGGER", "ground_only": True},
        {"name": "BURST", "short": "SMG", "power": burst, "range": 2,
         "style": "shot", "effect": "BURST", "ammo": 8},
        {"name": "AIM PISTOL", "short": "PST", "power": pistol, "range": 3,
         "style": "shot", "effect": "PISTOL", "hit_bonus": 10, "ammo": 6},
    ]


def create_units():
    """Return fresh units, including ten mobile mechs and the ship."""
    allies = []
    roster = (
        ("RV", "REAL", 1, 2), ("SG", "SUPER", 1, 4),
        ("RZ", "REAL", 2, 3), ("SM", "SUPER", 2, 5),
        ("RF", "REAL", 3, 1), ("ST", "SUPER", 3, 6),
        ("RK", "REAL", 3, 0), ("SB", "SUPER", 3, 5),
        ("RL", "REAL", 0, 2), ("SX", "SUPER", 0, 5),
    )
    for unit_id, kind, x, y in roster:
        if kind == "REAL":
            weapons = [
                {"name": "VULCAN", "short": "VUL", "power": 140, "range": 2, "style": "shot"},
                {"name": "SABER", "short": "SAB", "power": 210, "range": 1, "style": "blade"},
                {"name": "BEAM GUN", "short": "BEAM", "power": 220, "range": 4, "style": "beam"},
            ]
            signature = {
                "RV": ("BIT", 340, 4, "beam"),
                "RZ": ("SALVO", 320, 2, "shot"),
                "RF": ("CANNON", 300, 5, "beam"),
                "RK": ("SNIPE", 245, 5, "shot"),
                "RL": ("LANCE", 330, 4, "beam"),
            }[unit_id]
            en, armor, mobility = 30, 50, 24
        else:
            weapons = [
                {"name": "PUNCH", "short": "PCH", "power": 260, "range": 1, "style": "fist"},
                {"name": "ARM BLAST", "short": "ARM", "power": 220, "range": 2, "style": "beam"},
                {"name": "SHOULDER", "short": "SHO", "power": 240, "range": 3, "style": "shot"},
            ]
            signature = {
                "SG": ("FLARE", 400, 2, "beam"),
                "SM": ("SLASH", 400, 2, "blade"),
                "ST": ("RUSH", 410, 2, "fist"),
                "SB": ("RAM", 390, 1, "fist"),
                "SX": ("QUAKE", 450, 1, "fist"),
            }[unit_id]
            en, armor, mobility = 40, 80, 15
        name, power, reach, style = signature
        weapons.append({"name": name, "short": name[:4], "power": power,
                        "range": reach, "style": style, "finisher": True,
                        "effect": name, "en_cost": 12 if kind == "REAL" else 15})
        hp, move, evasion = 500, 3, 8 if kind == "REAL" else 0
        if unit_id == "RK":
            hp, move, evasion, armor, mobility = 400, 4, 20, 30, 30
            en = 0
            weapons[-1].pop("en_cost")
            weapons[-1]["ammo"] = 2
            weapons[:3] = infantry_weapons((175, 155, 145))
        elif unit_id == "RZ":
            weapons[:3] = infantry_weapons((200, 185, 175))
        elif unit_id == "SB":
            hp, move, armor = 600, 2, 110
        elif unit_id == "RL":
            hp, move, evasion, armor = 470, 3, 13, 45
            weapons[-1]["hit_bonus"] = 15
        elif unit_id == "SX":
            hp, move, evasion, armor, en = 750, 2, 0, 120, 45
            weapons[-1]["en_cost"] = 20
        # 4개 무장과 기존 수치는 유지하고, 기체별 탄종/연출만 구분한다.
        projectile = ("SHELL" if unit_id in ("RF","SM","SX") else
                      "MISSILE" if unit_id in ("RL","SG","SB") else None)
        if projectile:
            weapons[0 if kind == "REAL" else 2].update(
                name=projectile, short="SHL" if projectile == "SHELL" else "MSL", effect=projectile)
        for weapon in weapons:
            if "ammo" in weapon:
                weapon["max_ammo"] = weapon["ammo"]
        allies.append({"id": unit_id, "team": "ally", "kind": kind,
                       "x": x, "y": y, "size": MECH_SIZES[unit_id], "hp": hp, "max_hp": hp,
                       "en": en, "max_en": en, "armor": armor,
                       "mobility": mobility, "accuracy": 0,
                       "evasion": evasion, "attack": 200, "move": move,
                       "range": 2, "guard": armor, "weapons": weapons, "xp": 0, "charge": 0,
                       "moved": False, "acted": False})
    # 전함은 보호 대상인 기지이자 장거리 지원 유닛이다.
    allies.append({"id": "SH", "team": "ally", "kind": "SHIP",
                   "x": BASE_TILE[0], "y": BASE_TILE[1], "size": LARGE, "hp": BASE_MAX_HP,
                   "max_hp": BASE_MAX_HP, "en": 60, "max_en": 60,
                   "armor": 100, "mobility": 0, "attack": 260, "move": 0,
                   "range": 5, "guard": 100,
                   "weapons": [{"name": "CANNON", "short": "CANN",
                                "power": 260, "range": 5, "style": "beam"}],
                   "moved": False, "acted": False, "xp": 0})
    enemies = [
        {"id": "E1", "team": "enemy", "kind": "ENEMY", "x": 8, "y": 1},
        {"id": "E2", "team": "enemy", "kind": "ENEMY", "x": 9, "y": 3},
        {"id": "E3", "team": "enemy", "kind": "ENEMY", "x": 8, "y": 5},
        {"id": "E4", "team": "enemy", "kind": "ENEMY", "x": 10, "y": 4},
        {"id": "E5", "team": "enemy", "kind": "ENEMY", "x": 11, "y": 1},
        {"id": "E6", "team": "enemy", "kind": "ENEMY", "x": 12, "y": 3},
        {"id": "E7", "team": "enemy", "kind": "ENEMY", "x": 11, "y": 6},
        {"id": "E8", "team": "enemy", "kind": "ENEMY", "x": 13, "y": 5},
    ]
    for enemy in enemies:
        enemy.update({"size": MEDIUM, "hp": 500, "max_hp": 500, "en": 20, "max_en": 20,
                      "armor": 50, "mobility": 12, "attack": 200, "move": 3,
                      "range": 2, "guard": 50, "moved": False,
                      "acted": False})
    return allies + enemies


def alive_units(units, team=None):
    return [unit for unit in units
            if unit["hp"] > 0 and (team is None or unit["team"] == team)]


def unit_at(units, x, y):
    for unit in units:
        if unit["hp"] > 0 and unit["x"] == x and unit["y"] == y:
            return unit
    return None


def tile_is_open(x, y, units, moving_unit=None, terrain=MAP_TERRAIN):
    if x < 0 or y < 0 or x >= MAP_WIDTH or y >= MAP_HEIGHT:
        return False
    if (x, y) == BASE_TILE:
        return False
    if terrain[y][x] == "#":
        return False
    for unit in units:
        if (unit is not moving_unit and unit["hp"] > 0
                and unit["x"] == x and unit["y"] == y):
            return False
    return True


def reachable_tiles(unit, units, terrain=MAP_TERRAIN, with_order=False):
    """Breadth-first movement range, respecting terrain and occupied tiles."""
    origin = (unit["x"], unit["y"])
    reached = {origin: 0}
    if unit["move"] <= 0:
        return (reached, [origin]) if with_order else reached
    # 탐색 전 생존 기체들의 점유 칸을 한 번만 기록한다.
    occupied = bytearray(MAP_WIDTH * MAP_HEIGHT)
    for other in units:
        x, y = other["x"], other["y"]
        if (other is not unit and other["hp"] > 0
                and 0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT):
            occupied[y * MAP_WIDTH + x] = 1
    queue = [origin]
    cursor = 0
    while cursor < len(queue):
        x, y = queue[cursor]
        cursor += 1
        distance = reached[(x, y)]
        if distance >= unit["move"]:
            continue
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            point = (nx, ny)
            if (point not in reached and 0 <= nx < MAP_WIDTH
                    and 0 <= ny < MAP_HEIGHT and point != BASE_TILE
                    and terrain[ny][nx] != "#" and not occupied[ny * MAP_WIDTH + nx]):
                reached[point] = distance + 1
                queue.append(point)
    # MicroPython의 dict 순회 순서에 의존하지 않는 탐색 순서를 제공한다.
    return (reached, queue) if with_order else reached


def preview_move(unit, destination, units, terrain=MAP_TERRAIN):
    """Move once provisionally; only attack or end commits the new position."""
    if unit["team"] != "ally" or unit["hp"] <= 0 or unit["acted"] or unit["moved"]:
        return False
    origin = unit["x"], unit["y"]
    if destination == origin or destination not in reachable_tiles(unit, units, terrain):
        return False
    unit["move_origin"] = origin
    unit["x"], unit["y"] = destination
    unit["moved"] = True
    return True


def undo_move(unit, units, terrain=MAP_TERRAIN):
    origin = unit.get("move_origin")
    if origin is None or unit["acted"] or not tile_is_open(origin[0],origin[1],units,unit,terrain):
        return False
    unit["x"], unit["y"] = origin
    unit["moved"] = False
    unit.pop("move_origin")
    return True


def commit_move(unit):
    unit.pop("move_origin", None)



def threat_tile_mask(enemy, units, terrain=MAP_TERRAIN, after_move=False):
    """A bounded 150-byte map of possible firing cells, not a prediction of AI choice."""
    mask = bytearray(MAP_WIDTH * MAP_HEIGHT)
    origins = reachable_tiles(enemy, units, terrain) if after_move else ((enemy["x"], enemy["y"]),)
    reach = enemy["range"]
    for ox, oy in origins:
        for y in range(max(0, oy-reach), min(MAP_HEIGHT, oy+reach+1)):
            width = reach - abs(y-oy)
            for x in range(max(0, ox-width), min(MAP_WIDTH, ox+width+1)):
                if x != ox or y != oy:
                    mask[y*MAP_WIDTH+x] = 1
    return mask



def in_range(attacker, defender, weapon=None):
    distance = abs(attacker["x"] - defender["x"]) + abs(attacker["y"] - defender["y"])
    weapon_range = weapon["range"] if weapon is not None else attacker["range"]
    return distance <= weapon_range


def weapon_use_error(unit, weapon):
    if weapon.get("ammo", 1) <= 0:
        return "NO AMMO"
    if unit.get("en", 0) < weapon.get("en_cost", 0):
        return "EN LOW"
    if weapon.get("finisher") and "charge" in unit and unit["charge"] < CHARGE_MAX:
        return "CHG " + str(unit["charge"]) + "/" + str(CHARGE_MAX)
    return None


def can_use_weapon(unit, weapon):
    return weapon_use_error(unit, weapon) is None


def can_target_weapon(weapon, defender):
    return not (weapon.get("ground_only", False) and defender.get("airborne", False))


def attack_target_error(attacker, target, weapon):
    """The same legality check for target highlighting and attack confirmation."""
    if target is None or target["hp"] <= 0 or target["team"] == attacker["team"]:
        return "NO TARGET"
    if not in_range(attacker, target, weapon):
        return "OUT RANGE"
    if not can_target_weapon(weapon, target):
        return "NO AIR"
    return weapon_use_error(attacker, weapon)


def attackable_count_from(unit, x, y, units):
    """Count enemies reachable by at least one usable weapon from a proposed tile."""
    total=0
    for target in units:
        if target["team"] == unit["team"] or target["hp"] <= 0:
            continue
        distance=abs(x-target["x"])+abs(y-target["y"])
        for weapon in unit.get("weapons",()):
            if distance <= weapon["range"] and can_use_weapon(unit,weapon) and can_target_weapon(weapon,target):
                total += 1
                break
    return total



def ai_level(unit):
    return 1 + min(AI_LEVEL_CAP-1, unit.get("xp",0)//AI_XP_STEP)


def award_experience(unit, points):
    """Apply only new level increments; no growth for enemies or beyond cap."""
    if unit["team"] != "ally" or "xp" not in unit or points <= 0:
        return
    # 경험치 증가 전후의 레벨 차이만큼 능력치를 올린다.
    old = ai_level(unit)
    unit["xp"] = min(AI_XP_CAP, unit["xp"]+points)
    gained = ai_level(unit)-old
    if gained:
        unit["max_hp"] += AI_HP_STEP*gained
        unit["hp"] += AI_HP_STEP*gained
        unit["accuracy"] = unit.get("accuracy",0)+gained


def support_preview(ship, target):
    """Return replenishment amounts, or None if support is not legal/useful."""
    if (ship["kind"] != "SHIP" or ship["team"] != "ally" or ship["hp"] <= 0
            or ship["acted"] or ship["en"] < SUPPORT_EN_COST or target is None
            or target is ship or target["team"] != "ally" or target["hp"] <= 0
            or abs(ship["x"]-target["x"])+abs(ship["y"]-target["y"]) != 1):
        return None
    growth = ai_level(ship)-1
    hp = min(SUPPORT_HP+10*growth, max(0, target["max_hp"]-target["hp"]))
    en = min(SUPPORT_EN+growth, max(0, target["max_en"]-target["en"]))
    ammo = sum(1 for w in target["weapons"] if "max_ammo" in w and w["ammo"] < w["max_ammo"])
    return (hp,en,ammo) if hp or en or ammo else None


def apply_support(ship, target):
    preview = support_preview(ship, target)
    if preview is None:
        return False
    # 미리 계산한 보급량만 적용하여 최대치를 넘지 않게 한다.
    hp,en,_ = preview
    target["hp"] += hp
    target["en"] += en
    for weapon in target["weapons"]:
        if "max_ammo" in weapon and weapon["ammo"] < weapon["max_ammo"]:
            weapon["ammo"] += 1
    ship["en"] -= SUPPORT_EN_COST
    ship["acted"] = True
    award_experience(ship,1)
    return True


def uses_energy(unit):
    return unit["kind"] == "SHIP" or any(weapon.get("en_cost", 0) for weapon in unit.get("weapons", ()))


def can_use_skill(unit):
    return (unit["team"] == "ally" and unit["kind"] != "SHIP"
            and unit["hp"] > 0 and not unit["acted"]
            and not unit.get("skill_used", False))


def activate_skill(unit, skill):
    """One choice per mobile ally per map. Activation never ends its turn."""
    if skill not in SKILLS or not can_use_skill(unit):
        return False
    unit["skill_used"] = True
    unit["skill"] = skill
    return True


def has_cover(unit, terrain=None):
    return (terrain is not None and not unit.get("airborne", False)
            and terrain[unit["y"]][unit["x"]] == "C")


def terrain_armor(unit, terrain=None):
    return unit.get("armor", unit.get("guard", 0)) + (COVER_ARMOR if has_cover(unit,terrain) else 0)


def terrain_evasion(unit, terrain=None):
    return unit.get("evasion", 0) + (COVER_EVADE if has_cover(unit,terrain) else 0)


def hit_percent(attacker, defender, weapon=None, terrain=None):
    bonus = weapon.get("hit_bonus", 0) if weapon is not None else 0
    aim = SKILL_BONUS if attacker.get("skill") == "AIM" else 0
    evade = SKILL_BONUS if defender.get("skill") == "EVA" else 0
    return max(5, min(100, 85 + attacker.get("accuracy", 0)
                      + bonus + aim - terrain_evasion(defender, terrain) - evade))


def damage_for(attacker, defender, power, terrain=None):
    armor = terrain_armor(defender, terrain)
    size_gap = max(0, defender.get("size", MEDIUM) - attacker.get("size", MEDIUM))
    return max(1, max(0, power - armor) * (100 - 10 * size_gap) // 100)


def resolve_attack(attacker, defender, special=False, weapon=None, roll=0,
                   hit_penalty=0, guarding=False, mark_acted=True, terrain=None):
    """Resolve one attack using an injected 0–99 roll."""
    if weapon is not None:
        if not can_use_weapon(attacker, weapon) or not can_target_weapon(weapon, defender):
            return 0
        if "ammo" in weapon:
            weapon["ammo"] -= 1
        cost = weapon.get("en_cost", 0)
        if cost:
            attacker["en"] -= cost
        # 공격이 확정되면 빗나가도 충전량을 갱신한다.
        if "charge" in attacker:
            attacker["charge"] = (0 if weapon.get("finisher")
                                  else min(CHARGE_MAX, attacker["charge"]+1))
    if mark_acted:
        commit_move(attacker)
        attacker["acted"] = True
    chance = max(5, hit_percent(attacker, defender, weapon, terrain) - hit_penalty)
    # 공격을 확정할 때만 스킬을 소비한다. 미리보기에서는 변경하지 않는다.
    if attacker.get("skill") == "AIM":
        attacker.pop("skill")
    if defender.get("skill") == "EVA":
        defender.pop("skill")
    if roll >= chance:
        return 0
    power = weapon["power"] if weapon is not None else attacker["attack"] + (100 if special else 0)
    damage = damage_for(attacker, defender, power, terrain)
    if guarding:
        damage = max(1, damage // 2)
    was_alive = defender["hp"] > 0
    defender["hp"] = max(0, defender["hp"] - damage)
    if was_alive:
        award_experience(attacker,1+(2 if defender["hp"]==0 else 0))
    return damage


def resolve_base_attack(attacker, base_hp):
    """Apply one deterministic strike to the fixed home base."""
    damage = max(1, attacker["attack"] - BASE_GUARD)
    return max(0, base_hp - damage)


def find_ship(units):
    # 현재 RP2040 MicroPython에서는 next(iterator, default)를 지원하지 않는다.
    for unit in units:
        if unit["kind"] == "SHIP":
            return unit
    return None


def mission_result(units, base_hp=BASE_MAX_HP):
    mobile_allies = [unit for unit in alive_units(units, "ally")
                     if unit["kind"] != "SHIP"]
    ship = find_ship(units)
    if base_hp <= 0 or (ship is not None and ship["hp"] <= 0) or not mobile_allies:
        return "defeat"
    if not alive_units(units, "enemy"):
        return "victory"
    return None


def reset_turn(units):
    for unit in units:
        commit_move(unit)
        unit["moved"] = False
        unit["acted"] = False
