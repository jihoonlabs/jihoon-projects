"""Playable first-pass tactical SRPG for the standard monochrome Thumby."""

import gc
from random import getrandbits
import thumby
import assets

from enemy_ai import ARTILLERY, SCOUT, plan_special_enemy
from finisher_fx import draw_finisher_fx, KITE_ACTION_TICKS, kite_action_offset

from assets import (ENEMY_BATTLE, ENEMY_ICON, REAL_BATTLE, REAL_CUTIN,
                    REAL_ICON, SHIP_BATTLE, SHIP_CUTIN, SHIP_ICON,
                    SUPER_BATTLE, SUPER_CUTIN, SUPER_ICON, CUSTOM_BATTLE)
from assets import draw_bitmap
from campaign import (ARMOR_STEP, EN_STEP, EVADE_STEP, HIT_STEP, HP_CAP,
                      HP_STEP, ROUTES, STAGE_COUNT, stage_terrain, stage_title,
                      stage_units, upgrade_accuracy, upgrade_armor, upgrade_en,
                      upgrade_evasion, upgrade_hp)
from rules import (BASE_MAX_HP, BASE_TILE, MAP_HEIGHT,
                   MAP_WIDTH, MEDIUM, alive_units, can_target_weapon, can_use_weapon,
                   hit_percent, in_range, mission_result, reachable_tiles,
                   resolve_attack, resolve_base_attack, reset_turn, unit_at, uses_energy)

SCREEN_W = 72
SCREEN_H = 40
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

REACTIONS = ("COUNTER", "GUARD", "EVADE")
EVADE_PENALTY = 25

COMMANDS = ("MOVE", "ATTACK", "STATUS", "END")
COMMAND_LABELS = ("MOVE", "ATK", "STAT", "END")

mission_index = 0
route_index = 0
hp_levels = {}
deployed_hp_levels = {}
en_levels = {}
deployed_en_levels = {}
armor_levels = {}
deployed_armor_levels = {}
accuracy_levels, deployed_accuracy_levels = {}, {}
evasion_levels, deployed_evasion_levels = {}, {}
# Display label, stat key, per-level increase, purchased and deployed levels.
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
cursor_x = 1
cursor_y = 2
camera_x = 0
camera_y = 0
selected_unit = None
menu_index = 0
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
# During a reaction the enemy turn pauses on one incoming strike.
reaction_choice = 0
counter_options = ()
counter_weapon = None
exchange_leg = 0  # 0: player attack, 1: incoming strike, 2: counter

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
    # Sparse girders and dither preserve a readable one-bit industrial backdrop.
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
        header = selected_unit["id"] + " " + resource
    else:
        header = "NO AMMO" if active.get("ammo") == 0 else "EN LOW"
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
    draw_text(unit["id"] + " " + unit["kind"] + " " + "SML"[unit.get("size", MEDIUM)], 1, 0)
    draw_text("HP" + str(unit["hp"]) + "/" + str(unit["max_hp"]), 1, 7)
    if unit["max_en"]:
        draw_text("EN " + str(unit["en"]) + "/" + str(unit["max_en"]), 1, 13)
    else:
        rounds = "/".join(str(w["ammo"]) for w in unit["weapons"] if "ammo" in w)
        draw_text("AMMO " + rounds, 1, 13)
    draw_text("ARM " + str(unit["armor"]), 1, 19)
    draw_text("MOB " + str(unit["mobility"]), 1, 25)
    draw_text("MOVE " + str(unit["move"]), 1, 31)
    draw_text("B:BK", 48, 31)


