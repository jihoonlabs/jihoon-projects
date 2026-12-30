"""72×40 흑백 화면의 턴제 게임 뼈대."""
import sys

GAME_DIR = "/Games/FrameCommandDemo"
ENTRY = GAME_DIR + "/FrameCommandDemo"


def main():
    if GAME_DIR not in sys.path:
        sys.path.insert(0, GAME_DIR)
    import thumby
    from rules import Match, WIDTH, HEIGHT, WALLS

    match = Match()
    cx, cy = match.player
    display = thumby.display
    display.setFPS(12)

    while True:
        if match.state in ("CLEAR", "LOSE"):
            if thumby.buttonA.justPressed():
                match = Match()
                cx, cy = match.player
        elif match.state == "ENEMY":
            match.enemy_step()
            cx, cy = match.player
        else:
            if thumby.buttonL.justPressed():
                cx = max(0, cx - 1)
            elif thumby.buttonR.justPressed():
                cx = min(WIDTH - 1, cx + 1)
            elif thumby.buttonU.justPressed():
                cy = max(0, cy - 1)
            elif thumby.buttonD.justPressed():
                cy = min(HEIGHT - 1, cy + 1)
            elif thumby.buttonA.justPressed():
                match.act((cx, cy))
            elif thumby.buttonB.justPressed():
                match.wait()

        display.fill(0)
        for y in range(HEIGHT):
            for x in range(WIDTH):
                display.setPixel(x * 8, y * 8, 1)
        for x, y in WALLS:
            display.drawFilledRectangle(x * 8 + 1, y * 8 + 1, 6, 6, 1)
        px, py = match.player
        ex, ey = match.enemy
        display.drawFilledRectangle(px * 8 + 2, py * 8 + 2, 4, 4, 1)
        if match.enemy_hp:
            display.drawLine(ex * 8 + 2, ey * 8 + 2, ex * 8 + 5, ey * 8 + 5, 1)
            display.drawLine(ex * 8 + 5, ey * 8 + 2, ex * 8 + 2, ey * 8 + 5, 1)
        display.drawRectangle(cx * 8, cy * 8, 8, 8, 1)
        if match.state in ("CLEAR", "LOSE"):
            label = match.state + " A:NEW"
        else:
            label = "P%d E%d %s" % (match.hp, match.enemy_hp, match.state[0])
        display.drawText(label, 0, 33, 1)
        display.update()


if __name__ in ("__main__", ENTRY, ENTRY + ".py"):
    main()
