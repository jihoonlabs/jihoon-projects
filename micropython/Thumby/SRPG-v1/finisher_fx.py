"""Original single-bit marks for the fictional finisher effects."""


def draw_finisher_fx(display, effect, tick, attacker_x):
    """Draw the action-layer effect only; never affect hit resolution."""
    x = min(49, 23 + tick * 4)
    if effect == "BIT":
        for offset, y in ((0, 10), (-4, 16), (-8, 22)):
            px = x + offset
            display.drawRectangle(px, y, 3, 3, 0)
            display.setPixel(px + 1, y + 1, 0)
    elif effect == "DAGGER":
        if tick >= 5:
            p = min(49, attacker_x + 12)
            display.drawLine(p, 18, p + 4, 13, 0)
    elif effect == "BURST":
        for offset, y in ((0, 14), (-5, 16), (-9, 18)):
            display.drawLine(x + offset, y, x + offset + 2, y, 0)
    elif effect == "PISTOL":
        if tick < 3:
            display.setPixel(49, 14, 0)
            display.setPixel(49, 17, 0)
        else:
            display.drawLine(x - 3, 16, x, 16, 0)
    elif effect == "SNIPE":
        # Show a small target bracket, then a single thin shot.
        if tick < 3:
            display.drawRectangle(48, 13, 5, 5, 0)
            display.setPixel(50, 15, 0)
        else:
            display.drawLine(24, 15, 44 + tick, 15, 0)
            display.setPixel(44 + tick, 14, 0)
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