def draw_map():
    display = thumby.display
    display.fill(0)
    update_camera()
    movement_tiles = (reachable_tiles(selected_unit, units, terrain)
                      if selected_unit is not None and state == STATE_MOVE else ())
    # Keep the map full-screen while idle; details appear only after selection.
    for vy in range(VIEW_TILES_H):
        for vx in range(VIEW_TILES_W):
            wx = camera_x + vx
            wy = camera_y + vy
            x = vx * TILE
            y = vy * TILE
            tile = terrain[wy][wx]
            display.drawRectangle(x, y, TILE, TILE, 1)
            if tile == "#":
                display.drawFilledRectangle(x + 1, y + 1, TILE - 2, TILE - 2, 1)
                display.setPixel(x + 3, y + 3, 0)
                display.setPixel(x + 5, y + 5, 0)
            elif (wx + wy) % 4 == 0:
                display.setPixel(x + 3, y + 4, 1)
            if (wx, wy) == BASE_TILE:
                display.drawRectangle(x + 1, y + 1, 6, 6, 1)
                display.drawLine(x + 2, y + 3, x + 5, y + 3, 1)
                display.drawFilledRectangle(x + 3, y + 4, 2, 2, 1)
            if selected_unit is not None and state == STATE_MOVE:
                if (wx, wy) in movement_tiles:
                    display.setPixel(x + 1, y + 1, 1)
                    display.setPixel(x + 2, y + 1, 1)
            elif selected_unit is not None and state == STATE_TARGET:
                weapon_range = (selected_weapon["range"] if selected_weapon
                                else selected_unit["range"])
                if (abs(wx - selected_unit["x"]) + abs(wy - selected_unit["y"])
                        <= weapon_range):
                    display.setPixel(x + 1, y + 6, 1)
            unit = unit_at(units, wx, wy)
            if unit is not None:
                if unit["team"] == "enemy":
                    icon = ENEMY_ICON
                elif unit["kind"] == "SHIP":
                    icon = SHIP_ICON
                else:
                    default = REAL_ICON if unit["kind"] == "REAL" else SUPER_ICON
                    icon = assets.SMALL_MECH_MAP_ICONS.get(unit["id"], default)
                draw_bitmap(display, x, y, icon)
                if unit["team"] == "enemy":
                    role = unit.get("role")
                    display.setPixel(x + 6, y + 1, 1)
                    if role == SCOUT:
                        display.setPixel(x + 5, y + 1, 1)
                    elif role == ARTILLERY:
                        display.setPixel(x + 6, y + 2, 1)
            if selected_unit is unit and unit is not None:
                display.drawRectangle(x, y, TILE, TILE, 1)
    cx = (cursor_x - camera_x) * TILE
    cy = (cursor_y - camera_y) * TILE
    display.drawRectangle(cx + 1, cy + 1, TILE - 2, TILE - 2, 1)
    if state == STATE_WEAPONS:
        draw_weapon_menu()
        return
    if state == STATE_STATUS:
        draw_status_screen(selected_unit)
        return
    if state == STATE_COMMAND:
        # The command/status overlay is contextual and appears only after A.
        overlay_x = 34
        display.drawFilledRectangle(overlay_x, 0, SCREEN_W - overlay_x, SCREEN_H, 0)
        display.drawRectangle(overlay_x, 0, SCREEN_W - overlay_x, SCREEN_H, 1)
        draw_text(selected_unit["id"], overlay_x + 3, 1)
        draw_text(str(selected_unit["hp"]), overlay_x + 14, 1)
        for index, command in enumerate(COMMANDS):
            y = 9 + index * 7
            label = COMMAND_LABELS[index]
            if command == "MOVE" and (selected_unit["moved"] or selected_unit["move"] == 0):
                label = "MOV-"
            if command == "ATTACK" and selected_unit["acted"]:
                label = "ATK-"
            if index == menu_index:
                display.drawFilledRectangle(overlay_x + 1, y - 1, 28, 7, 1)
                draw_text(label, overlay_x + 3, y, 0)
            else:
                draw_text(label, overlay_x + 2, y, 1)
    elif state in (STATE_MOVE, STATE_TARGET):
        draw_text("MOVE" if state == STATE_MOVE else "TARGET", 1, 1)
        draw_text(message if message == "NO AIR" else message[:4], 1, 8)
        if state == STATE_TARGET:
            target = unit_at(units, cursor_x, cursor_y)
            if target is not None and target["team"] == "enemy":
                if target.get("airborne", False):
                    draw_text("AIR", 43, 8)
                draw_text("SML"[target.get("size", MEDIUM)], 65, 8)
                if (in_range(selected_unit, target, selected_weapon)
                        and can_target_weapon(selected_weapon, target)):
                    draw_text(str(hit_percent(selected_unit, target, selected_weapon)) + "%", 47, 1)
        draw_text("A:OK B:BK", 1, 34)


