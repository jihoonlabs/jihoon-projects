"""Stage layouts and route rules for the campaign prototype."""
from enemy_ai import place_roles
from rules import MAP_HEIGHT, MAP_TERRAIN, MAP_WIDTH, MECH_SIZES, AI_XP_CAP, award_experience, create_units, uses_energy

HP_CAP = 10
HP_STEP = 50
EN_STEP = 3
ARMOR_STEP = 10
HIT_STEP = 1
EVADE_STEP = 1
ROUTES = ("REAL", "SUPER")

# 각 맵의 제목, 장애물 위치, 적 출격 위치를 함께 관리한다.
# None이면 기존 첫 번째 맵을 사용한다.
OPENINGS = {
    "REAL": (
        ("OUTPOST", None, ((7, 1), (9, 3), (11, 5), (12, 6))),
        ("CROSSFIRE", ((5, 1), (5, 2), (5, 4), (8, 2), (8, 3),
                       (6, 6), (7, 6), (10, 7), (10, 8)),
         ((8, 1), (9, 3), (10, 4), (10, 6), (12, 7))),
        ("LONG ROAD", ((4, 3), (4, 4), (4, 5), (8, 1), (8, 2),
                       (8, 7), (8, 8), (11, 5)),
         ((7, 2), (7, 6), (9, 4), (10, 2), (11, 6), (12, 4))),
    ),
    "SUPER": (
        ("AMBUSH", ((6, 1), (7, 1), (4, 3), (4, 4), (9, 4), (9, 5),
                    (5, 6), (6, 6), (3, 8)),
         ((5, 3), (7, 4), (8, 5), (9, 7))),
        ("IRON ALLEY", ((4, 2), (5, 2), (5, 3), (5, 5), (5, 6),
                        (8, 3), (8, 6), (10, 7)),
         ((6, 4), (7, 2), (7, 6), (9, 4), (10, 5))),
        ("RING ROAD", ((5, 3), (6, 3), (7, 3), (5, 4), (7, 4),
                       (5, 5), (6, 5), (7, 5), (10, 6), (10, 7)),
         ((6, 2), (6, 6), (8, 3), (8, 5), (10, 4), (11, 4))),
    ),
}

SHARED_STAGES = (
    ("LINKUP", ((4, 2), (5, 2), (5, 3), (5, 5), (6, 5), (8, 5),
                (9, 5), (10, 5)),
     ((7, 1), (8, 3), (9, 4), (9, 7), (11, 2), (11, 6))),
    ("TWIN PASS", ((5, 1), (5, 3), (5, 4), (5, 5), (5, 7), (5, 8),
                   (8, 1), (8, 4), (8, 7), (9, 4)),
     ((7, 2), (7, 6), (9, 2), (9, 6), (11, 2), (11, 6), (12, 4))),
    ("RELAY", ((4, 1), (4, 2), (6, 4), (7, 4), (8, 4), (6, 5),
               (8, 5), (6, 6), (7, 6), (8, 6), (10, 8)),
     ((6, 2), (7, 3), (7, 7), (9, 4), (9, 6), (11, 3), (11, 7))),
    ("BLOCKADE", ((4, 3), (5, 3), (6, 3), (8, 3), (8, 4), (8, 5),
                  (8, 6), (10, 6), (11, 6)),
     ((6, 2), (6, 5), (7, 7), (9, 2), (9, 5), (10, 7), (12, 3), (12, 5))),
    ("DAWN", ((5, 2), (6, 2), (7, 2), (5, 7), (6, 7), (7, 7),
              (9, 4), (9, 5), (11, 3), (11, 6)),
     ((6, 3), (6, 6), (8, 3), (8, 6), (10, 2), (10, 7), (12, 4), (13, 5))),
)
OPENING_COUNT = len(OPENINGS["REAL"])
STAGE_COUNT = OPENING_COUNT + len(SHARED_STAGES)


def upgrade_hp(levels, unit):
    """Invest one level on this ally only. Return false at level 10."""
    return _upgrade(levels, unit)


def upgrade_en(levels, unit):
    return uses_energy(unit) and _upgrade(levels, unit)


def upgrade_armor(levels, unit):
    return _upgrade(levels, unit)


def upgrade_accuracy(levels, unit):
    return _upgrade(levels, unit)


def upgrade_evasion(levels, unit):
    return _upgrade(levels, unit)


def _upgrade(levels, unit):
    if unit["team"] != "ally":
        return False
    unit_id = unit["id"]
    level = levels.get(unit_id, 0)
    if level >= HP_CAP:
        return False
    levels[unit_id] = level + 1
    return True


def stage_layout(index, route):
    if not 0 <= index < STAGE_COUNT:
        raise IndexError("invalid stage index")
    if index < OPENING_COUNT:
        return OPENINGS[route][index]
    return SHARED_STAGES[index - OPENING_COUNT]


def stage_title(index, route):
    return stage_layout(index, route)[0]


def stage_terrain(index, route):
    _, walls, spawns = stage_layout(index, route)
    if walls is None:
        rows = [list(row) for row in MAP_TERRAIN]
    else:
        rows = [["."] * MAP_WIDTH for _ in range(MAP_HEIGHT)]
        for x, y in walls:
            rows[y][x] = "#"
    # 엄폐 지형은 통과할 수 있으며 장애물이나 출격 위치를 덮지 않는다.
    for x,y in ((4,0),(6,0),(5,2),(7,3),(5,5),(8,7),(12,8)):
        if rows[y][x] == "." and (x,y) not in spawns:
            rows[y][x] = "C"
    return tuple("".join(row) for row in rows)


