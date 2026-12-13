"""Ten-unit allied roster and stage-1 layout for the SRPG prototype.

Design rules (see DESIGN.md):
- Super-type weapons are all melee (range 1).
- Real-type weapons are ranged, except one basic melee weapon.
- Only support units repair; they heal one adjacent ally per turn.
- Losing either battleship, or the whole mobile force, is defeat.
"""

from rules import MAP_HEIGHT, MAP_TERRAIN, MAP_WIDTH

SUPER = "SUPER"
REAL = "REAL"

# id, side, size (S/M/L), role (melee/ranged/support/ship), stats, weapons, repair
ROSTER = (
    {"id": "SS", "side": SUPER, "size": "S", "role": "melee",
     "hp": 45, "en": 30, "armor": 4, "mobility": 16, "move": 4,
     "weapons": (("STRIKE", 18, 1, False), ("RUSH FINISH", 30, 1, True))},
    {"id": "SM", "side": SUPER, "size": "M", "role": "melee",
     "hp": 55, "en": 40, "armor": 7, "mobility": 14, "move": 3,
     "weapons": (("PUNCH", 20, 1, False), ("TECH SLASH", 26, 1, False),
                 ("GRAND FINISH", 36, 1, True))},
    {"id": "SL", "side": SUPER, "size": "L", "role": "melee",
     "hp": 70, "en": 40, "armor": 10, "mobility": 8, "move": 2,
     "weapons": (("HAMMER", 24, 1, False), ("CRUSH FINISH", 40, 1, True))},
    {"id": "RS", "side": REAL, "size": "S", "role": "ranged",
     "hp": 40, "en": 30, "armor": 3, "mobility": 22, "move": 5,
     "weapons": (("SABER", 14, 1, False), ("RIFLE", 18, 2, False),
                 ("VOLLEY", 26, 2, True))},
    {"id": "RMP", "side": REAL, "size": "M", "role": "ranged",
     "hp": 55, "en": 35, "armor": 6, "mobility": 18, "move": 3,
     "weapons": (("SABER", 16, 1, False), ("BEAM RIFLE", 20, 3, False),
                 ("FIN FUNNEL", 34, 3, True))},
    {"id": "RMB", "side": REAL, "size": "M", "role": "ranged",
     "hp": 55, "en": 35, "armor": 6, "mobility": 18, "move": 3,
     "weapons": (("SABER", 16, 1, False), ("BEAM RIFLE", 22, 3, False),
                 ("HYPER BEAM", 42, 4, True))},
    {"id": "SUP-S", "side": SUPER, "size": "S", "role": "support",
     "hp": 45, "en": 30, "armor": 5, "mobility": 16, "move": 3,
     "weapons": (("FIST", 12, 1, False),), "repair": 20},
    {"id": "SUP-R", "side": REAL, "size": "S", "role": "support",
     "hp": 45, "en": 30, "armor": 5, "mobility": 20, "move": 4,
     "weapons": (("SABER", 12, 1, False), ("MISSILE", 16, 2, False)),
     "repair": 20},
    {"id": "SHIP-A", "side": REAL, "size": "L", "role": "ship",
     "hp": 100, "en": 60, "armor": 10, "mobility": 0, "move": 0,
     "weapons": (("CANNON", 26, 5, False),)},
    {"id": "SHIP-B", "side": REAL, "size": "L", "role": "ship",
     "hp": 90, "en": 60, "armor": 9, "mobility": 8, "move": 2,
     "weapons": (("CANNON", 24, 4, False),)},
)

# Stage 1 placements; ship A sits on the base tile.
STAGE1_ALLIES = {
    "SHIP-A": (0, 0), "SHIP-B": (1, 0),
    "SUP-S": (1, 1), "SUP-R": (0, 1),
    "SS": (0, 2), "SM": (1, 2), "SL": (2, 2),
    "RS": (2, 3), "RMP": (3, 2), "RMB": (3, 3),
}
STAGE1_ENEMIES = ((8, 1), (9, 3), (8, 5), (10, 4),
                  (11, 1), (12, 3), (11, 6), (13, 5))


def roster_entry(unit_id):
    return next(entry for entry in ROSTER if entry["id"] == unit_id)


def make_ally(unit_id, x, y):
    entry = roster_entry(unit_id)
    return {
        "id": unit_id, "team": "ally", "kind": "SHIP" if entry["role"] == "ship"
        else entry["side"], "side": entry["side"], "size": entry["size"],
        "role": entry["role"], "x": x, "y": y,
        "hp": entry["hp"], "max_hp": entry["hp"],
        "en": entry["en"], "max_en": entry["en"],
        "armor": entry["armor"], "mobility": entry["mobility"],
        "attack": entry["weapons"][0][1], "move": entry["move"],
        "range": entry["weapons"][0][2], "guard": entry["armor"],
        "repair": entry.get("repair", 0),
        "weapons": [{"name": name, "short": name[:4], "power": power,
                     "range": weapon_range, "style": "beam" if weapon_range > 1
                     else "blade", "finisher": finisher}
                    for name, power, weapon_range, finisher in entry["weapons"]],
        "moved": False, "acted": False,
    }


def make_enemy(x, y):
    return {"id": "E", "team": "enemy", "kind": "ENEMY", "side": None,
            "size": "M", "role": "melee", "x": x, "y": y,
            "hp": 50, "max_hp": 50, "en": 20, "max_en": 20, "armor": 5,
            "mobility": 12, "attack": 20, "move": 3, "range": 2, "guard": 5,
            "repair": 0, "weapons": [], "moved": False, "acted": False}


def create_stage1_units():
    allies = [make_ally(unit_id, x, y)
              for unit_id, (x, y) in STAGE1_ALLIES.items()]
    enemies = [make_enemy(x, y) for x, y in STAGE1_ENEMIES]
    return allies + enemies


def stage1_layout_problems():
    """Empty list when every start tile is on the map and open."""
    problems = []
    tiles = list(STAGE1_ALLIES.values()) + list(STAGE1_ENEMIES)
    if len(set(tiles)) != len(tiles):
        problems.append("overlapping start tiles")
    for x, y in tiles:
        if not (0 <= x < MAP_WIDTH and 0 <= y < MAP_HEIGHT):
            problems.append("off map at %d,%d" % (x, y))
        elif MAP_TERRAIN[y][x] == "#":
            problems.append("wall at %d,%d" % (x, y))
    return problems


def defeat(units):
    """Battleship loss or total wipe-out ends the mission."""
    ships = [u for u in units if u["kind"] == "SHIP"]
    ship_ids = {u["id"] for u in ships}
    if len(ship_ids) and any(u["hp"] <= 0 for u in units if u["id"] in ship_ids):
        return True
    alive_allies = [u for u in units if u["team"] == "ally" and u["hp"] > 0]
    return not alive_allies
