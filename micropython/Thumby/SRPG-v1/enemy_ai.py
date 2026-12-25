"""Enemy roles for the tactical prototype, independent of display and input."""
from rules import BASE_TILE, LARGE, MAP_HEIGHT, MAP_WIDTH, SMALL, reachable_tiles

SCOUT = "scout"
ARTILLERY = "artillery"
BOSS = "boss"


def place_roles(enemies, stage_index):
    # Teach one new enemy at a time; the frontmost spawn is usually first.
    scout = enemies[0]
    scout.update(role=SCOUT, airborne=True, size=SMALL, hp=360, max_hp=360, move=4, range=1, attack=160)
    if stage_index >= 1:
        artillery = enemies[-1]
        artillery.update(role=ARTILLERY, size=LARGE, hp=420, max_hp=420, move=1,
                         range=4, attack=180)
    if stage_index >= 5:
        veteran = enemies[-2]
        veteran.update(size=LARGE, hp=650, max_hp=650, armor=90, guard=90,
                       move=2, range=2, attack=230)
        if stage_index == 7:
            veteran.update(id="BX", role=BOSS, hp=1250, max_hp=1250,
                           armor=120, guard=120, range=3, attack=270)


def distance_to(tile, unit):
    return abs(tile[0] - unit["x"]) + abs(tile[1] - unit["y"])



def firing_path_costs(enemy, targets, units, terrain):
    """Reverse BFS from walkable firing positions, with one byte per tile."""
    width, height = MAP_WIDTH, MAP_HEIGHT
    blocked = bytearray(width * height)
    for y in range(height):
        for x in range(width):
            if terrain[y][x] == "#" or (x, y) == BASE_TILE:
                blocked[y * width + x] = 1
    for unit in units:
        if unit is not enemy and unit["hp"] > 0:
            blocked[unit["y"] * width + unit["x"]] = 1

    costs = bytearray(width * height)
    for cell in range(len(costs)):
        costs[cell] = 255
    queue = []
    reach = enemy["range"]
    for target in targets:
        tx, ty = target["x"], target["y"]
        for y in range(max(0, ty - reach), min(height, ty + reach + 1)):
            span = reach - abs(y - ty)
            for x in range(max(0, tx - span), min(width, tx + span + 1)):
                cell = y * width + x
                if not blocked[cell] and costs[cell] == 255 and (x, y) != (tx, ty):
                    costs[cell] = 0
                    queue.append(cell)

    cursor = 0
    while cursor < len(queue):
        cell = queue[cursor]
        cursor += 1
        x, y = cell % width, cell // width
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < width and 0 <= ny < height:
                neighbor = ny * width + nx
                if not blocked[neighbor] and costs[neighbor] == 255:
                    costs[neighbor] = costs[cell] + 1
                    queue.append(neighbor)
    return costs


def approach_firing_position(enemy, targets, units, terrain, reached):
    # No immediate shot: take a legal step along the shortest remaining route.
    # 255 means unreachable; the existing Manhattan preference is the fallback.
    costs = firing_path_costs(enemy, targets, units, terrain)
    return min(reached, key=lambda tile: (
        costs[tile[1] * MAP_WIDTH + tile[0]],
        min(distance_to(tile, target) for target in targets), reached[tile]))

def plan_special_enemy(enemy, allies, units, terrain):
    """Return a reachable destination and an in-range target (if any)."""
    origin = (enemy["x"], enemy["y"])
    reached = reachable_tiles(enemy, units, terrain)
    reach = enemy["range"]
    if enemy["role"] == SCOUT:
        # Prefer pursuing mobile units; use the ship if none are left.
        pursuit = [u for u in allies if u["kind"] != "SHIP"] or allies

        def scout_score(tile):
            distance = min(distance_to(tile, unit) for unit in pursuit)
            return distance, reached[tile]

        destination = min(reached, key=scout_score)
        if scout_score(destination)[0] > reach:
            destination = approach_firing_position(enemy, pursuit, units, terrain, reached)
        targets = [u for u in pursuit if distance_to(destination, u) <= reach]
    else:
        def artillery_score(tile):
            distance = min(distance_to(tile, unit) for unit in allies)
            can_fire = distance <= reach
            # A firing position wins. Among those positions, favor more space.
            return not can_fire, -distance if can_fire else distance, reached[tile]

        destination = min(reached, key=artillery_score)
        if artillery_score(destination)[0]:
            destination = approach_firing_position(enemy, allies, units, terrain, reached)
        targets = []
    if not targets:
        targets = [u for u in allies if distance_to(destination, u) <= reach]
    target = min(targets, key=lambda u: distance_to(destination, u)) if targets else None
    return destination, target

def plan_regular_enemy(enemy, allies, units, terrain):
    """Close on an available ally, rather than marching blindly to the base."""
    reached = reachable_tiles(enemy, units, terrain)
    reach = enemy["range"]
    def score(tile):
        distance = min(distance_to(tile, u) for u in allies)
        if distance <= reach:
            return 0, reached[tile], distance
        return 1, distance, reached[tile]
    destination = min(reached, key=score)
    if score(destination)[0]:
        destination = approach_firing_position(enemy, allies, units, terrain, reached)
    targets = [u for u in allies if distance_to(destination, u) <= reach]
    target = min(targets, key=lambda u: distance_to(destination,u)) if targets else None
    return destination, target
