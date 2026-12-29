"""Playable first-pass tactical SRPG for the standard monochrome Thumby."""

import sys

# 메뉴는 절대 경로로 게임을 import하므로 같은 폴더의 모듈을 먼저 찾는다.
GAME_DIR = "/Games/SteelLink"
GAME_ENTRY = GAME_DIR + "/SteelLink"
if __name__ in ("__main__", GAME_ENTRY) and GAME_DIR not in sys.path:
    sys.path.insert(0, GAME_DIR)

import gc
from random import getrandbits
import thumby
import assets

from enemy_ai import ARTILLERY, BOSS, SCOUT, plan_regular_enemy, plan_special_enemy
from finisher_fx import (draw_finisher_fx, draw_finisher_ready, action_ticks,
                         draw_hit_spark, draw_infantry_miss, kite_action_offset, draw_flash,
                         evade_offset, draw_evade_trail, draw_basic_fx, draw_incoming_fx)

from assets import (ENEMY_BATTLE, ENEMY_ICON, REAL_BATTLE, REAL_CUTIN,
                    REAL_ICON, SHIP_BATTLE, SHIP_CUTIN, SHIP_ICON,
                    SUPER_BATTLE, SUPER_CUTIN, SUPER_ICON, CUSTOM_BATTLE)
from assets import draw_bitmap
from campaign import (ARMOR_STEP, CHECKPOINT_KEY, EN_STEP, EVADE_STEP, HIT_STEP, HP_CAP,
                      HP_STEP, ROUTES, STAGE_COUNT, stage_terrain, stage_title,
                      stage_units, upgrade_accuracy, upgrade_armor, upgrade_en,
                      upgrade_evasion, upgrade_hp, checkpoint_data, valid_checkpoint)
from rules import (BASE_MAX_HP, BASE_TILE, MAP_HEIGHT,
                   MAP_WIDTH, MEDIUM, MECH_SIZES, CHARGE_MAX, weapon_use_error, AI_XP_STEP, AI_LEVEL_CAP, ai_level, SKILLS, SKILL_BONUS, SUPPORT_EN_COST, activate_skill, apply_support, alive_units, attack_target_error, attackable_count_from,
                   can_use_skill, can_target_weapon, can_use_weapon, commit_move, preview_move, undo_move,
                   damage_for, find_ship, hit_percent, in_range, mission_result, reachable_tiles,
                   resolve_attack, resolve_base_attack, reset_turn, support_preview, terrain_armor, terrain_evasion, threat_tile_mask, unit_at, uses_energy)

SCREEN_W = 72
SCREEN_H = 40
BATTLE_FOOTER_Y = SCREEN_H - 7  # 기본 5×7 글꼴이 화면 하단에서 잘리지 않게 한다.
TILE = 8
VIEW_TILES_W = SCREEN_W // TILE
VIEW_TILES_H = SCREEN_H // TILE

STATE_TITLE = 0
STATE_MAP = 1
STATE_COMMAND = 2
STATE_MOVE = 3
STATE_TARGET = 4
STATE_ATTACK = 5
STATE_VICTORY = 6
STATE_DEFEAT = 7
STATE_WEAPONS = 8
STATE_STATUS = 9
STATE_INTERMISSION = 10
STATE_REACTION = 11
STATE_COUNTER_WEAPON = 12
STATE_NEW_CONFIRM = 13
STATE_SKILL = 14
STATE_TURN_MENU = 15
STATE_END_CONFIRM = 16
STATE_INSPECT = 17
STATE_INSPECT_RANGE = 18
STATE_SUPPORT = 19
STATE_INTRO = 20
INTRO_SCENE_TICKS = 50
CINEMATIC_HOLD = 2  # 연출 프레임 하나를 두 번 표시한다.
INTRO_TICKS = INTRO_SCENE_TICKS * 2 * CINEMATIC_HOLD
ENDING_TICKS = 84 * CINEMATIC_HOLD
cinematic_frame = ENDING_TICKS
ENEMY_ROLE_LABELS = {SCOUT: "SCOUT", ARTILLERY: "ART", BOSS: "BOSS"}

REACTIONS = ("COUNTER", "GUARD", "EVADE")
EVADE_PENALTY = 25

COMMANDS = ("MOVE", "ATTACK", "STATUS", "END", "SKILL")
COMMAND_LABELS = ("MOVE", "ATK", "STAT", "END", "SKIL")

mission_index = 0
route_index = 0
turn_number = 1
turn_menu_index = 0
hp_levels = {}
deployed_hp_levels = {}
en_levels = {}
deployed_en_levels = {}
armor_levels = {}
deployed_armor_levels = {}
accuracy_levels, deployed_accuracy_levels = {}, {}
evasion_levels, deployed_evasion_levels = {}, {}
experience = {}  # 다음 스테이지 출격 시 확정한 경험치
# 표시명, 능력치 키, 단계별 증가량, 구매/출격 개조 기록
UPGRADE_OPTIONS = (
    ("HP", "max_hp", HP_STEP, hp_levels, deployed_hp_levels, upgrade_hp),
    ("EN", "max_en", EN_STEP, en_levels, deployed_en_levels, upgrade_en),
    ("ARM", "armor", ARMOR_STEP, armor_levels, deployed_armor_levels, upgrade_armor),
    ("HIT", "accuracy", HIT_STEP, accuracy_levels, deployed_accuracy_levels, upgrade_accuracy),
    ("EVA", "evasion", EVADE_STEP, evasion_levels, deployed_evasion_levels, upgrade_evasion),
)
terrain = stage_terrain(0, ROUTES[0])
units = stage_units(0, hp_levels, ROUTES[0])
intermission_index = 0
intermission_stat = 0
checkpoint = None
save_backend = None
save_failed = False
cursor_x = 1
cursor_y = 2
camera_x = 0
camera_y = 0
selected_unit = None
inspect_unit = None
inspect_after_move = False
inspect_mask = None
inspect_now_mask = None
inspect_move_mask = None
move_range_cache = None
menu_index = 0
skill_index = 0
attack_target = None
attack_is_special = False
selected_weapon = None
attack_weapon = None
weapon_index = 0
attack_damage = 0
attack_timer = 0
attack_phase = 0
message = "SELECT UNIT"
base_hp = BASE_MAX_HP
state = STATE_TITLE
enemy_index = None
# 적 턴 중 한 번의 공격에 대한 아군 대응을 기다린다.
reaction_choice = 0
counter_options = ()
counter_weapon = None
exchange_leg = 0  # 0: 아군 공격, 1: 적 공격, 2: 아군 반격, 3: 적 반격

thumby.display.setFPS(20)


def draw_text(text, x, y, color=1):
    thumby.display.drawText(text, x, y, color)


def move_cursor(dx, dy):
    global cursor_x, cursor_y
    cursor_x = max(0, min(MAP_WIDTH - 1, cursor_x + dx))
    cursor_y = max(0, min(MAP_HEIGHT - 1, cursor_y + dy))


