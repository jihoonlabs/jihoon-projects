"""Small, hardware-independent rules for the Thumby SRPG prototype."""

MAP_WIDTH = 15
MAP_HEIGHT = 10
BASE_TILE = (0, 0)
BASE_MAX_HP = 100
BASE_GUARD = 5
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


def create_units():
    """Fresh stage-1 roster (10 allies, 8 enemies); see roster.py."""
    from roster import create_stage1_units
    return create_stage1_units()


def alive_units(units, team=None):
    return [unit for unit in units
            if unit["hp"] > 0 and (team is None or unit["team"] == team)]


def unit_at(units, x, y):
    for unit in units:
        if unit["hp"] > 0 and unit["x"] == x and unit["y"] == y:
            return unit
    return None


def tile_is_open(x, y, units, moving_unit=None):
    if x < 0 or y < 0 or x >= MAP_WIDTH or y >= MAP_HEIGHT:
        return False
    if (x, y) == BASE_TILE:
        return False
    if MAP_TERRAIN[y][x] == "#":
        return False
    for unit in units:
        if (unit is not moving_unit and unit["hp"] > 0
                and unit["x"] == x and unit["y"] == y):
            return False
    return True


def reachable_tiles(unit, units):
    """Breadth-first movement range, respecting terrain and occupied tiles."""
    reached = {(unit["x"], unit["y"]): 0}
    queue = [(unit["x"], unit["y"])]
    cursor = 0
    while cursor < len(queue):
        x, y = queue[cursor]
        cursor += 1
        distance = reached[(x, y)]
        if distance >= unit["move"]:
            continue
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            point = (nx, ny)
            if point not in reached and tile_is_open(nx, ny, units, unit):
                reached[point] = distance + 1
                queue.append(point)
    return reached


def in_range(attacker, defender, weapon=None):
    distance = abs(attacker["x"] - defender["x"]) + abs(attacker["y"] - defender["y"])
    weapon_range = weapon["range"] if weapon is not None else attacker["range"]
    return distance <= weapon_range


def resolve_attack(attacker, defender, special=False, weapon=None):
    """Apply a deterministic hit so the prototype can focus on readable combat."""
    power = weapon["power"] if weapon is not None else attacker["attack"] + (10 if special else 0)
    armor = defender.get("armor", defender["guard"])
    damage = max(1, power - armor)
    defender["hp"] = max(0, defender["hp"] - damage)
    attacker["acted"] = True
    return damage


def resolve_base_attack(attacker, base_hp):
    """Apply one deterministic strike to the fixed home base."""
    damage = max(1, attacker["attack"] - BASE_GUARD)
    return max(0, base_hp - damage)


def mission_result(units, base_hp=BASE_MAX_HP):
    mobile_allies = [unit for unit in alive_units(units, "ally")
                     if unit["kind"] != "SHIP"]
    ships = [unit for unit in units if unit["kind"] == "SHIP"]
    # Losing either battleship ends the mission, as does losing every mobile unit.
    ship_lost = any(unit["hp"] <= 0 for unit in ships)
    if base_hp <= 0 or ship_lost or not mobile_allies:
        return "defeat"
    if not alive_units(units, "enemy"):
        return "victory"
    return None


def reset_turn(units):
    for unit in units:
        unit["moved"] = False
        unit["acted"] = False