def draw_title():
    display = thumby.display
    draw_hangar_background()
    display.drawRectangle(3, 4, 66, 31, 1)
    display.drawFilledRectangle(6, 7, 60, 27, 0)
    draw_text("SRPG ROUTE", 6, 9)
    draw_text(">REAL SUPER" if route_index == 0 else " REAL>SUPER", 3, 18)
    draw_text("L/R A:GO", 12, 27)


def draw_battle_units(attacker, defender, impact=False):
    display = thumby.display
    # Hide all HP/EN text during the action; the combat panel stays uncluttered.
    display.fill(1)
    display.drawLine(0, 32, 71, 32, 0)
    melee = attack_weapon is not None and attack_weapon["style"] in ("blade", "fist")
    attacker_x = 5
    attacker_y = 7
    attacker_pose = "idle"
    defender_x = 51
    defender_pose = "idle"
    landed = attack_damage > 0
    effect = attack_weapon.get("effect") if attack_weapon is not None else None
    if melee and attack_phase == 2:
        # Move into range, then strike. The figure advances instead of only
        # drawing a slash across the gap.
        attacker_x += min(24, attack_timer * 3)
        attacker_pose = "walk" if attack_timer < 5 else "strike"
    elif melee and attack_phase == 3:
        attacker_x += max(0, 24 - attack_timer * 3)
        attacker_pose = "recover"
        if landed and attack_timer < 5:
            defender_x += 3
            defender_pose = "recoil"
    elif not melee and attack_phase == 2:
        # Recoil and settle around the launch frame so ranged attacks also move.
        attacker_pose = "fire"
        if attack_timer in (0, 1):
            attacker_y = 6
        elif attack_timer in (2, 3):
            attacker_x = 3
    elif attack_phase == 3 and landed and attack_timer < 5:
        defender_x += 2
        defender_pose = "recoil"
    if attack_phase == 2 and attacker["id"] in ("RK", "RZ") and effect in KITE_ACTION_TICKS:
        dx, dy = kite_action_offset(effect, attack_timer)
        attacker_x, attacker_y = 5 + dx, 7 + dy
    elif attack_phase == 3 and attacker["id"] in ("RK", "RZ") and melee:
        attacker_x = 5 + max(0, 30 - attack_timer * 5)
    defender_y = 7
    if attack_phase == 3 and not landed and attack_timer < 5:
        defender_y = 3 if defender["id"] == "RK" else 7
        defender_x += 4
    draw_combat_mech(display, attacker, attacker_x, attacker_y, facing=1,
                     pose=attacker_pose, weapon=attack_weapon)
    draw_combat_mech(display, defender, defender_x, defender_y, facing=-1,
                     pose=defender_pose)

    # Sparse manga speed lines frame the moving figures.
    if melee and attack_phase == 2 and attack_timer >= 4:
        display.drawLine(0, 11, 7, 11, 0)
        display.drawLine(0, 22, 10, 22, 0)
    elif not melee and attack_phase == 2 and attack_timer < 2:
        display.drawLine(0, 11, 5, 11, 0)
        display.drawLine(0, 22, 5, 22, 0)

    shot_x = min(52, 23 + attack_timer * 4)
    if attack_phase == 2 and attack_weapon is not None and draw_finisher_fx(
            display, attack_weapon.get("effect"), attack_timer, attacker_x):
        pass  # Custom marks replace only the generic attack effect.
    elif melee:
        if attack_phase == 2 and attack_timer >= 5:
            if attack_weapon["style"] == "fist":
                display.drawLine(attacker_x + 11, 16, attacker_x + 18, 16, 0)
                display.drawFilledRectangle(attacker_x + 17, 14, 3, 4, 0)
            else:
                display.drawLine(attacker_x + 11, 14, attacker_x + 17, 8, 0)
                display.drawLine(attacker_x + 12, 15, attacker_x + 18, 9, 0)
    elif attack_phase == 2:
        if attack_weapon is not None and attack_weapon["style"] == "beam":
            display.drawLine(20, 14, shot_x, 14, 0)
            display.drawLine(20, 16, shot_x, 16, 0)
        else:
            display.drawLine(max(20, shot_x - 5), 15, shot_x, 15, 0)
            display.drawFilledRectangle(shot_x, 14, 2, 2, 0)

    if impact and landed:
        for x, y in ((47, 12), (50, 9), (53, 15), (48, 19), (56, 11), (58, 18)):
            display.setPixel(x, y, 0)
        draw_text("-" + str(attack_damage), 46, 24, 0)
    elif impact:
        draw_text("MISS", 46, 24, 0)
    draw_text(attack_name(attacker), 3, 34, 0)


