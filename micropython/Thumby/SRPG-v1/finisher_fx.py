"""Original single-bit marks for the fictional finisher effects."""


# Frame counts at the game's requested 20 FPS. Non-Kite attacks keep their timing.
KITE_ACTION_TICKS = {"DAGGER": 10, "BURST": 12, "PISTOL": 14, "SNIPE": 18}


def kite_action_offset(effect, tick):
    if effect == "DAGGER":
        return min(30, tick * 5), 0
    if effect == "BURST":
        return (-2 if tick % 4 == 1 else 0), 0
    if effect == "PISTOL":
        return (-2 if tick == 7 else 0), 0
    if effect == "SNIPE":
        return (-3 if tick in (11, 12) else 0), 0
    return 0, 0


def draw_finisher_fx(display, effect, tick, attacker_x):
    """Draw the action-layer effect only; never affect hit resolution."""
    x = min(49, 23 + tick * 4)
    if effect == "BIT":
        for offset, y in ((0, 10), (-4, 16), (-8, 22)):
            px = x + offset
            display.drawRectangle(px, y, 3, 3, 0)
            display.setPixel(px + 1, y + 1, 0)
    elif effect == "DAGGER":
        # A quick approach and a white-panel double slash at the end.
        if 6 <= tick <= 8:
            p = min(49, attacker_x + 12)
            display.drawLine(p, 22, p + 8, 11, 0)
            display.drawLine(p + 2, 22, p + 10, 12, 0)
    elif effect == "BURST":
        # Three short graphical pulses, each traveling across the panel.
        progress = tick % 4
        p = min(50, 19 + progress * 10)
        display.drawLine(p, 16, p + 3, 16, 0)
        if progress == 0:
            display.drawLine(20, 13, 23, 16, 0)
            display.drawLine(20, 19, 23, 16, 0)
    elif effect == "PISTOL":
        if tick < 6:
            display.setPixel(50, 14, 0)
            display.setPixel(50, 18, 0)
        elif tick < 10:
            p = min(50, 20 + (tick - 6) * 10)
            display.drawLine(p - 2, 16, p + 2, 16, 0)
    elif effect == "SNIPE":
        # Hold the reticle noticeably longer than a regular shot.
        if tick < 10:
            radius = 5 - min(3, tick // 3)
            for px in (57 - radius, 57 + radius):
                display.drawLine(px, 15 - radius, px, 15 + radius, 0)
            display.setPixel(57, 15, 0)
        elif 10 <= tick < 13:
            display.drawLine(20, 15, 52, 15, 0)
            display.drawLine(24, 14, 51, 14, 0)
        elif 13 <= tick < 16:
            display.drawLine(43, 15, 55, 15, 0)
    elif effect == "RAM":
        p = min(44, attacker_x + 13)
        for spread in (2, 5, 8):
            display.drawLine(p + 6 - spread, 16 - spread, p + 7, 16, 0)
            display.drawLine(p + 7, 16, p + 6 - spread, 16 + spread, 0)
    elif effect == "SALVO":
        for offset, y in ((0, 12), (5, 16), (10, 20)):
            display.drawLine(x - offset - 4, y, x - offset, y, 0)
    elif effect == "CANNON":
        display.drawFilledRectangle(20, 14, x - 18, 4, 0)
        display.drawLine(20, 15, x, 15, 1)
    elif effect == "RUSH":
        p = min(45, attacker_x + 13)
        for y in (12, 16, 20):
            display.drawLine(p - 5, y + 1, p, y, 0)
            display.drawFilledRectangle(p, y, 2, 2, 0)
    elif effect == "SLASH":
        p = min(45, attacker_x + 12)
        display.drawLine(p, 20, p + 8, 10, 0)
        display.drawLine(p + 2, 21, p + 10, 11, 0)
        display.drawLine(p + 1, 17, p + 9, 19, 0)
    elif effect == "FLARE":
        radius = 2 + tick // 2
        display.drawRectangle(38 - radius, 16 - radius,
                              2 * radius + 1, 2 * radius + 1, 0)
        display.drawLine(38 - radius - 2, 16, 38 + radius + 2, 16, 0)
        display.drawLine(38, 14 - radius, 38, 18 + radius, 0)
    else:
        return False
    return True