def update_camera():
    global camera_x, camera_y
    camera_x = max(0, min(MAP_WIDTH - VIEW_TILES_W,
                          cursor_x - VIEW_TILES_W // 2))
    camera_y = max(0, min(MAP_HEIGHT - VIEW_TILES_H,
                          cursor_y - VIEW_TILES_H // 2))


def draw_hangar_background():
    display = thumby.display
    display.fill(0)
    # 흑백 화면에서도 잘 보이도록 배경을 단순하게 그린다.
    display.drawLine(0, 8, 71, 4, 1)
    display.drawLine(0, 12, 71, 8, 1)
    display.drawLine(4, 13, 4, 25, 1)
    display.drawLine(67, 9, 67, 24, 1)
    display.drawLine(0, 27, 71, 27, 1)
    display.drawLine(0, 34, 71, 34, 1)
    display.drawLine(0, 39, 71, 31, 1)
    display.drawLine(20, 39, 35, 28, 1)
    display.drawLine(51, 39, 37, 28, 1)
    for y in range(2, 10, 3):
        for x in range((y % 4), 70, 7):
            display.setPixel(x, y, 1)
    for x in range(5, 71, 8):
        display.setPixel(x, 30 + ((x // 8) % 3), 1)


def draw_weapon_menu():
    display = thumby.display
    display.fill(0)
    resource = "AMMO" if selected_unit["max_en"] == 0 else "EN " + str(selected_unit["en"])
    weapons = selected_unit["weapons"]
    active = weapons[weapon_index]
    if can_use_weapon(selected_unit, active):
        count = 0
        for target in units:
            if attack_target_error(selected_unit,target,active) is None:
                count += 1
        if "charge" in selected_unit:
            resource = "A" if selected_unit["max_en"] == 0 else "E"+str(selected_unit["en"])
            header = "C"+str(selected_unit["charge"])+"/"+str(CHARGE_MAX)+" "+resource+" T"+str(count)
        else:
            header = selected_unit["id"] + " " + resource + " T" + str(count)
    else:
        header = weapon_use_error(selected_unit, active)
    draw_text(header, 1, 0)
    for index, weapon in enumerate(weapons):
        y = 8 + index * 8
        cost = weapon.get("en_cost", 0)
        if "ammo" in weapon:
            line = (weapon["short"][:3] + " " + str(weapon["power"])
                    + "R" + str(weapon["range"]) + "A" + str(weapon["ammo"]))
        elif cost:
            line = (weapon["short"][:3] + str(weapon["power"])
                    + "R" + str(weapon["range"]) + "E" + str(cost))
        else:
            line = weapon["short"] + " " + str(weapon["power"]) + " R" + str(weapon["range"])
        if index == weapon_index:
            display.drawFilledRectangle(0, y, 72, 8, 1)
            draw_text(line, 2, y, 0)
        else:
            draw_text(line, 2, y, 1)
    if len(weapons) < 4:
        draw_text("A:OK B:BACK", 1, 32)


def draw_status_screen(unit):
    display = thumby.display
    display.fill(0)
    kind = {"REAL":"R","SUPER":"S","SHIP":"B"}[unit["kind"]]
    draw_text(unit["id"]+" "+kind+" "+"SML"[unit.get("size",MEDIUM)]+" L"+str(ai_level(unit)),1,0)
    draw_text("HP" + str(unit["hp"]) + "/" + str(unit["max_hp"]), 1, 8)
    if unit["max_en"]:
        draw_text("EN " + str(unit["en"]) + "/" + str(unit["max_en"]), 1, 16)
    else:
        rounds = "/".join(str(w["ammo"]) for w in unit["weapons"] if "ammo" in w)
        draw_text("AMMO " + rounds, 1, 16)
    draw_text("ARM" + str(terrain_armor(unit,terrain)) + " MOV" + str(unit["move"]), 1, 24)
    # 명중 공식에서 실제로 사용하는 명중/회피 수치를 표시한다.
    # 기존 기동성 수치는 이 명중 공식에 사용하지 않는다.
    aim = SKILL_BONUS if unit.get("skill") == "AIM" else 0
    evade = SKILL_BONUS if unit.get("skill") == "EVA" else 0
    draw_text("HIT" + str(unit.get("accuracy",0)+aim) +
              " EVA" + str(terrain_evasion(unit,terrain)+evade), 1, 32)


MAP_GLYPHS = {
    'R': (6, 5, 6, 5, 5),
    'K': (5, 5, 6, 5, 5),
    'V': (5, 5, 5, 5, 2),
    'Z': (7, 1, 2, 4, 7),
    'F': (7, 4, 6, 4, 4),
    'S': (7, 4, 7, 1, 7),
    'G': (7, 4, 5, 5, 7),
    'M': (5, 7, 7, 5, 5),
    'T': (7, 2, 2, 2, 2),
    'B': (6, 5, 6, 5, 6),
    'L': (4, 4, 4, 4, 7),
    'X': (5, 5, 2, 5, 5),
    'H': (5, 5, 7, 5, 5),
    'E': (7, 4, 6, 4, 7),
    '0': (7, 5, 5, 5, 7),
    '1': (2, 6, 2, 2, 7),
    '2': (7, 1, 7, 4, 7),
    '3': (7, 1, 7, 1, 7),
    '4': (5, 5, 7, 1, 1),
    '5': (7, 4, 7, 1, 7),
    '6': (7, 4, 7, 5, 7),
    '7': (7, 1, 2, 2, 2),
    '8': (7, 5, 7, 5, 7),
    '9': (7, 5, 7, 1, 7),
}


def draw_unit_token(display, x, y, unit, targeted=False):
    """Two tiny glyphs on a solid ally or outlined enemy nameplate."""
    ally = unit["team"] == "ally"
    display.drawFilledRectangle(x, y, 8, 7, 0)
    if ally or targeted:
        display.drawFilledRectangle(x, y, 8, 7, 1)
    else:
        display.drawRectangle(x, y, 8, 7, 1)
    color = 0 if ally or targeted else 1
    for index, char in enumerate(unit["id"][:2]):
        rows = MAP_GLYPHS.get(char, (7, 1, 2, 0, 2))
        for dy, row in enumerate(rows):
            for dx in range(3):
                if row & (4 >> dx):
                    display.setPixel(x + 1 + index * 3 + dx, y + 1 + dy, color)
    if ally and unit["acted"]:
        # 행동을 마친 아군은 검은 작은 표시로 구분한다.
        display.setPixel(x, y, 0)


def movement_range():
    """Cache only while MOVE is open; cursor motion cannot change legal tiles."""
    global move_range_cache
    if move_range_cache is None:
        move_range_cache = reachable_tiles(selected_unit, units, terrain)
    return move_range_cache


def visible_unit_tiles(roster, left, top):
    """Index living units once for the current 9-by-5 viewport."""
    tiles = [None for _ in range(VIEW_TILES_W * VIEW_TILES_H)]
    for unit in roster:
        if unit["hp"] <= 0:
            continue
        col = unit["x"] - left
        row = unit["y"] - top
        if 0 <= col < VIEW_TILES_W and 0 <= row < VIEW_TILES_H:
            index = row * VIEW_TILES_W + col
            if tiles[index] is None:
                tiles[index] = unit
    return tiles


def draw_map():
    display = thumby.display
    if state == STATE_INSPECT:
        if inspect_unit["team"] == "enemy":
            draw_enemy_status(inspect_unit)
        else:
            draw_status_screen(inspect_unit)
        return
    update_camera()
    # 전체 화면 메뉴가 맵을 덮으므로 숨겨진 45칸은 그리지 않는다.
    if state == STATE_WEAPONS:
        draw_weapon_menu()
        return
    if state == STATE_STATUS:
        draw_status_screen(selected_unit)
        return
    if state == STATE_SKILL:
        draw_skill_menu()
        return
    display.fill(0)
    movement_tiles = (movement_range()
                      if selected_unit is not None and state == STATE_MOVE else ())
    targeting = state == STATE_TARGET and selected_unit is not None and selected_weapon is not None
    weapon_ready = targeting and can_use_weapon(selected_unit, selected_weapon)
    legal_target_tiles = ()
    if weapon_ready:
        # 한 프레임의 공격 가능 좌표를 한 번만 계산한다.
        # 대상 수, 선택 강조, 밑줄이 같은 판정 결과를 사용한다.
        legal_target_tiles = {(target["x"], target["y"]) for target in units
                              if attack_target_error(selected_unit,target,selected_weapon) is None}
    target_count = len(legal_target_tiles)
    visible_units = visible_unit_tiles(units, camera_x, camera_y)
    # 기본 맵은 전체 화면으로 두고 선택했을 때만 상세 정보를 표시한다.
    for vy in range(VIEW_TILES_H):
        for vx in range(VIEW_TILES_W):
            wx = camera_x + vx
            wy = camera_y + vy
            x = vx * TILE
            y = vy * TILE
            tile = terrain[wy][wx]
            unit = visible_units[vy * VIEW_TILES_W + vx]
            # 기지와 지형은 단순하게, 기체 이름표만 테두리를 그린다.
            if tile == "#":
                display.drawLine(x + 1, y + 4, x + 4, y + 1, 1)
                display.drawLine(x + 1, y + 6, x + 6, y + 1, 1)
                display.drawLine(x + 3, y + 6, x + 6, y + 3, 1)
            else:
                display.setPixel(x + 7, y + 7, 1)
                if tile == "C":
                    display.drawRectangle(x+1,y+1,6,6,1)
                    display.drawLine(x+2,y+4,x+5,y+4,1)
            if unit is not None:
                chosen_target = ((wx,wy)==(cursor_x,cursor_y)
                                 and (wx,wy) in legal_target_tiles)
                draw_unit_token(display, x, y, unit, chosen_target)
                if tile == "C":
                    display.setPixel(x,y+7,1)
            elif (wx, wy) == BASE_TILE:
                display.drawRectangle(x + 1, y + 1, 6, 6, 1)
            if selected_unit is not None and state == STATE_MOVE:
                if (wx, wy) in movement_tiles and unit is None:
                    # 이동 가능한 빈 칸은 밝게, 불가능한 칸은 어둡게 둔다.
                    # 격자와 커서용 하단 줄은 남겨 둔다.
                    display.drawFilledRectangle(x + 1, y + 1, 6, 6, 1)
                    if tile == "C":
                        display.drawLine(x+2,y+4,x+5,y+4,0)
            elif weapon_ready:
                distance = abs(wx-selected_unit["x"]) + abs(wy-selected_unit["y"])
                if 0 < distance <= selected_weapon["range"]:
                    if unit is None and tile != "#" and (wx,wy) != BASE_TILE:
                        # 흑백 OLED에서 잘 보이도록 사거리 칸을 밝게 채운다.
                        display.drawFilledRectangle(x+1,y+1,6,6,1)
                        if tile == "C":
                            display.drawLine(x+2,y+4,x+5,y+4,0)
                    elif (wx,wy) in legal_target_tiles:
                        # 실제로 공격 가능한 적만 밑줄로 표시한다.
                        display.drawLine(x+1,y+7,x+6,y+7,1)
            elif state == STATE_SUPPORT and support_preview(selected_unit,unit) is not None:
                display.drawLine(x+1,y+7,x+6,y+7,1)
            elif state == STATE_INSPECT_RANGE and inspect_mask[wy*MAP_WIDTH+wx]:
                # 실선은 현재 사거리, 두 점은 이동 후 추가 사거리다.
                # 두 표시 모두 기체 이름표 아래에 둔다.
                if inspect_now_mask[wy*MAP_WIDTH+wx]:
                    display.drawLine(x+1,y+7,x+5,y+7,1)
                else:
                    display.setPixel(x+1,y+7,1)
                    display.setPixel(x+4,y+7,1)
    cx = (cursor_x - camera_x) * TILE
    cy = (cursor_y - camera_y) * TILE
    # 기체 이름을 가리지 않도록 커서는 하단 줄에 그린다.
    display.drawLine(cx, cy + 7, cx + 7, cy + 7, 1)
    if state == STATE_COMMAND:
        # A로 기체를 선택한 후에만 명령/능력치 창을 표시한다.
        overlay_x = 35
        display.drawFilledRectangle(overlay_x, 0, SCREEN_W - overlay_x, SCREEN_H, 0)
        display.drawLine(overlay_x,0,overlay_x,39,1)
        display.drawFilledRectangle(0,0,overlay_x,16,0)
        draw_text(selected_unit["id"], 1, 0)
        draw_text(str(selected_unit["hp"]), 1, 8)
        level = ai_level(selected_unit)
        xp_label = "L"+str(level) if level==AI_LEVEL_CAP else "L"+str(level)+" X"+str(selected_unit.get("xp",0)%AI_XP_STEP)
        label_y = 24 if selected_unit.get("move_origin") is not None else 16
        display.drawFilledRectangle(0,label_y,35,8,0)
        draw_text(xp_label,1,label_y)
        if selected_unit.get("move_origin") is not None:
            display.drawFilledRectangle(0,16,35,8,0)
            draw_text("B:REV",1,16)
        if "charge" in selected_unit:
            display.drawFilledRectangle(0,32,35,8,0)
            draw_text("C"+str(selected_unit["charge"])+"/"+str(CHARGE_MAX),1,32)
        for index, command in enumerate(COMMANDS):
            y = index * 8
            label = COMMAND_LABELS[index]
            if command == "MOVE" and (selected_unit["moved"] or selected_unit["move"] == 0):
                label = "MOV-"
            if command == "ATTACK" and selected_unit["acted"]:
                label = "ATK-"
            if command == "SKILL":
                if selected_unit["kind"] == "SHIP":
                    label = "SUPP" if selected_unit["en"] >= SUPPORT_EN_COST else "SUP-"
                else:
                    label = selected_unit.get("skill", "") + "*" if selected_unit.get("skill") else (
                        "SKIL" if can_use_skill(selected_unit) else "SKL-")
            if index == menu_index:
                display.drawFilledRectangle(overlay_x + 1, y, 36, 8, 1)
                draw_text(label, overlay_x + 3, y, 0)
            else:
                draw_text(label, overlay_x + 2, y, 1)
    elif state == STATE_TARGET:
        target = unit_at(units, cursor_x, cursor_y)
        if target is not None and target["team"] == "enemy":
            draw_target_forecast(selected_unit, target, selected_weapon, cy)
        elif targeting:
            y = 32 if cy < 16 else 0
            display.drawFilledRectangle(0,y,72,8,0)
            if message == "NO TARGET":
                draw_text(message,1,y)
            else:
                draw_text(selected_weapon["short"]+" R"+str(selected_weapon["range"])
                          +" T"+str(target_count),1,y)
    elif state == STATE_INSPECT_RANGE:
        y = 32 if cy < 16 else 0
        display.drawFilledRectangle(0,y,72,8,0)
        label = " MOV A:NOW" if inspect_after_move else " NOW A:MOV"
        draw_text(inspect_unit["id"]+label,0,y)
    elif state == STATE_MOVE:
        draw_move_forecast(selected_unit,movement_tiles,cy)
    elif state == STATE_SUPPORT:
        draw_support_forecast(cy)
    elif state == STATE_MAP and save_failed:
        # 저장 실패 경고는 커서를 가리지 않는 쪽에 표시한다.
        y = 32 if cy < 16 else 0
        display.drawFilledRectangle(0,y,50,8,0)
        draw_text("SAVE ERR",1,y)


def draw_support_forecast(cursor_screen_y):
    y = 24 if cursor_screen_y < 16 else 0
    thumby.display.drawFilledRectangle(0,y,72,16,0)
    target = unit_at(units,cursor_x,cursor_y)
    preview = support_preview(selected_unit,target)
    if preview is None:
        draw_text("EN LOW" if selected_unit["en"] < SUPPORT_EN_COST else "NO SUPPLY",1,y)
        draw_text("B:BACK",1,y+8)
        return
    hp,en,ammo = preview
    draw_text(target["id"]+" HP+"+str(hp),1,y)
    draw_text("EN+"+str(en)+" A+"+str(ammo),1,y+8)


def draw_move_forecast(unit, reachable, cursor_screen_y):
    display=thumby.display
    # 가장자리 한 줄만 사용해 이동 중에도 맵 네 줄을 볼 수 있게 한다.
    y=32 if cursor_screen_y < 16 else 0
    display.drawFilledRectangle(0,y,72,8,0)
    distance=reachable.get((cursor_x,cursor_y))
    if distance is None:
        draw_text("BLOCKED",1,y)
        return
    targets=attackable_count_from(unit,cursor_x,cursor_y,units)
    label = "M"+str(distance)+"/"+str(unit["move"])+" ATK"+str(targets)
    if terrain[cursor_y][cursor_x] == "C":
        label = "M"+str(distance)+"/"+str(unit["move"])+" T"+str(targets)+" C"
    draw_text(label,1,y)



def draw_target_forecast(attacker, target, weapon, cursor_screen_y):
    """A compact preview opposite the cursor, before committing a strike."""
    display = thumby.display
    # 두 줄 높이의 정보창은 선택한 적의 이름표를 가리지 않는다.
    y = 24 if cursor_screen_y < 16 else 0
    display.drawFilledRectangle(0,y,72,16,0)
    size = "C" if terrain[target["y"]][target["x"]]=="C" and not target.get("airborne",False) else ("A" if target.get("airborne",False) else "SML"[target.get("size",MEDIUM)])
    draw_text(target["id"]+size,1,y)
    draw_text(str(target["hp"]),21,y)
    error = attack_target_error(attacker,target,weapon)
    if error is not None:
        if error == "NO AIR":
            draw_text("AIR",51,y)
        draw_text(error,1,y+8)
        return
    chance,damage,response,reply_damage = battle_forecast(attacker,target,weapon)
    draw_text(str(chance)+"%",47,y)
    # D는 명중 시 피해, C는 적이 생존할 경우 반격 피해다.
    label = "GRD" if response==1 else "EVD" if response==2 else (
        "C"+str(reply_damage) if reply_damage is not None else "C-")
    draw_text("D"+str(damage)+" "+label,1,y+8)


def draw_title():
    display = thumby.display
    if checkpoint is not None:
        display.fill(0)
        draw_text("STEEL LINK",6,1)
        draw_text(">REAL SUPER" if route_index == 0 else " REAL>SUPER",3,10)
        saved = ROUTES[checkpoint[1]][0] + str(checkpoint[2]+1)
        draw_text(("SAVE ERR " if save_failed else "SAVED ") + saved,1,20)
        draw_text("A:NEW B:LOAD",0,31)
        return
    draw_hangar_background()
    display.drawRectangle(3, 4, 66, 31, 1)
    display.drawFilledRectangle(6, 7, 60, 27, 0)
    draw_text("STEEL LINK", 6, 9)
    draw_text(">REAL SUPER" if route_index == 0 else " REAL>SUPER", 3, 18)
    if save_failed:
        draw_text("SAVE ERROR",6,27)
    else:
        draw_text("L/R A:GO", 12, 27)


# 16×20 기체의 검은 선을 어두운 전투 화면의 흰 선으로 바꿀 임시 버퍼.
BATTLE_INVERTED = bytearray(48)


class BattleDisplay:
    """Keep the allied unit on the right without mirroring labels."""
    def __init__(self, attacker, dark=False):
        self.raw = thumby.display
        self.mirror = attacker["team"] == "ally"
        self.dark = dark

    def setPixel(self, x, y, color):
        self.raw.setPixel(71 - x if self.mirror else x, y, color ^ self.dark)

    def drawLine(self, x, y, x2, y2, color):
        if self.mirror:
            x, x2 = 71 - x, 71 - x2
        self.raw.drawLine(x, y, x2, y2, color ^ self.dark)

    def drawRectangle(self, x, y, w, h, color):
        self.raw.drawRectangle(72-x-w if self.mirror else x, y, w, h, color ^ self.dark)

    def drawFilledRectangle(self, x, y, w, h, color):
        if w > 0 and h > 0:
            self.raw.drawFilledRectangle(72-x-w if self.mirror else x, y, w, h, color ^ self.dark)

    def blit(self, data, x, y, w, h, key, mx, my):
        if self.dark:
            for i in range(len(data)):
                BATTLE_INVERTED[i] = data[i] ^ 255
            data, key = BATTLE_INVERTED, key ^ 1
        self.raw.blit(data, 72-x-w if self.mirror else x, y, w, h,
                      key, int(bool(mx) != self.mirror), my)


def draw_impact(display, x, y, timer, destroyed):
    """Flash, expanding fireball, then scattered debris; no rule effects."""
    if timer < 3:
        radius = 3 + 2*timer
        for dx, dy in ((1,0),(0,1),(1,1),(1,-1)):
            display.drawLine(x-dx*radius,y-dy*radius,x+dx*radius,y+dy*radius,0)
        display.drawFilledRectangle(x-2,y-2,5,5,0)
    elif timer < 7:
        r = 6 + (2 if destroyed else 0) + (timer-3)//2
        for row in range(-r,r+1):
            w = r - abs(row)//2
            display.drawLine(x-w,y+row,x+w,y+row,0)
        display.drawLine(x-3,y-4,x+2,y+4,1)
        display.drawLine(x-4,y+1,x+4,y-2,1)
    else:
        r = timer-2
        for dx,dy in ((-1,-1),(0,-1),(1,-1),(-1,1),(1,1),(-1,0),(1,0)):
            display.drawFilledRectangle(x+dx*r,y+dy*r,2,2,0)


def draw_battle_units(attacker, defender, impact=False):
    raw = thumby.display
    display = BattleDisplay(attacker, dark=True)
    raw.fill(0)
    raw.drawLine(0, 32, 71, 32, 1)
    t = attack_timer
    # 바닥의 두 줄은 기체가 움직여도 화면의 고정 기준점이 된다.
    display.drawLine(0,31,13,31,0)
    display.drawLine(58,31,71,31,0)
    melee = attack_weapon is not None and attack_weapon["style"] in ("blade","fist")
    effect = attack_weapon.get("effect") if attack_weapon else None
    ax, ay, dx, dy = 5, 10, 49, 12
    pose = "idle"
    if attack_phase == 5:
        if melee:
            ax += min(25,t*5)
            pose = "walk"
        else:
            ax = 25
            pose = "fire"
    elif attack_phase == 2:
        if melee:
            if attack_is_special:
                # 필살기는 이미 접근한 자리에서 이어서 타격한다. 컷인 뒤 재돌진하지 않는다.
                ax = 30 + min(3, t)
                pose = "strike"
            else:
                # 일반 근접 무장은 기존대로 접근하면서 휘두른다.
                ax += -2*t if t < 2 else min(25, (t-1)*7)
                if effect == "DAGGER":
                    ax = 5 + (-2*t if t < 2 else min(30,(t-1)*8))
                pose = "strike" if t >= 5 else "walk"
        else:
            pose = "fire"
            ax += -2 if t in (1,2) else 0
        if effect in ("BURST","PISTOL","SNIPE","SALVO"):
            ox, oy = kite_action_offset(effect,t)
            ax, ay = 5+ox,10+oy
    elif impact:
        if melee:
            ax += max(0,25-t*4)
            pose = "recover"
        if attack_damage == 0:
            # 회피 시작점을 화면 안쪽에 두어 크게 후퇴해도 잘리지 않는다.
            ox, oy = evade_offset(t)
            dx = 40 + ox
            dy += oy
            if ox:
                draw_evade_trail(display, dx, dy, ox)
        elif t < 5:
            dx += (3, 4, 3, 2, 1)[t]
    landed = attack_damage > 0
    # 원거리 공격은 공격자만, 결과는 피격자만 보여 작은 화면을 확보한다.
    # 근접 무장은 접촉하는 순간에만 두 기체를 함께 그린다.
    if not impact:
        draw_combat_mech(display, attacker, ax, ay, pose=pose, weapon=attack_weapon)
    if (impact or (melee and (attack_phase == 5 or
            (attack_phase == 2 and (attack_is_special or t >= 3))))) and (defender["hp"] > 0 or (impact and t < 2)):
        draw_combat_mech(display, defender, dx,dy,facing=-1,
                         pose="evade" if impact and not landed else "recoil" if impact else "idle")
    if attack_phase == 5 and not melee:
        label = draw_finisher_ready(display,effect,t)
        if label is None:
            pulse = 2+t%4
            display.drawRectangle(43-pulse,18-pulse,2*pulse+1,2*pulse+1,0)
            label = "CHARGE"
        draw_text(label,3,BATTLE_FOOTER_Y)
        return
    if melee and attack_phase == 5 and t >= 2:
        display.drawLine(max(0,ax-9),21,ax-1,21,0)
        display.drawLine(max(0,ax-13),25,ax-2,25,0)
    if attack_phase == 2:
        # 접근 잔상, 총구 섬광, 탄환/빔 궤적은 전투 판정과 분리한다.
        if melee and not attack_is_special and 2 <= t <= 5:
            display.drawLine(max(0,ax-9),21,ax-1,21,0)
            display.drawLine(max(0,ax-13),25,ax-2,25,0)
        if not draw_finisher_fx(display,effect,t,ax):
            draw_basic_fx(display,attack_weapon["style"] if attack_weapon else "shot",t,ax)
    if impact:
        # 원거리 장면이 전환된 뒤에도 탄환이 상대 기체까지 도달해야 한다.
        if not melee:
            draw_incoming_fx(display,attack_weapon["style"] if attack_weapon else "shot",effect,t,landed)
        delay = 0 if melee else 2
        if landed and t >= delay:
            if defender["hp"] <= 0:
                draw_impact(display,58,19,t-delay,True)
            else:
                draw_hit_spark(display,t-delay)
        elif not landed and not melee and t >= 2 and not draw_infantry_miss(display,effect,t-2):
            shot = 54+(t-2)*4
            if shot < 78:
                display.drawLine(max(20,shot-8),24,min(71,shot),24,0)
    draw_text(attacker["id"]+">"+defender["id"],1,0)
    # 피해 결과는 기체와 폭발을 가리지 않도록 하단에 표시한다.
    if impact:
        draw_text("-"+str(attack_damage) if landed else "MISS",3,BATTLE_FOOTER_Y)
        if defender["hp"] <= 0:
            draw_text("DOWN",42,BATTLE_FOOTER_Y)
    else:
        draw_text(attack_name(attacker),3,BATTLE_FOOTER_Y)


def draw_battle_gauges(display, unit, x, weapon=None):
    """Two 36-pixel panels with non-overlapping ID, HP, bar, and resource."""
    hp = max(0, min(unit["max_hp"], unit["hp"]))
    en = max(0, min(unit.get("max_en", 0), unit.get("en", 0)))
    max_hp = max(1, unit["max_hp"])
    label = unit["id"]+("L"+str(ai_level(unit)) if unit["team"]=="ally" else "")
    draw_text(label, x, 0, 0)
    draw_text("HP", x, 8, 0)
    display.drawRectangle(x + 14, 10, 20, 3, 0)
    display.drawFilledRectangle(x + 15, 11, hp * 18 // max_hp, 1, 0)
    draw_text(str(hp), x, 16, 0)
    if weapon is not None and "ammo" in weapon:
        resource = "AM" + str(weapon["ammo"])
    else:
        resource = "EN" + str(en) if unit["max_en"] else "--"
    draw_text(resource, x, 24, 0)


def draw_combat_status(attacker, defender, result=False):
    display = thumby.display
    display.fill(1)
    display.drawLine(35, 0, 35, 31, 0)
    display.drawLine(0, 32, 71, 32, 0)
    if attacker["team"] == "ally":
        draw_battle_gauges(display, defender, 1)
        draw_battle_gauges(display, attacker, 37, attack_weapon)
    else:
        draw_battle_gauges(display, attacker, 1, attack_weapon)
        draw_battle_gauges(display, defender, 37)
    label = attack_weapon["short"] if attack_weapon is not None else "ATK"
    # 방어/회피는 첫 공격에만 적용하고 반격에는 적용하지 않는다.
    response = reaction_choice if exchange_leg in (0,1) else 0
    draw_text(label, 3, BATTLE_FOOTER_Y, 0)
    if result:
        if response:
            draw_text(("","G","E")[response], 30, BATTLE_FOOTER_Y, 0)
        draw_text("MISS" if attack_damage == 0 else "-" + str(attack_damage), 42, BATTLE_FOOTER_Y, 0)
    else:
        chance = hit_percent(attacker, defender, attack_weapon, terrain)
        if response == 2:
            chance = max(5, chance - EVADE_PENALTY)
        draw_text(("HIT","GRD","EVD")[response] + str(chance) + "%", 30, BATTLE_FOOTER_Y, 0)


POSE_FRAMES = {}


def mech_frame(unit, pose, effect):
    """Pack existing original art into a native masked bitmap, lazily cached."""
    uid = unit["id"]
    variant = attack_timer % 2 if pose == "walk" else 0
    identity = uid if unit["team"] == "ally" or uid == "BX" else unit.get("role","enemy")
    size = unit.get("size", MEDIUM)
    # 무기 도트가 몸체에 포함되는 보병형만 무기별 캐시를 사용한다.
    layers = (assets.KITE_WEAPON_LAYERS if uid == "RK" else
              assets.RZ_WEAPON_LAYERS if uid == "RZ" else None)
    if layers is None:
        effect = None
    elif effect not in layers:
        effect = "BURST"
    key = (identity, size, pose, effect, variant)
    if key in POSE_FRAMES:
        return POSE_FRAMES[key]
    rows = CUSTOM_BATTLE.get(uid, battle_sprite(unit))
    # 흰 배경을 투명하게 처리하여 원래 여백을 유지한다.
    pixels = bytearray([255]*48)
    def ink(x,y):
        if 0 <= x < 16 and 0 <= y < 20:
            pixels[(y//8)*16+x] &= 255 ^ (1 << (y%8))
    def place(rows):
        for ry,row in enumerate(rows):
            # 승인된 보병형 기체의 자세는 유지한다.
            # 나머지는 S/M/L 크기에 맞추고 바닥에 정렬한다.
            height = (14,17,20)[size]
            top = 20-height+ry*height//16
            bottom = max(top+1,20-height+(ry+1)*height//16)
            ys = (ry+3,) if uid in ("RK","RZ") else range(top,bottom)
            for rx,value in enumerate(row):
                if value not in ("#",":"):
                    continue
                for y in ys:
                    x=rx
                    if pose == "walk" and ry >= 11:
                        x += (1 if rx<8 else -1) * (1 if variant else -1)
                    elif pose in ("recoil","evade") and ry < 10:
                        x -= 1
                    elif pose == "strike" and ry in (6,7,8,9) and rx>=9:
                        x += 2
                    elif pose == "fire" and ry in (6,7,8) and rx>=9:
                        y -= 1
                    ink(x,y)
    place(rows)
    if layers is not None:
        place(layers[effect])
    # 264KB 기기에서 모든 자세 데이터를 보관하지 않도록 캐시를 제한한다.
    if len(POSE_FRAMES) >= 24:
        POSE_FRAMES.clear()
    POSE_FRAMES[key] = pixels
    return pixels


def draw_combat_mech(display, unit, x, y, facing=1, pose="idle", weapon=None):
    effect = weapon.get("effect") if weapon else None
    display.blit(mech_frame(unit,pose,effect),x,y,16,20,1,int(facing<0),0)
    if weapon and unit["id"] not in ("RK","RZ") and weapon["style"] not in ("blade","fist"):
        hand=x+14 if facing>0 else x+1
        display.drawLine(hand,y+11,hand+facing*4,y+11,0)
    elif weapon and weapon["style"] == "blade" and pose == "strike":
        hand=x+14 if facing>0 else x+1
        display.drawLine(hand,y+11,hand+facing*4,y+4,0)


def draw_custom_mech(display, x, y, rows, facing):
    """Draw a user-authored 16x16 black-ink sprite from the local editor."""
    for row_index, row in enumerate(rows):
        for column, pixel in enumerate(row):
            if pixel == "#":
                screen_x = column if facing > 0 else 15 - column
                display.setPixel(x + screen_x, y + row_index, 0)


def battle_sprite(unit):
    if unit["team"] == "enemy":
        return assets.ENEMY_ROLE_BATTLE.get(unit.get("role"), ENEMY_BATTLE)
    if unit["kind"] == "SHIP":
        return SHIP_BATTLE
    return REAL_BATTLE if unit["kind"] == "REAL" else SUPER_BATTLE


def attack_name(attacker):
    return attack_weapon["name"] if attack_weapon is not None else ("INCOMING" if exchange_leg == 1 else "ATTACK")


def draw_cut_in(attacker, name=None, tick=5):
    # 별도 모듈에서 그림을 로드하여 부팅 컴파일 부담을 줄인다.
    if name is None:
        name = attack_name(attacker)
    try:
        import cutins
    except (ImportError, MemoryError):
        # 모듈 누락/메모리 부족이어도 전투와 저장은 계속한다.
        gc.collect()
        kind = attacker["kind"]
        frame = SHIP_CUTIN if kind == "SHIP" else REAL_CUTIN if kind == "REAL" else SUPER_CUTIN
        table = getattr(assets, kind + "_FINISHER_CUTINS", {})
        frame = table.get(attacker["id"], frame)
        display = thumby.display
        display.blit(frame, 0, 0, 72, 40, -1, int(attacker["team"] == "ally"), 0)
        display.drawFilledRectangle(0, 32, 72, 8, 0)
        display.drawLine(0, 32, 71, 32, 1)
        draw_text(name, 3, BATTLE_FOOTER_Y)
        draw_text("B", 67, BATTLE_FOOTER_Y)
        return
    cutins.draw_cut_in(thumby.display, attacker, name, tick)


# 연출 전용 기체는 전투 HP, 탄약, 경험치나 난수를 갖지 않는다.
INTRO_DEMOS = (
    ({"id": "RK", "team": "ally", "kind": "REAL", "size": MECH_SIZES["RK"]},
     {"effect": "SNIPE", "style": "shot"}),
    ({"id": "SM", "team": "ally", "kind": "SUPER", "size": MECH_SIZES["SM"]},
     {"effect": "SLASH", "style": "blade"}),
)
INTRO_ENEMY = {"id": "E1", "team": "enemy", "kind": "ENEMY", "size": MEDIUM}


def draw_intro(tick):
    attacker, weapon = INTRO_DEMOS[tick // INTRO_SCENE_TICKS]
    t = tick % INTRO_SCENE_TICKS
    effect = weapon["effect"]
    if 10 <= t < 22:
        draw_cut_in(attacker, effect, t-10)
        return
    raw = thumby.display
    display = BattleDisplay(attacker)
    raw.fill(1)
    raw.drawLine(0, 31, 71, 31, 0)
    if t < 10:
        x, pose = (min(30, 5 + t*3), "walk") if effect == "SLASH" else (max(0, t - 4), "idle")
    elif t < 40:
        x = 30 + min(3, t-22) if effect == "SLASH" else 5
        pose = "strike" if effect == "SLASH" else "fire"
    else:
        x, pose = 5, "idle"
    draw_combat_mech(display, attacker, x, 10, pose=pose, weapon=weapon)
    if t < 43:
        draw_combat_mech(display, INTRO_ENEMY, 51, 10, facing=-1)
    if 22 <= t < 40:
        draw_finisher_fx(display, effect, (t - 22) * action_ticks(effect) // 18, x)
    elif t >= 40:
        draw_impact(display, 58, 19, t - 40, True)
    draw_text(attacker["kind"] + " " + attacker["id"], 1, 0, 0)
    draw_text(effect, 1, BATTLE_FOOTER_Y, 0)
    draw_text("B:SKIP", 36, BATTLE_FOOTER_Y, 0)


def draw_ending(tick):
    display = thumby.display
    display.fill(1)
    if tick < 24:
        display.drawLine(0, 31, 71, 31, 0)
        if tick < 12:
            for unit in units:
                if unit["id"] == "BX":
                    draw_combat_mech(display, unit, 28, 9, facing=-1)
                    break
        if 8 <= tick < 20:
            draw_impact(display, 36, 19, tick - 8, True)
        draw_text("BOSS DOWN" if tick < 20 else "MISSION END",
                  9 if tick < 20 else 3, 0, 0)
    else:
        survivors = alive_units(units, "ally")
        # 한 화면에 세 기체씩, 생존한 아군만 보여 준다.
        page = min((tick - 24) // 15, max(0, (len(survivors) - 1) // 3))
        group = survivors[page*3:page*3+3]
        for i, ally in enumerate(group):
            x = (72 - 24*len(group))//2 + 4 + 24*i
            draw_text(ally["id"], x+2, 0, 0)
            draw_combat_mech(display, ally, x, 9, facing=-1)
        display.drawLine(0, 31, 71, 31, 0)
    draw_text("A/B:SKIP", 12, 32, 0)


def advance_cinematic(limit):
    global cinematic_frame
    # 버튼을 두 개 모두 읽어, 같은 입력이 다음 화면에 전달되지 않게 한다.
    a, b = thumby.buttonA.justPressed(), thumby.buttonB.justPressed()
    cinematic_frame = limit if a or b else min(limit, cinematic_frame + 1)
    return cinematic_frame == limit


def start_attack(weapon):
    global message
    target = unit_at(units, cursor_x, cursor_y)
    error = attack_target_error(selected_unit,target,weapon)
    if error is not None:
        message = error
        return
    commit_move(selected_unit)
    begin_player_exchange(selected_unit, target, weapon)
    message = "ATTACK"


def combat_weapons(unit):
    if unit.get("weapons"):
        return unit["weapons"]
    # 역할별 연출만 다르며 공격력/사거리/명중 규칙은 동일하다.
    name, short, style, effect = ("ENEMY SHOT","SHOT","shot",None)
    role=unit.get("role")
    if role == SCOUT:
        name,short,style,effect = ("DIVE","DIVE","fist","RAM")
    elif role == ARTILLERY:
        name,short,style,effect = ("CANNON","CANN","beam","CANNON")
    elif role == BOSS:
        name,short,style,effect = ("PULSE","PULS","beam","FLARE")
    elif unit["id"] in ("E2","E5"):
        name,short,effect = "ENEMY SHELL","SHL","SHELL"
    elif unit["id"] in ("E3","E6"):
        name,short,effect = "ENEMY MISS","MSL","MISSILE"
    return [{"name":name,"short":short,"power":unit["attack"],
             "range":unit["range"],"style":style,"effect":effect}]


def legal_counters(defender, attacker):
    return [w for w in combat_weapons(defender)
            if attack_target_error(defender,attacker,w) is None]


def counter_block_label(defender, attacker):
    """Show the most relevant reason when no counter is available."""
    reason = "RANGE"
    for weapon in combat_weapons(defender):
        if not in_range(defender,attacker,weapon):
            continue
        if not can_target_weapon(weapon,attacker):
            reason = "NO AIR"
            continue
        error = weapon_use_error(defender,weapon)
        if error is not None:
            return "C"+error[4:] if error.startswith("CHG ") else (
                "AMMO 0" if error=="NO AMMO" else error)
    return reason


def choose_enemy_response(attacker,target,weapon):
    """Preview and execution use this same deterministic decision."""
    projected = damage_for(attacker,target,weapon["power"],terrain)
    chance = hit_percent(attacker,target,weapon,terrain)
    if projected >= target["hp"] and target["hp"] > projected//2:
        return 1,None
    # 방어해도 살아남지 못하는 필중 공격은 반격할 수 없다.
    if chance == 100 and projected >= target["hp"]:
        return 0,None
    if chance < 55:
        return 2,None
    legal = legal_counters(target,attacker)
    return 0,max(legal,key=lambda w:w["power"]) if legal else None


def battle_forecast(attacker,target,weapon):
    """Read-only estimate: no rolls, action flags or resource consumption."""
    choice,reply = choose_enemy_response(attacker,target,weapon)
    chance = hit_percent(attacker,target,weapon,terrain)
    damage = damage_for(attacker,target,weapon["power"],terrain)
    if choice == 1:
        damage = max(1, damage//2)
    elif choice == 2:
        chance = max(5,chance-EVADE_PENALTY)
    reply_damage = damage_for(target,attacker,reply["power"],terrain) if reply is not None else None
    return chance,damage,choice,reply_damage


def begin_player_exchange(attacker,target,weapon):
    global exchange_leg,counter_weapon,reaction_choice
    exchange_leg = 0
    reaction_choice,counter_weapon = choose_enemy_response(attacker,target,weapon)
    queue_attack(attacker,target,weapon)


def queue_attack(attacker, target, weapon):
    global selected_unit, attack_target, attack_weapon, attack_is_special
    global attack_phase, attack_timer, attack_damage, state
    selected_unit = attacker
    attack_target = target
    attack_weapon = weapon
    attack_is_special = weapon is not None and weapon.get("finisher", False)
    attack_damage = 0
    # 0단계는 전투 전 능력치 표시, 필살기는 1단계에 컷인을 추가한다.
    attack_phase = 0
    attack_timer = 0
    state = STATE_ATTACK


def show_mission_result():
    global state, cinematic_frame
    result = mission_result(units, base_hp)
    if result == "victory":
        if state != STATE_VICTORY and mission_index + 1 == STAGE_COUNT:
            cinematic_frame = 0
        state = STATE_VICTORY
    elif result == "defeat":
        state = STATE_DEFEAT
    return result


def finish_attack():
    global selected_unit, attack_target, selected_weapon, attack_weapon, state
    global exchange_leg, counter_weapon, counter_options, enemy_index, base_hp
    global reaction_choice
    # 반격으로 인한 피해까지 포함해 전함의 실제 HP를 사용한다.
    ship = find_ship(units)
    if ship is not None:
        base_hp = ship["hp"]
    if (exchange_leg in (0,1) and counter_weapon is not None
            and attack_target["hp"] > 0 and selected_unit["hp"] > 0
            and can_use_weapon(attack_target,counter_weapon)
            and can_target_weapon(counter_weapon,selected_unit)
            and in_range(attack_target,selected_unit,counter_weapon)
            and not mission_result(units,base_hp)):
        exchange_leg = 2 if exchange_leg == 1 else 3
        queue_attack(attack_target,selected_unit,counter_weapon)
        return
    enemy_phase = exchange_leg in (1,2)
    if exchange_leg == 0:
        selected_unit["acted"] = True
    elif exchange_leg == 3:
        attack_target["acted"] = True
    selected_unit = attack_target = selected_weapon = attack_weapon = None
    exchange_leg = reaction_choice = 0
    counter_weapon = None
    counter_options = ()
    if show_mission_result():
        enemy_index = None
    elif enemy_phase or all_allies_acted():
        enemies_turn()
    else:
        state = STATE_MAP


def roll_attack():
    roll = getrandbits(7)
    while roll >= 100:
        roll = getrandbits(7)
    return roll


def resolve_current_strike():
    roll = roll_attack()
    return resolve_attack(selected_unit, attack_target, attack_is_special,
                          attack_weapon, roll,
                          hit_penalty=EVADE_PENALTY if exchange_leg in (0,1) and reaction_choice == 2 else 0,
                          guarding=exchange_leg in (0,1) and reaction_choice == 1,
                          mark_acted=exchange_leg == 0, terrain=terrain)


def update_attack():
    global attack_phase, attack_timer, attack_damage
    attack_timer += 1
    if attack_phase == 0:
        if attack_timer >= 10:
            attack_phase = 5 if attack_is_special else 2
            attack_timer = 0
    elif attack_phase == 5:
        if attack_timer >= 6:
            attack_phase = 1
            attack_timer = 0
    elif attack_phase == 1:
        if attack_timer >= 12:
            attack_phase = 2
            attack_timer = 0
    elif attack_phase == 2:
        effect = attack_weapon.get("effect") if attack_weapon is not None else None
        duration = action_ticks(effect)
        if attack_timer >= duration:
            attack_damage = resolve_current_strike()
            attack_phase = 3
            attack_timer = 0
    elif attack_phase == 3 and attack_timer >= 12:
        attack_phase = 4
        # 격추는 폭발 마지막 프레임만 보이고 다음 프레임에 교전을 끝낸다.
        attack_timer = 11 if attack_target["hp"] <= 0 else 0
    elif attack_phase == 4 and attack_timer >= 12:
        finish_attack()


def draw_attack():
    if attack_phase == 0:
        draw_combat_status(selected_unit, attack_target)
    elif attack_phase == 1:
        draw_cut_in(selected_unit, tick=attack_timer)
    elif attack_phase == 4:
        if attack_target["hp"] <= 0:
            draw_battle_units(selected_unit,attack_target,True)
        else:
            draw_combat_status(selected_unit, attack_target, result=True)
    else:
        draw_battle_units(selected_unit, attack_target, attack_phase == 3)


def open_kite_reaction(enemy, target):
    """Open the response menu for every allied defender (legacy entry name)."""
    global selected_unit, attack_target, reaction_choice, counter_options, state
    selected_unit, attack_target = enemy, target
    counter_options = legal_counters(target,enemy)
    reaction_choice = 0 if counter_options else 1
    state = STATE_REACTION


def draw_reaction():
    display = thumby.display
    display.fill(0)
    if state == STATE_COUNTER_WEAPON:
        active = counter_options[weapon_index]
        damage = damage_for(attack_target,selected_unit,active["power"],terrain)
        header = ("C"+str(attack_target["charge"])+"/"+str(CHARGE_MAX)
                  if "charge" in attack_target else "CTR")
        draw_text(header+" D"+str(damage),1,0)
        for i, weapon in enumerate(counter_options):
            marker = ">" if i == weapon_index else " "
            chance = str(hit_percent(attack_target, selected_unit, weapon, terrain))
            resource = ("A"+str(weapon["ammo"]) if "ammo" in weapon else
                        "E"+str(weapon["en_cost"]) if weapon.get("en_cost") else "")
            # 100%와 두 자리 소비량이 넘칠 때만 공백을 생략한다.
            gap = "" if len(chance)==3 and len(resource)==3 else " "
            line = marker + weapon["short"][:3] + gap + chance + "%" + resource
            y=8+8*i
            if i==weapon_index:
                display.drawFilledRectangle(0,y,72,8,1)
            draw_text(line,1,y,0 if i==weapon_index else 1)
        if len(counter_options) < 4:
            draw_text("A:OK B:BACK", 1, 32)
        return
    incoming_weapon = combat_weapons(selected_unit)[0]
    chance = hit_percent(selected_unit, attack_target,incoming_weapon,terrain)
    if reaction_choice == 2:
        chance = max(5, chance - EVADE_PENALTY)
    draw_text(selected_unit["id"] + ">" + attack_target["id"] + " " + str(chance) + "%", 1, 0)
    for i, label in enumerate(REACTIONS):
        marker = ">" if i == reaction_choice else " "
        if i == 0 and not counter_options:
            label = "CTR "+counter_block_label(attack_target,selected_unit)
        extra = " 1/2" if i == 1 else ""
        y=8+8*i
        if i==reaction_choice:
            display.drawFilledRectangle(0,y,72,8,1)
        draw_text(marker+label+extra,1,y,0 if i==reaction_choice else 1)
    projected = damage_for(selected_unit,attack_target,incoming_weapon["power"],terrain)
    if reaction_choice == 1:
        projected = max(1,projected//2)
    # 현재 HP와 예상 피해를 같이 보여 생존 가능한 대응을 고르게 한다.
    draw_text("A H"+str(attack_target["hp"])+" D"+str(projected),0,32)


def begin_incoming(weapon=None):
    global counter_weapon, exchange_leg
    counter_weapon = weapon
    exchange_leg = 1
    queue_attack(selected_unit, attack_target, combat_weapons(selected_unit)[0])


def handle_reaction_input():
    global reaction_choice, weapon_index, state
    up, down = thumby.buttonU.justPressed(), thumby.buttonD.justPressed()
    if state == STATE_COUNTER_WEAPON:
        if thumby.buttonB.justPressed():
            state = STATE_REACTION
        elif up or down:
            weapon_index = (weapon_index + (-1 if up else 1)) % len(counter_options)
        elif thumby.buttonA.justPressed():
            begin_incoming(counter_options[weapon_index])
        return
    if up or down:
        count = len(REACTIONS) if counter_options else 2
        offset = len(REACTIONS) - count
        reaction_choice = (reaction_choice - offset + (-1 if up else 1)) % count + offset
    elif thumby.buttonA.justPressed():
        if reaction_choice == 0:
            weapon_index = 0
            state = STATE_COUNTER_WEAPON
        else:
            begin_incoming()


def enemies_turn():
    global base_hp, enemy_index, state, turn_number
    if enemy_index is None:
        enemy_index = 0
    while enemy_index < len(units):
        enemy = units[enemy_index]
        enemy_index += 1
        if enemy["team"] != "enemy" or enemy["hp"] <= 0:
            continue
        allies = alive_units(units, "ally")
        if not allies:
            break
        special = enemy.get("role") in (SCOUT, ARTILLERY)
        planner = plan_special_enemy if special else plan_regular_enemy
        destination, target = planner(enemy, allies, units, terrain)
        enemy["x"], enemy["y"] = destination
        if target is not None:
            open_kite_reaction(enemy, target)
            return
        elif not special and (abs(enemy["x"] - BASE_TILE[0]) + abs(enemy["y"] - BASE_TILE[1])
                              <= enemy["range"]):
            base_hp = resolve_base_attack(enemy, base_hp)
            ship = find_ship(units)
            if ship is not None:
                ship["hp"] = base_hp
            if show_mission_result():
                enemy_index = None
                return
    enemy_index = None
    reset_turn(units)
    if not show_mission_result():
        turn_number += 1
        state = STATE_MAP


def all_allies_acted():
    return all(unit["acted"] for unit in alive_units(units, "ally"))


def handle_map_input():
    global selected_unit, state, message, menu_index, turn_menu_index, inspect_unit
    if thumby.buttonU.justPressed():
        move_cursor(0, -1)
    elif thumby.buttonD.justPressed():
        move_cursor(0, 1)
    elif thumby.buttonL.justPressed():
        move_cursor(-1, 0)
    elif thumby.buttonR.justPressed():
        move_cursor(1, 0)
    if thumby.buttonA.justPressed():
        unit = unit_at(units, cursor_x, cursor_y)
        if unit is not None and unit["team"] == "ally" and not unit["acted"]:
            selected_unit = unit
            menu_index = 0
            state = STATE_COMMAND
            message = "COMMAND"
        elif unit is not None:
            selected_unit = None
            inspect_unit = unit
            state = STATE_INSPECT
    elif thumby.buttonB.justPressed():
        if selected_unit is not None:
            selected_unit = None
            state = STATE_MAP
        else:
            turn_menu_index = 0
            state = STATE_TURN_MENU


def draw_enemy_status(unit):
    display=thumby.display
    display.fill(0)
    role = ENEMY_ROLE_LABELS.get(unit.get("role"),"GRUNT")
    size = "SML"[unit.get("size",MEDIUM)] + ("A" if unit.get("airborne",False) else "")
    draw_text(unit["id"]+" "+role+" "+size,1,0)
    draw_text("HP"+str(unit["hp"])+"/"+str(unit["max_hp"]),1,8)
    armor_label="ARM"+str(terrain_armor(unit,terrain))+" EVA"+str(terrain_evasion(unit,terrain))
    if len(armor_label)>11:
        armor_label="ARM"+str(terrain_armor(unit,terrain))+" EV"+str(terrain_evasion(unit,terrain))
    draw_text(armor_label,1,16)
    draw_text("M"+str(unit["move"])+" R"+str(unit["range"])+" P"+str(unit["attack"]),1,24)
    draw_text("A:RNG B:BK",1,32)


def show_inspect_range(after_move=False):
    global state, inspect_mask, inspect_after_move, inspect_now_mask, inspect_move_mask
    inspect_after_move=after_move
    # 읽기 전용 사거리 확인 중에만 두 범위 데이터를 캐시한다.
    if inspect_now_mask is None:
        inspect_now_mask=threat_tile_mask(inspect_unit,units,terrain,False)
    if after_move and inspect_move_mask is None:
        inspect_move_mask=threat_tile_mask(inspect_unit,units,terrain,True)
    inspect_mask=inspect_move_mask if after_move else inspect_now_mask
    state=STATE_INSPECT_RANGE


def handle_inspect_input():
    global state, inspect_unit, inspect_mask, inspect_now_mask, inspect_move_mask, cursor_x, cursor_y
    if state == STATE_INSPECT:
        if thumby.buttonB.justPressed() or (inspect_unit["team"]=="ally" and thumby.buttonA.justPressed()):
            inspect_unit=inspect_mask=inspect_now_mask=inspect_move_mask=None
            state=STATE_MAP
        elif thumby.buttonA.justPressed():
            show_inspect_range()
        return
    if thumby.buttonB.justPressed():
        cursor_x,cursor_y=inspect_unit["x"],inspect_unit["y"]
        inspect_mask=inspect_now_mask=inspect_move_mask=None
        state=STATE_INSPECT
    elif thumby.buttonA.justPressed():
        show_inspect_range(not inspect_after_move)
    elif thumby.buttonU.justPressed():
        move_cursor(0,-1)
    elif thumby.buttonD.justPressed():
        move_cursor(0,1)
    elif thumby.buttonL.justPressed():
        move_cursor(-1,0)
    elif thumby.buttonR.justPressed():
        move_cursor(1,0)



def ready_allies():
    return [u for u in alive_units(units,"ally") if not u["acted"]]


def focus_next_ready():
    global cursor_x, cursor_y
    ready = ready_allies()
    if not ready:
        return False
    current = unit_at(units,cursor_x,cursor_y)
    if current in ready:
        target = ready[(ready.index(current)+1)%len(ready)]
    else:
        target = min(ready,key=lambda u: abs(u["x"]-cursor_x)+abs(u["y"]-cursor_y))
    cursor_x, cursor_y = target["x"],target["y"]
    return True


def draw_turn_menu():
    display = thumby.display
    display.fill(0)
    if state == STATE_END_CONFIRM:
        draw_text("END TURN?",1,0)
        draw_text(str(len(ready_allies()))+" UNUSED",1,10)
        draw_text("ENEMY PHASE",1,20)
        draw_text("A:YES B:NO",1,32)
        return
    draw_text("MAP "+str(mission_index+1)+" T"+str(turn_number),1,0)
    draw_text(stage_title(mission_index,ROUTES[route_index]),1,8)
    draw_text("READY "+str(len(ready_allies()))+"/"+str(len(alive_units(units,"ally"))),1,16)
    for i,label in enumerate(("NEXT READY","END TURN")):
        y=24+i*8
        if i==turn_menu_index:
            display.drawFilledRectangle(0,y,72,8,1)
        draw_text(label,1,y,0 if i==turn_menu_index else 1)


def handle_turn_menu():
    global state, turn_menu_index, selected_unit
    if state == STATE_END_CONFIRM:
        if thumby.buttonB.justPressed():
            state = STATE_TURN_MENU
        elif thumby.buttonA.justPressed():
            # 행동 종료 여부와 무관하게 아군은 적 턴에 반격할 수 있다.
            for u in ready_allies():
                commit_move(u)
                u["acted"] = True
            selected_unit = None
            enemies_turn()
        return
    if thumby.buttonB.justPressed():
        state = STATE_MAP
    elif thumby.buttonU.justPressed() or thumby.buttonD.justPressed():
        turn_menu_index = 1-turn_menu_index
    elif thumby.buttonA.justPressed():
        if turn_menu_index == 0:
            if focus_next_ready():
                state = STATE_MAP
        else:
            state = STATE_END_CONFIRM


def draw_skill_menu():
    display = thumby.display
    display.fill(0)
    draw_text(selected_unit["id"] + " 1/STAGE",1,0)
    for i,skill in enumerate(SKILLS):
        y = 8 + i*8
        if i == skill_index:
            display.drawFilledRectangle(0,y,72,8,1)
        label = ("AIM HIT+", "EVA EVA+")[i] + str(SKILL_BONUS)
        draw_text(label,1,y,0 if i==skill_index else 1)
    draw_text("NEXT STRIKE",1,24)
    draw_text("A:OK B:BACK",1,32)


def handle_skill_input():
    global state, skill_index
    if thumby.buttonB.justPressed():
        state = STATE_COMMAND
    elif thumby.buttonU.justPressed() or thumby.buttonD.justPressed():
        skill_index = (skill_index + 1) % len(SKILLS)
    elif thumby.buttonA.justPressed():
        activate_skill(selected_unit, SKILLS[skill_index])
        state = STATE_COMMAND



def handle_command_input():
    global menu_index, state, message, cursor_x, cursor_y, selected_unit, weapon_index, skill_index
    global move_range_cache
    if thumby.buttonU.justPressed():
        menu_index = (menu_index - 1) % len(COMMANDS)
    elif thumby.buttonD.justPressed():
        menu_index = (menu_index + 1) % len(COMMANDS)
    elif thumby.buttonB.justPressed():
        if selected_unit.get("move_origin") is not None:
            if undo_move(selected_unit,units,terrain):
                cursor_x,cursor_y=selected_unit["x"],selected_unit["y"]
                menu_index=0
                move_range_cache = None
                state=STATE_MOVE
                message="SELECT TILE"
        else:
            selected_unit = None
            state = STATE_MAP
    elif thumby.buttonA.justPressed():
        command = COMMANDS[menu_index]
        if command == "MOVE" and selected_unit["move"] > 0 and not selected_unit["moved"]:
            cursor_x, cursor_y = selected_unit["x"], selected_unit["y"]
            move_range_cache = None
            state = STATE_MOVE
            message = "RANGE " + str(selected_unit["move"])
        elif command == "ATTACK" and not selected_unit["acted"]:
            weapon_index = 0
            state = STATE_WEAPONS
        elif command == "STATUS":
            state = STATE_STATUS
        elif command == "SKILL" and selected_unit["kind"] == "SHIP":
            cursor_x,cursor_y = selected_unit["x"],selected_unit["y"]
            for target in units:
                if support_preview(selected_unit,target) is not None:
                    cursor_x,cursor_y = target["x"],target["y"]
                    break
            state = STATE_SUPPORT
        elif command == "SKILL" and can_use_skill(selected_unit):
            skill_index = 0
            state = STATE_SKILL
        elif command == "END":
            commit_move(selected_unit)
            selected_unit["acted"] = True
            selected_unit = None
            state = STATE_MAP
            if all_allies_acted():
                enemies_turn()


def handle_support_input():
    global state, selected_unit, cursor_x, cursor_y, base_hp
    if thumby.buttonU.justPressed(): move_cursor(0,-1)
    elif thumby.buttonD.justPressed(): move_cursor(0,1)
    elif thumby.buttonL.justPressed(): move_cursor(-1,0)
    elif thumby.buttonR.justPressed(): move_cursor(1,0)
    if thumby.buttonB.justPressed():
        cursor_x,cursor_y = selected_unit["x"],selected_unit["y"]
        state = STATE_COMMAND
    elif thumby.buttonA.justPressed():
        if apply_support(selected_unit,unit_at(units,cursor_x,cursor_y)):
            # 보급 경험치로 오른 전함 HP를 기지 HP에도 즉시 반영한다.
            base_hp = selected_unit["hp"]
            selected_unit = None
            state = STATE_MAP
            if all_allies_acted():
                enemies_turn()


def handle_move_input():
    global state, message, cursor_x, cursor_y, move_range_cache
    if thumby.buttonU.justPressed(): move_cursor(0, -1)
    elif thumby.buttonD.justPressed(): move_cursor(0, 1)
    elif thumby.buttonL.justPressed(): move_cursor(-1, 0)
    elif thumby.buttonR.justPressed(): move_cursor(1, 0)
    if thumby.buttonB.justPressed():
        cursor_x,cursor_y=selected_unit["x"],selected_unit["y"]
        move_range_cache = None
        state = STATE_COMMAND
        return
    if thumby.buttonA.justPressed():
        if preview_move(selected_unit,(cursor_x,cursor_y),units,terrain):
            move_range_cache = None
            state = STATE_COMMAND
            message = "MOVED"


def handle_weapon_input():
    global state, weapon_index, selected_weapon, cursor_x, cursor_y, message
    weapons = selected_unit["weapons"]
    if thumby.buttonU.justPressed():
        weapon_index = (weapon_index - 1) % len(weapons)
    elif thumby.buttonD.justPressed():
        weapon_index = (weapon_index + 1) % len(weapons)
    elif thumby.buttonB.justPressed():
        state = STATE_COMMAND
    elif thumby.buttonA.justPressed():
        weapon = weapons[weapon_index]
        if not can_use_weapon(selected_unit, weapon):
            return
        selected_weapon = weapon
        cursor_x, cursor_y = selected_unit["x"], selected_unit["y"]
        message = selected_weapon["short"]
        # 가장 가까운 공격 가능 적을 자동 선택해 A로 바로 전투한다.
        nearest = None
        best_distance = MAP_WIDTH + MAP_HEIGHT
        for target in units:
            if attack_target_error(selected_unit,target,weapon) is None:
                distance = abs(target["x"]-cursor_x)+abs(target["y"]-cursor_y)
                if distance < best_distance:
                    best_distance,nearest = distance,target
        if nearest is not None:
            cursor_x,cursor_y = nearest["x"],nearest["y"]
        state = STATE_TARGET


def handle_target_input():
    global state, selected_weapon, cursor_x, cursor_y, message
    previous = (cursor_x, cursor_y)
    if thumby.buttonU.justPressed(): move_cursor(0, -1)
    elif thumby.buttonD.justPressed(): move_cursor(0, 1)
    elif thumby.buttonL.justPressed(): move_cursor(-1, 0)
    elif thumby.buttonR.justPressed(): move_cursor(1, 0)
    # 잘못된 대상 선택 경고는 현재 커서 위치에만 적용한다.
    if previous != (cursor_x, cursor_y):
        message = selected_weapon["short"]
    if thumby.buttonB.justPressed():
        selected_weapon = None
        cursor_x,cursor_y=selected_unit["x"],selected_unit["y"]
        state = STATE_WEAPONS
    elif thumby.buttonA.justPressed():
        start_attack(selected_weapon)


def load_checkpoint():
    """Optional hardware save support; an unreadable save never prevents play."""
    global save_backend, checkpoint, save_failed
    checkpoint, save_backend, save_failed = None, None, False
    try:
        gc.collect()
        backend = thumby.saveData
        backend.setName("SteelLink")
        save_backend = backend
        data = backend.getItem(CHECKPOINT_KEY)
        if valid_checkpoint(data):
            checkpoint = data
        elif data is not None:
            save_failed = True
    except (AttributeError, OSError, TypeError, ValueError, MemoryError):
        save_failed = True


def write_checkpoint(data):
    global save_backend, checkpoint, save_failed
    if save_backend is None:
        return
    try:
        had_previous = save_backend.hasItem(CHECKPOINT_KEY)
        previous = save_backend.getItem(CHECKPOINT_KEY)
    except (AttributeError, OSError, TypeError, ValueError, MemoryError):
        save_failed = True
        return
    try:
        if data is None:
            save_backend.delItem(CHECKPOINT_KEY)
        else:
            save_backend.setItem(CHECKPOINT_KEY, data)
        # JSON 저장 전에 임시 객체를 회수한다.
        gc.collect()
        save_backend.save(True)
        checkpoint, save_failed = data, False
    except (OSError, TypeError, ValueError, MemoryError):
        save_failed = True
        # 저장 실패 데이터가 다음 저장에 섞이지 않도록 RAM의 원래 항목을 복원한다.
        try:
            if had_previous:
                save_backend.setItem(CHECKPOINT_KEY, previous)
            else:
                save_backend.delItem(CHECKPOINT_KEY)
        except (OSError, TypeError, ValueError, MemoryError):
            # 복원도 실패하면 이 세션에서 추가 저장을 중단한다.
            save_backend = None


def store_checkpoint(index):
    global save_failed
    if save_backend is None:
        return
    try:
        data = checkpoint_data(route_index, index, [opt[3] for opt in UPGRADE_OPTIONS],experience)
    except (OSError, TypeError, ValueError, MemoryError):
        save_failed = True
        return
    write_checkpoint(data)


def clear_checkpoint():
    write_checkpoint(None)


def resume_checkpoint():
    global route_index
    if not valid_checkpoint(checkpoint):
        return
    route_index = checkpoint[1]
    for option, group in zip(UPGRADE_OPTIONS, checkpoint[3]):
        option[3].clear()
        option[3].update(group)
    experience.clear()
    if len(checkpoint)==5:
        experience.update(checkpoint[4])
    start_mission(checkpoint[2])


def begin_new_campaign():
    experience.clear()
    for option in UPGRADE_OPTIONS:
        option[3].clear()
    start_mission(0)
    store_checkpoint(0)



def start_mission(index):
    global mission_index, units, terrain, cursor_x, cursor_y, camera_x, camera_y, turn_number, turn_menu_index
    global selected_unit, menu_index, attack_target, attack_is_special
    global inspect_unit, inspect_mask, inspect_now_mask, inspect_move_mask, inspect_after_move
    global move_range_cache
    global selected_weapon, attack_weapon, weapon_index, attack_damage
    global attack_timer, attack_phase, message, base_hp, state
    global enemy_index, exchange_leg, reaction_choice, counter_options, counter_weapon
    global cinematic_frame
    cinematic_frame = ENDING_TICKS
    mission_index = index
    turn_number = 1
    turn_menu_index = 0
    route = ROUTES[route_index]
    # 이전 스테이지의 기체·전투 그림·탐색 캐시를 새 편성 할당 전에 회수한다.
    units, terrain = [], ()
    selected_unit = attack_target = selected_weapon = attack_weapon = None
    inspect_unit = inspect_mask = inspect_now_mask = inspect_move_mask = None
    move_range_cache = counter_weapon = None
    counter_options = ()
    POSE_FRAMES.clear()
    gc.collect()
    terrain = stage_terrain(index, route)
    units = stage_units(index, hp_levels, route, en_levels, armor_levels,
                        accuracy_levels, evasion_levels,experience)
    for _, _, _, purchased, deployed, _ in UPGRADE_OPTIONS:
        deployed.clear()
        deployed.update(purchased)
    base_hp = find_ship(units)["hp"]
    cursor_x, cursor_y = units[0]["x"], units[0]["y"]
    camera_x = camera_y = menu_index = weapon_index = 0
    inspect_after_move = False
    attack_phase = attack_timer = attack_damage = 0
    attack_is_special = False
    enemy_index = None
    exchange_leg = reaction_choice = 0
    message = "SELECT UNIT"
    state = STATE_MAP


def handle_intermission_input():
    global intermission_index, intermission_stat
    allies = [unit for unit in units if unit["team"] == "ally"]
    if thumby.buttonU.justPressed():
        intermission_index = (intermission_index - 1) % len(allies)
    elif thumby.buttonD.justPressed():
        intermission_index = (intermission_index + 1) % len(allies)
    elif thumby.buttonL.justPressed():
        intermission_stat = (intermission_stat - 1) % len(UPGRADE_OPTIONS)
    elif thumby.buttonR.justPressed():
        intermission_stat = (intermission_stat + 1) % len(UPGRADE_OPTIONS)
    elif thumby.buttonA.justPressed():
        _, _, _, purchased, _, upgrade = UPGRADE_OPTIONS[intermission_stat]
        upgrade(purchased, allies[intermission_index])
    elif thumby.buttonB.justPressed():
        # 다음 출격이 확정되면 아군 경험치를 저장용 기록에 반영한다.
        for unit in allies:
            experience[unit["id"]] = unit["xp"]
        # 함수가 끝나기 전 start_mission의 GC가 옛 편성을 회수할 수 있게 한다.
        unit = None
        del allies
        start_mission(mission_index + 1)
        store_checkpoint(mission_index)


def draw_intermission():
    thumby.display.fill(0)
    allies = [unit for unit in units if unit["team"] == "ally"]
    unit = allies[intermission_index]
    unit_id = unit["id"]
    label, key, step, purchased, deployed, _ = UPGRADE_OPTIONS[intermission_stat]
    level = purchased.get(unit_id, 0)
    value = unit[key] + (level - deployed.get(unit_id, 0)) * step
    if label == "EN" and not uses_energy(unit):
        preview, button = "EN N/A", "A:-"
    elif level == HP_CAP:
        preview, button = "MAX", "A:MAX"
    else:
        preview, button = "NEXT"+str(value+step), "A:+"
    draw_text("UPGRADE "+str(mission_index+1)+">"+str(mission_index+2),0,0)
    draw_text(unit_id+" L"+str(ai_level(unit))+" U/D",1,8)
    draw_text(label+str(value)+" "+str(level)+"/"+str(HP_CAP),0,16)
    draw_text("SAVE ERR" if save_failed else "L/R "+preview,0,24)
    draw_text(button+" B:NEXT",0,32)


def update():
    global state, intermission_index, intermission_stat, route_index
    global attack_phase, attack_timer, attack_damage
    if state == STATE_INTRO:
        if advance_cinematic(INTRO_TICKS):
            state = STATE_TITLE
    elif state == STATE_TITLE:
        if thumby.buttonL.justPressed():
            route_index = 0
        elif thumby.buttonR.justPressed():
            route_index = 1
        elif thumby.buttonB.justPressed() and checkpoint is not None:
            resume_checkpoint()
        elif thumby.buttonA.justPressed():
            if checkpoint is not None:
                state = STATE_NEW_CONFIRM
            else:
                begin_new_campaign()
    elif state == STATE_NEW_CONFIRM:
        if thumby.buttonB.justPressed():
            state = STATE_TITLE
        elif thumby.buttonA.justPressed():
            begin_new_campaign()
    elif state == STATE_MAP:
        handle_map_input()
    elif state in (STATE_TURN_MENU, STATE_END_CONFIRM):
        handle_turn_menu()
    elif state in (STATE_INSPECT, STATE_INSPECT_RANGE):
        handle_inspect_input()
    elif state == STATE_COMMAND:
        handle_command_input()
    elif state == STATE_WEAPONS:
        handle_weapon_input()
    elif state == STATE_SKILL:
        handle_skill_input()
    elif state == STATE_STATUS:
        if thumby.buttonA.justPressed() or thumby.buttonB.justPressed():
            state = STATE_COMMAND
    elif state == STATE_MOVE:
        handle_move_input()
    elif state == STATE_TARGET:
        handle_target_input()
    elif state == STATE_SUPPORT:
        handle_support_input()
    elif state in (STATE_REACTION, STATE_COUNTER_WEAPON):
        handle_reaction_input()
    elif state == STATE_ATTACK:
        if thumby.buttonB.justPressed():
            if attack_phase == 4:
                finish_attack()
            else:
                # 연출을 건너뛰어도 실제 HP/EN 결과는 보여 준다.
                if attack_phase in (0,1,2,5):
                    attack_damage = resolve_current_strike()
                attack_phase = 4
                attack_timer = 11 if attack_target["hp"] <= 0 else 0
        else:
            update_attack()
    elif (state == STATE_VICTORY and mission_index + 1 == STAGE_COUNT
          and cinematic_frame < ENDING_TICKS):
        advance_cinematic(ENDING_TICKS)
    elif state == STATE_VICTORY and thumby.buttonA.justPressed():
        if mission_index + 1 < STAGE_COUNT:
            intermission_index = 0
            intermission_stat = 0
            state = STATE_INTERMISSION
        else:
            for _, _, _, purchased, _, _ in UPGRADE_OPTIONS:
                purchased.clear()
            experience.clear()
            clear_checkpoint()
            state = STATE_TITLE
    elif state == STATE_INTERMISSION:
        handle_intermission_input()
    elif state == STATE_DEFEAT and thumby.buttonA.justPressed():
        start_mission(mission_index)


def render():
    if state == STATE_INTRO:
        draw_intro(cinematic_frame // CINEMATIC_HOLD)
    elif state == STATE_TITLE:
        draw_title()
    elif state == STATE_NEW_CONFIRM:
        thumby.display.fill(0)
        draw_text("NEW GAME?",9,6)
        draw_text("REPLACE SAVE",0,16)
        draw_text("A:YES B:NO",6,29)
    elif state in (STATE_TURN_MENU, STATE_END_CONFIRM):
        draw_turn_menu()
    elif state == STATE_ATTACK:
        draw_attack()
    elif state in (STATE_REACTION, STATE_COUNTER_WEAPON):
        draw_reaction()
    elif (state == STATE_VICTORY and mission_index + 1 == STAGE_COUNT
          and cinematic_frame < ENDING_TICKS):
        draw_ending(cinematic_frame // CINEMATIC_HOLD)
    elif state == STATE_VICTORY:
        thumby.display.fill(0)
        if mission_index + 1 == STAGE_COUNT:
            draw_text("ROUTE CLEAR", 3, 6)
            draw_text(ROUTES[route_index] + " " + str(STAGE_COUNT) + "/" + str(STAGE_COUNT), 6, 17)
            draw_text("A:RESTART", 6, 30)
        else:
            draw_text("MAP " + str(mission_index + 1) + " CLEAR", 2, 6)
            draw_text(stage_title(mission_index + 1, ROUTES[route_index]),
                      3, 17)
            draw_text("A:UPGRADES", 6, 30)
    elif state == STATE_INTERMISSION:
        draw_intermission()
    elif state == STATE_DEFEAT:
        thumby.display.fill(0)
        draw_text("MAP " + str(mission_index + 1) + " FAILED", 0, 8)
        draw_text("A:RETRY", 17, 22)
    else:
        draw_map()
    thumby.display.update()


def main():
    global state, cinematic_frame
    load_checkpoint()
    state, cinematic_frame = STATE_INTRO, 0
    gc.collect()
    # 입력으로 게임 상태를 갱신하고 현재 상태를 화면에 그린다.
    while True:
        update()
        render()


if __name__ in ("__main__", GAME_ENTRY):
    main()