def draw_battle_gauges(display, unit, x, weapon=None):
    """Two 36-pixel panels with non-overlapping ID, HP, bar, and resource."""
    hp = max(0, min(unit["max_hp"], unit["hp"]))
    en = max(0, min(unit.get("max_en", 0), unit.get("en", 0)))
    max_hp = max(1, unit["max_hp"])
    draw_text(unit["id"], x, 0, 0)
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
    draw_battle_gauges(display, attacker, 1, attack_weapon)
    draw_battle_gauges(display, defender, 37)
    label = attack_weapon["short"] if attack_weapon is not None else "ATK"
    if exchange_leg == 1:
        label = ("ATK", "GUARD", "EVADE")[reaction_choice]
    draw_text(label, 3, 34, 0)
    if result:
        draw_text("MISS" if attack_damage == 0 else "-" + str(attack_damage), 42, 34, 0)
    else:
        chance = hit_percent(attacker, defender, attack_weapon)
        if exchange_leg == 1 and reaction_choice == 2:
            chance = max(5, chance - EVADE_PENALTY)
        draw_text("HIT" + str(chance) + "%", 30, 34, 0)


def draw_combat_mech(display, unit, x, y, facing=1, pose="idle", weapon=None):
    """Draw a compact articulated mech that leaves room for attack animation."""
    def point(px, py):
        return (x + (px if facing > 0 else 15 - px), y + py)

    forward_hand = (15, 7 if pose == "strike" else 9) if pose in ("strike", "recover") else (12, 7)
    custom_rows = CUSTOM_BATTLE.get(unit["id"])
    if custom_rows and unit["id"] in ("RK", "RZ"):
        effect = weapon.get("effect") if weapon is not None else None
        layers = assets.KITE_WEAPON_LAYERS if unit["id"] == "RK" else assets.RZ_WEAPON_LAYERS
        layer = layers.get(effect, layers["BURST"])
        draw_custom_mech(display, x, y, custom_rows, facing)
        draw_custom_mech(display, x, y, layer, facing)
        return
    if custom_rows:
        if unit["id"] in assets.SMALL_MECH_MAP_ICONS:
            forward_hand = (14 if pose == "strike" else 12, 11)
        draw_custom_mech(display, x, y, custom_rows, facing)
    else:
        # Head, visor, and an antenna give the compact fallback a robot read.
        hx, hy = point(5, 0)
        display.drawRectangle(hx, hy, 5, 4, 0)
        ax, ay = point(7, 0)
        display.drawLine(ax, ay, ax, ay - 2, 0)
        vx, vy = point(8, 2)
        display.drawLine(vx, vy, vx + facing, vy, 0)

        if unit["kind"] == "SUPER":
            tx, ty = point(4, 5)
            display.drawFilledRectangle(min(tx, tx + 7), ty, 8, 6, 0)
            display.drawLine(*point(3, 5), *point(12, 5), 0)
        else:
            display.drawLine(*point(7, 4), *point(7, 11), 0)
            display.drawLine(*point(5, 5), *point(10, 5), 0)

        stride = 2 if pose == "walk" and attack_timer % 2 else -2 if pose == "walk" else 0
        display.drawLine(*point(5, 6), *point(3, 9), 0)
        display.drawLine(*point(10, 6), *point(*forward_hand), 0)
        display.drawLine(*point(6, 11), *point(5 + stride, 15), 0)
        display.drawLine(*point(8, 11), *point(10 - stride, 15), 0)

    if weapon is not None and weapon["style"] not in ("blade", "fist"):
        # A held rifle/cannon stays attached while its shot crosses the panel.
        hand_x, hand_y = point(*forward_hand)
        muzzle_x, muzzle_y = point(16, forward_hand[1])
        display.drawLine(hand_x, hand_y, muzzle_x, muzzle_y, 0)
        display.drawLine(hand_x, hand_y - 1, muzzle_x - facing, muzzle_y - 1, 0)
    elif pose == "strike" and weapon is not None and weapon["style"] == "blade":
        hand_x, hand_y = point(*forward_hand)
        blade_x, blade_y = point(15, 2)
        display.drawLine(hand_x, hand_y, blade_x, blade_y, 0)
    elif pose == "strike" and weapon is not None and weapon["style"] == "fist":
        hand_x, hand_y = point(*forward_hand)
        fist_x, fist_y = point(15, forward_hand[1])
        display.drawLine(hand_x, hand_y, fist_x, fist_y, 0)
        display.drawFilledRectangle(fist_x - 1, fist_y - 1, 2, 2, 0)