def stage_units(index, levels, route="REAL", energy_levels=None, armor_levels=None,
                accuracy_levels=None, evasion_levels=None, experience=None):
    positions = stage_layout(index, route)[2]
    roster = create_units()
    allies = [u for u in roster if u["team"] == "ally"
              and (index >= OPENING_COUNT or u["kind"] in (route, "SHIP"))]
    enemies = [u for u in roster if u["team"] == "enemy"][:len(positions)]
    for unit, point in zip(enemies, positions):
        unit["x"], unit["y"] = point
    place_roles(enemies, index)
    for unit in allies:
        unit["max_hp"] += levels.get(unit["id"], 0) * HP_STEP
        unit["hp"] = unit["max_hp"]
        if energy_levels:
            unit["max_en"] += energy_levels.get(unit["id"], 0) * EN_STEP
        unit["en"] = unit["max_en"]
        if armor_levels:
            unit["armor"] += armor_levels.get(unit["id"], 0) * ARMOR_STEP
            unit["guard"] = unit["armor"]
        unit["accuracy"] = unit.get("accuracy", 0)
        unit["evasion"] = unit.get("evasion", 0)
        if accuracy_levels:
            unit["accuracy"] += accuracy_levels.get(unit["id"], 0) * HIT_STEP
        if evasion_levels:
            unit["evasion"] += evasion_levels.get(unit["id"], 0) * EVADE_STEP
        if experience:
            award_experience(unit,experience.get(unit["id"],0))
    return allies + enemies

# 스테이지 경계만 저장한다. 전투 중 상태나 난수는 저장하지 않는다.
CHECKPOINT_VERSION = 2
CHECKPOINT_KEY = "campaign_review_v1"


def checkpoint_data(route_index, index, levels, experience=None):
    # 개조/경험치 딕셔너리를 복사해 이후 변경과 저장 기록을 분리한다.
    return [CHECKPOINT_VERSION, route_index, index,
            [dict(group) for group in levels],dict(experience or {})]


def valid_checkpoint(data):
    if not isinstance(data, list) or len(data) not in (4,5):
        return False
    version, route, index, levels = data[:4]
    if type(version) != int or (version,len(data)) not in ((1,4),(CHECKPOINT_VERSION,5)):
        return False
    if version == CHECKPOINT_VERSION:
        xp = data[4]
        if not isinstance(xp,dict):
            return False
        for uid,value in xp.items():
            if (uid != "SH" and uid not in MECH_SIZES) or type(value)!=int or not 0<=value<=AI_XP_CAP:
                return False
    if type(route) != int or not 0 <= route < len(ROUTES):
        return False
    if type(index) != int or not 0 <= index < STAGE_COUNT:
        return False
    if not isinstance(levels, list) or len(levels) != 5:
        return False
    for group in levels:
        if not isinstance(group, dict):
            return False
        for uid, level in group.items():
            if (uid != "SH" and uid not in MECH_SIZES) or type(level) != int or not 0 <= level <= HP_CAP:
                return False
    if levels[1].get("RK", 0):
        return False
    return True


# 새 저장을 한 번 사용한 뒤에는 옛 진행이 다시 나타나지 않게 한다.
SAVE_NAMESPACE_READY = "steellink_save_v1"


def read_named_checkpoint(backend):
    """두 저장 이름 중 새 이름을 우선하며 항상 새 이름으로 복귀한다."""
    backend.setName("SteelLink")
    data = backend.getItem(CHECKPOINT_KEY)
    if data is None and not backend.hasItem(SAVE_NAMESPACE_READY):
        try:
            backend.setName("ThumbySRPG")
            data = backend.getItem(CHECKPOINT_KEY)
        finally:
            backend.setName("SteelLink")
    return data


def persist_named_checkpoint(backend, data):
    """1: 저장 성공, 0: 실패·RAM 복원, -1: 복원 실패로 세션 저장 중단."""
    import gc
    try:
        had_previous = backend.hasItem(CHECKPOINT_KEY)
        previous = backend.getItem(CHECKPOINT_KEY)
        needs_marker = not backend.hasItem(SAVE_NAMESPACE_READY)
    except (AttributeError, OSError, TypeError, ValueError, MemoryError):
        return 0
    try:
        if data is None:
            backend.delItem(CHECKPOINT_KEY)
        else:
            backend.setItem(CHECKPOINT_KEY, data)
        # 엔딩에서 체크포인트를 지워도 옛 저장은 재등장하지 않는다.
        if needs_marker:
            backend.setItem(SAVE_NAMESPACE_READY, True)
        gc.collect()
        backend.save(True)
        return 1
    except (OSError, TypeError, ValueError, MemoryError):
        # 실패한 체크포인트와 새 표시가 이후 저장에 섞이지 않게 복원한다.
        try:
            if had_previous:
                backend.setItem(CHECKPOINT_KEY, previous)
            else:
                backend.delItem(CHECKPOINT_KEY)
            if needs_marker:
                backend.delItem(SAVE_NAMESPACE_READY)
        except (OSError, TypeError, ValueError, MemoryError):
            return -1
        return 0