def draw_custom_mech(display, x, y, rows, facing):
    """Draw a user-authored 16x16 black-ink sprite from the local editor."""
    for row_index, row in enumerate(rows):
        for column, pixel in enumerate(row):
            if pixel == "#":
                screen_x = column if facing > 0 else 15 - column
                display.setPixel(x + screen_x, y + row_index, 0)


def battle_sprite(unit):
    if unit["team"] == "enemy":
        return ENEMY_BATTLE
    if unit["kind"] == "SHIP":
        return SHIP_BATTLE
    return REAL_BATTLE if unit["kind"] == "REAL" else SUPER_BATTLE


def attack_name(attacker):
    return attack_weapon["name"] if attack_weapon is not None else ("INCOMING" if exchange_leg == 1 else "ATTACK")


def draw_cut_in(attacker):
    display = thumby.display
    if attacker["kind"] == "SHIP":
        frame = SHIP_CUTIN
    elif attacker["kind"] == "REAL":
        frame = REAL_CUTIN
    else:
        frame = SUPER_CUTIN
    if attacker["kind"] in ("REAL", "SUPER"):
        table = getattr(assets, attacker["kind"] + "_FINISHER_CUTINS", None)
        if table is not None:
            frame = table.get(attacker["id"], frame)
    name = attack_name(attacker)
    # Full-screen artwork is prepacked into the Thumby VLSB bitmap format.
    display.blit(frame, 0, 0, 72, 40, -1, 0, 0)
    display.drawFilledRectangle(0, 32, 72, 8, 0)
    display.drawLine(0, 32, 71, 32, 1)
    draw_text(name, 3, 34)
    draw_text("B", 67, 34)


def start_attack(weapon):
    global message
    target = unit_at(units, cursor_x, cursor_y)
    if target is None or target["team"] == "ally":
        message = "NO TARGET"
        return
    if not in_range(selected_unit, target, weapon):
        message = "OUT RANGE"
        return
    if not can_target_weapon(weapon, target):
        message = "NO AIR"
        return
    if not can_use_weapon(selected_unit, weapon):
        message = "NO AMMO" if weapon.get("ammo") == 0 else "EN LOW"
        return
    queue_attack(selected_unit, target, weapon)
    message = "ATTACK"


def queue_attack(attacker, target, weapon):
    global selected_unit, attack_target, attack_weapon, attack_is_special
    global attack_phase, attack_timer, attack_damage, state
    selected_unit = attacker
    attack_target = target
    attack_weapon = weapon
    attack_is_special = weapon is not None and weapon.get("finisher", False)
    attack_damage = 0
    # Phase 0 is the pre-battle status card. Finishers add a cut-in in phase 1.
    attack_phase = 0
    attack_timer = 0
    state = STATE_ATTACK


def show_mission_result():
    global state
    result = mission_result(units, base_hp)
    if result == "victory":
        state = STATE_VICTORY
    elif result == "defeat":
        state = STATE_DEFEAT
    return result


def finish_attack():
    global selected_unit, attack_target, selected_weapon, attack_weapon, state
    global exchange_leg, counter_weapon, counter_options, enemy_index
    if exchange_leg == 1 and counter_weapon is not None and attack_target["hp"] > 0:
        exchange_leg = 2
        queue_attack(attack_target, selected_unit, counter_weapon)
        return
    enemy_phase = exchange_leg != 0
    if not enemy_phase:
        selected_unit["acted"] = True
    selected_unit = attack_target = selected_weapon = attack_weapon = None
    exchange_leg = 0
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
    if exchange_leg == 1:
        return resolve_attack(selected_unit, attack_target, roll=roll,
                              hit_penalty=EVADE_PENALTY if reaction_choice == 2 else 0,
                              guarding=reaction_choice == 1)
    return resolve_attack(selected_unit, attack_target, attack_is_special,
                          attack_weapon, roll, mark_acted=exchange_leg != 2)


def update_attack():
    global attack_phase, attack_timer, attack_damage
    attack_timer += 1
    if attack_phase == 0:
        if attack_timer >= 10:
            attack_phase = 1 if attack_is_special else 2
            attack_timer = 0
    elif attack_phase == 1:
        if attack_timer >= 12:
            attack_phase = 2
            attack_timer = 0
    elif attack_phase == 2:
        effect = attack_weapon.get("effect") if attack_weapon is not None else None
        duration = KITE_ACTION_TICKS.get(effect, 8)
        if attack_timer >= duration:
            attack_damage = resolve_current_strike()
            attack_phase = 3
            attack_timer = 0
    elif attack_phase == 3 and attack_timer >= 8:
        attack_phase = 4
        attack_timer = 0
    elif attack_phase == 4 and attack_timer >= 12:
        finish_attack()


def draw_attack():
    if attack_phase == 0:
        draw_combat_status(selected_unit, attack_target)
    elif attack_phase == 1:
        draw_cut_in(selected_unit)
    elif attack_phase == 4:
        draw_combat_status(selected_unit, attack_target, result=True)
    else:
        draw_battle_units(selected_unit, attack_target, attack_phase == 3)


def open_kite_reaction(enemy, target):
    global selected_unit, attack_target, reaction_choice, counter_options, state
    selected_unit, attack_target = enemy, target
    counter_options = [w for w in target["weapons"] if in_range(target, enemy, w)
                       and can_use_weapon(target, w) and can_target_weapon(w, enemy)]
    reaction_choice = 0 if counter_options else 1
    state = STATE_REACTION


def draw_reaction():
    display = thumby.display
    display.fill(0)
    if state == STATE_COUNTER_WEAPON:
        draw_text("COUNTER", 1, 0)
        for i, weapon in enumerate(counter_options):
            marker = ">" if i == weapon_index else " "
            chance = str(hit_percent(attack_target, selected_unit, weapon))
            ammo = "A" + str(weapon["ammo"]) if "ammo" in weapon else ""
            line = marker + weapon["short"][:3] + " " + chance + "%" + ammo
            draw_text(line, 1, 7 + 7 * i)
        if len(counter_options) < 4:
            draw_text("A:OK B:BACK", 1, 32)
        return
    chance = hit_percent(selected_unit, attack_target)
    if reaction_choice == 2:
        chance = max(5, chance - EVADE_PENALTY)
    draw_text(selected_unit["id"] + ">RK " + str(chance) + "%", 1, 0)
    for i, label in enumerate(REACTIONS):
        marker = ">" if i == reaction_choice else " "
        extra = " -" if i == 0 and not counter_options else " 1/2" if i == 1 else ""
        draw_text(marker + label + extra, 1, 7 + 7 * i)
    draw_text("A:OK", 1, 32)


def begin_incoming(weapon=None):
    global counter_weapon, exchange_leg
    counter_weapon = weapon
    exchange_leg = 1
    queue_attack(selected_unit, attack_target, None)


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
    global base_hp, enemy_index, state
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
        if special:
            destination, target = plan_special_enemy(enemy, allies, units, terrain)
            enemy["x"], enemy["y"] = destination
        else:
            def distance(ally):
                return abs(ally["x"] - enemy["x"]) + abs(ally["y"] - enemy["y"])
            target = min(allies, key=distance)
            if not in_range(enemy, target):
                reached = reachable_tiles(enemy, units, terrain)
                destinations = [point for point in reached
                                if point != (enemy["x"], enemy["y"]) and point != BASE_TILE]
                if destinations:
                    destination = min(destinations, key=lambda point: abs(point[0] - BASE_TILE[0]) + abs(point[1] - BASE_TILE[1]))
                    enemy["x"], enemy["y"] = destination
                target = min(allies, key=distance)
            if not in_range(enemy, target):
                target = None
        if target is not None:
            if target["id"] == "RK":
                open_kite_reaction(enemy, target)
                return
            resolve_attack(enemy, target, roll=roll_attack())
            if target["kind"] == "SHIP":
                base_hp = target["hp"]
        elif not special and (abs(enemy["x"] - BASE_TILE[0]) + abs(enemy["y"] - BASE_TILE[1])
                              <= enemy["range"]):
            base_hp = resolve_base_attack(enemy, base_hp)
            ship = next((unit for unit in units if unit["kind"] == "SHIP"), None)
            if ship is not None:
                ship["hp"] = base_hp
    enemy_index = None
    reset_turn(units)
    if not show_mission_result():
        state = STATE_MAP


def all_allies_acted():
    return all(unit["acted"] for unit in alive_units(units, "ally"))


def handle_map_input():
    global selected_unit, state, message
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
            state = STATE_COMMAND
            message = "COMMAND"
    if thumby.buttonB.justPressed() and selected_unit is not None:
        selected_unit = None
        state = STATE_MAP


def handle_command_input():
    global menu_index, state, message, cursor_x, cursor_y, selected_unit, weapon_index
    if thumby.buttonU.justPressed():
        menu_index = (menu_index - 1) % len(COMMANDS)
    elif thumby.buttonD.justPressed():
        menu_index = (menu_index + 1) % len(COMMANDS)
    elif thumby.buttonB.justPressed():
        selected_unit = None
        state = STATE_MAP
    elif thumby.buttonA.justPressed():
        command = COMMANDS[menu_index]
        if command == "MOVE" and selected_unit["move"] > 0 and not selected_unit["moved"]:
            cursor_x, cursor_y = selected_unit["x"], selected_unit["y"]
            state = STATE_MOVE
            message = "RANGE " + str(selected_unit["move"])
        elif command == "ATTACK" and not selected_unit["acted"]:
            weapon_index = 0
            state = STATE_WEAPONS
        elif command == "STATUS":
            state = STATE_STATUS
        elif command == "END":
            selected_unit["acted"] = True
            selected_unit = None
            state = STATE_MAP
            if all_allies_acted():
                enemies_turn()


def handle_move_input():
    global state, message
    if thumby.buttonU.justPressed(): move_cursor(0, -1)
    elif thumby.buttonD.justPressed(): move_cursor(0, 1)
    elif thumby.buttonL.justPressed(): move_cursor(-1, 0)
    elif thumby.buttonR.justPressed(): move_cursor(1, 0)
    if thumby.buttonB.justPressed():
        state = STATE_COMMAND
        return
    if thumby.buttonA.justPressed():
        reached = reachable_tiles(selected_unit, units, terrain)
        if (cursor_x, cursor_y) in reached and (cursor_x, cursor_y) != (selected_unit["x"], selected_unit["y"]):
            selected_unit["x"], selected_unit["y"] = cursor_x, cursor_y
            selected_unit["moved"] = True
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
        move_cursor(1, 0)
        state = STATE_TARGET


def handle_target_input():
    global state, selected_weapon
    if thumby.buttonU.justPressed(): move_cursor(0, -1)
    elif thumby.buttonD.justPressed(): move_cursor(0, 1)
    elif thumby.buttonL.justPressed(): move_cursor(-1, 0)
    elif thumby.buttonR.justPressed(): move_cursor(1, 0)
    if thumby.buttonB.justPressed():
        selected_weapon = None
        state = STATE_COMMAND
    elif thumby.buttonA.justPressed():
        start_attack(selected_weapon)


def start_mission(index):
    global mission_index, units, terrain, cursor_x, cursor_y, camera_x, camera_y
    global selected_unit, menu_index, attack_target, attack_is_special
    global selected_weapon, attack_weapon, weapon_index, attack_damage
    global attack_timer, attack_phase, message, base_hp, state
    global enemy_index, exchange_leg, reaction_choice, counter_options, counter_weapon
    mission_index = index
    route = ROUTES[route_index]
    terrain = stage_terrain(index, route)
    units = stage_units(index, hp_levels, route, en_levels, armor_levels,
                        accuracy_levels, evasion_levels)
    for _, _, _, purchased, deployed, _ in UPGRADE_OPTIONS:
        deployed.clear()
        deployed.update(purchased)
    base_hp = next(unit["hp"] for unit in units if unit["kind"] == "SHIP")
    cursor_x, cursor_y = units[0]["x"], units[0]["y"]
    camera_x = camera_y = menu_index = weapon_index = 0
    selected_unit = attack_target = selected_weapon = attack_weapon = None
    attack_phase = attack_timer = attack_damage = 0
    attack_is_special = False
    enemy_index = counter_weapon = None
    exchange_leg = reaction_choice = 0
    counter_options = ()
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
        start_mission(mission_index + 1)


def draw_intermission():
    thumby.display.fill(0)
    allies = [unit for unit in units if unit["team"] == "ally"]
    unit = allies[intermission_index]
    unit_id = unit["id"]
    label, key, step, purchased, deployed, _ = UPGRADE_OPTIONS[intermission_stat]
    level = purchased.get(unit_id, 0)
    value = unit[key] + (level - deployed.get(unit_id, 0)) * step
    button = "EN:N/A" if label == "EN" and not uses_energy(unit) else "A:+" + label
    draw_text("INTERMISSION", 0, 0)
    draw_text("< " + unit_id + " >  U/D", 1, 9)
    prefix = label if label in ("HIT", "EVA") else label[0]
    draw_text(prefix + str(value) + " L" + str(level) + "/10", 0, 18)
    draw_text("L/R STAT", 1, 25)
    draw_text(("A:MAX" if level == HP_CAP else button)
              + " B:" + str(mission_index + 2), 1, 32)


def update():
    global state, intermission_index, intermission_stat, route_index
    global attack_phase, attack_timer, attack_damage
    if state == STATE_TITLE:
        if thumby.buttonL.justPressed():
            route_index = 0
        elif thumby.buttonR.justPressed():
            route_index = 1
        elif thumby.buttonA.justPressed():
            start_mission(0)
    elif state == STATE_MAP:
        handle_map_input()
    elif state == STATE_COMMAND:
        handle_command_input()
    elif state == STATE_WEAPONS:
        handle_weapon_input()
    elif state == STATE_STATUS:
        if thumby.buttonA.justPressed() or thumby.buttonB.justPressed():
            state = STATE_COMMAND
    elif state == STATE_MOVE:
        handle_move_input()
    elif state == STATE_TARGET:
        handle_target_input()
    elif state in (STATE_REACTION, STATE_COUNTER_WEAPON):
        handle_reaction_input()
    elif state == STATE_ATTACK:
        if thumby.buttonB.justPressed():
            if attack_phase == 4:
                finish_attack()
            else:
                # Skipping the action still displays its final HP/EN result.
                if attack_phase < 3:
                    attack_damage = resolve_current_strike()
                attack_phase = 4
                attack_timer = 0
        else:
            update_attack()
    elif state == STATE_VICTORY and thumby.buttonA.justPressed():
        if mission_index + 1 < STAGE_COUNT:
            intermission_index = 0
            intermission_stat = 0
            state = STATE_INTERMISSION
        else:
            for _, _, _, purchased, _, _ in UPGRADE_OPTIONS:
                purchased.clear()
            state = STATE_TITLE
    elif state == STATE_INTERMISSION:
        handle_intermission_input()
    elif state == STATE_DEFEAT and thumby.buttonA.justPressed():
        start_mission(mission_index)


def render():
    if state == STATE_TITLE:
        draw_title()
    elif state == STATE_ATTACK:
        draw_attack()
    elif state in (STATE_REACTION, STATE_COUNTER_WEAPON):
        draw_reaction()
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
        draw_text("MISSION FAILED", 1, 8)
        draw_text("A:RETRY", 17, 22)
    else:
        draw_map()
    thumby.display.update()


def main():
    gc.collect()
    while True:
        update()
        render()


if __name__ == "__main__":
    main()
