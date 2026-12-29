"""Original single-bit marks for the fictional finisher effects."""


# 게임의 20FPS 기준 애니메이션 프레임 수.
# 카이트의 네 무장과 RZ의 긴 필살기 프레임을 구분한다.
KITE_ACTION_TICKS = {"DAGGER": 10, "BURST": 12, "PISTOL": 14, "SNIPE": 18}


def action_ticks(effect):
    return {"SALVO": 16, "BIT": 14, "CANNON": 13, "LANCE": 14,
            "RUSH": 14, "SLASH": 12, "FLARE": 12, "RAM": 10,
            "QUAKE": 14}.get(effect, KITE_ACTION_TICKS.get(effect, 8))


def kite_action_offset(effect, tick):
    if effect == "DAGGER":
        return min(30, tick * 5), 0
    if effect == "BURST":
        return (-2 if tick % 4 == 1 else 0), 0
    if effect == "PISTOL":
        return (-2 if tick == 7 else 0), 0
    if effect == "SNIPE":
        return (-3 if tick in (10, 11, 12) else 0), 0
    if effect == "SALVO":
        return (-2 if 2 <= tick < 12 and tick % 4 in (2, 3) else 0), 0
    return 0, 0


def draw_scope(display, x, y, radius):
    """Corner brackets leave the center of the target readable."""
    for sign in (-1, 1):
        left = x + sign * radius
        top, bottom = y-radius, y+radius
        display.drawLine(left, top, left-2*sign, top, 0)
        display.drawLine(left, top, left, top+2, 0)
        display.drawLine(left, bottom, left-2*sign, bottom, 0)
        display.drawLine(left, bottom, left, bottom-2, 0)
    display.setPixel(x,y,0)


def draw_flash(display, x, y):
    display.drawLine(x-2,y,x+3,y,0)
    display.drawLine(x,y-3,x,y+3,0)
    display.setPixel(x,y,1)


def draw_finisher_ready(display, effect, tick):
    """Preparation silhouettes for the two infantry finishing moves."""
    if effect == "SNIPE":
        draw_scope(display, 55, 18, max(3, 7-tick))
        return "AIM"
    if effect == "SALVO":
        # 동시에 발사하는 세 공격 경로에 각각 시작 표시를 그린다.
        for i,y in enumerate((13,18,23)):
            x=45+i*4
            display.drawRectangle(x,y,3,3,0)
            if tick >= i*2:
                display.drawFilledRectangle(x+1,y+1,1,1,0)
        return "READY"
    return None


def draw_finisher_fx(display, effect, tick, attacker_x):
    """Draw the action-layer effect only; never affect hit resolution."""
    x = min(49, 23 + tick * 4)
    if effect == "BIT":
        for delay, y in ((0, 11), (2, 18), (4, 25)):
            phase = max(0, tick-delay)
            px = min(45, 23+phase*4)
            display.drawRectangle(px, y, 3, 3, 0)
            display.setPixel(px+1, y+1, 0)
            if 5 <= phase <= 8:
                display.drawLine(px+3,y+1,56,19,0)
    elif effect == "LANCE":
        if tick < 6:
            draw_scope(display,57,18, max(3,7-tick))
            display.drawRectangle(21,16,2+tick,5,0)
        else:
            end = min(55,23+(tick-6)*9)
            display.drawLine(23,18,end,18,0)
            if tick >= 8:
                display.drawLine(23,16,end,16,0)
                display.drawLine(23,20,end,20,0)
    elif effect == "QUAKE":
        if tick < 5:
            display.drawLine(42,10,49,18,0)
            display.drawLine(41,11,48,19,0)
        else:
            spread = min(23,3+(tick-5)*3)
            display.drawLine(55,24,55-spread,29,0)
            display.drawLine(55,24,min(70,55+spread),29,0)
            for px in (52,58,64):
                display.drawLine(px,24,px-2,21-(tick%3),0)
    elif effect == "DAGGER":
        # 빠르게 접근한 뒤 흰 화면에서 두 번 베는 연출
        if 6 <= tick <= 8:
            p = min(49, attacker_x + 12)
            display.drawLine(p, 22, p + 8, 11, 0)
            display.drawLine(p + 2, 22, p + 10, 12, 0)
    elif effect == "BURST":
        # 총에서 적까지 세 발을 차례대로 발사한다.
        progress = tick % 4
        p = 21 + progress * 10
        display.drawLine(p, 18, min(54,p+5), 18, 0)
        if progress == 0:
            draw_flash(display,22,18)
            display.drawLine(20,14,26,22,0)
            display.drawLine(20,22,26,14,0)
        elif progress >= 2:
            display.setPixel(p-6,18,0)
    elif effect == "PISTOL":
        if tick < 6:
            draw_scope(display, 57, 18, max(3,6-tick//2))
        elif tick < 10:
            p = min(54,22 + (tick-6)*10)
            display.drawLine(p-2,18,p+2,18,0)
            if tick == 6:
                draw_flash(display,22,18)
        else:
            # 추가 타격이 아닌 짧은 잔상을 그린다.
            display.drawLine(49,18,54,18,0)
            if tick < 12:
                display.drawLine(54,16,56,18,0)
    elif effect == "SNIPE":
        if tick < 10:
            draw_scope(display,57,18,max(3,7-tick//2))
        elif tick < 13:
            draw_flash(display,22,18)
            display.drawLine(23,18,71,18,0)
            display.drawLine(26,17,71,17,0)
            display.drawLine(26,19,71,19,0)
        else:
            start = min(54,35+(tick-13)*5)
            display.drawLine(start,18,56,18,0)
    elif effect in ("MISSILE", "SHELL"):
        # 발칸과 달리 탄체의 두께와 추진 흔적이 눈에 들어오도록 한다.
        head = min(71, 26 + tick*7)
        draw_projectile(display, effect, head, 15+tick//3 if effect == "MISSILE" else 18)
        if tick == 0:
            draw_flash(display, 22, 18)
    elif effect == "RAM":
        p = min(44, attacker_x + 13)
        for spread in (2, 5, 8):
            display.drawLine(p + 6 - spread, 16 - spread, p + 7, 16, 0)
            display.drawLine(p + 7, 16, p + 6 - spread, 16 + spread, 0)
    elif effect == "SALVO":
        # 빔이 아니라 상·중·하 세 경로로 나누어 연사한다.
        # 각 경로의 시작 시간을 달리하여 발사 간격을 표현한다.
        for delay,y in ((0,13),(2,18),(4,23)):
            phase = tick-delay
            if 0 <= phase < 12:
                progress=phase%4
                bullet=22+progress*10
                if delay == 0 or delay == 4:
                    draw_projectile(display,"MISSILE" if delay == 0 else "SHELL",min(60,bullet+4),y)
                else:
                    display.drawLine(bullet-2,y,min(55,bullet+4),y,0)
                if progress == 0:
                    draw_flash(display,22,y)
                elif progress >= 2:
                    display.setPixel(bullet-8,y,0)
            elif 12 <= phase < 14:
                display.setPixel(54,y,0)
    elif effect == "CANNON":
        if tick < 4:
            draw_scope(display,55,18, 6-tick)
            display.drawRectangle(20,15,3+tick,6,0)
        else:
            end=min(71,23+(tick-4)*10)
            display.drawFilledRectangle(20, 15, end-19, 7, 0)
            display.drawLine(20, 18, end, 18, 1)
    elif effect == "RUSH":
        p = min(45, attacker_x + 13)
        y=(12,18,23)[(tick//3)%3]
        reach=min(54,p+tick%3*3)
        display.drawLine(reach-9,y+1,reach,y,0)
        display.drawFilledRectangle(reach,y,2,2,0)
        if tick%3 == 2:
            draw_flash(display,54,y)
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
        display.drawLine(38, max(8,14 - radius), 38, 18 + radius, 0)
    else:
        return False
    return True


def draw_infantry_impact(display, effect, tick):
    """One-bit strike marks leading into the common explosion animation."""
    if effect == "SALVO" and tick < 5:
        for delay,x,y in ((0,54,14),(1,58,19),(2,62,24)):
            if delay <= tick <= delay+2:
                draw_flash(display,x,y)
        return True
    if effect == "SNIPE" and tick < 3:
        radius=2+tick*2
        display.drawLine(58-radius,19,58+radius,19,0)
        display.drawLine(58,19-radius,58,19+radius,0)
        display.drawRectangle(57-tick,18-tick,3+2*tick,3+2*tick,0)
        return True
    if effect == "BURST" and tick < 3:
        draw_flash(display,54+2*tick,18+(tick%2)*3)
        return True
    if effect == "PISTOL" and tick < 3:
        draw_flash(display,58,19)
        return True
    return False


def draw_infantry_miss(display, effect, tick):
    """Missed projectiles travel past the sprite without touching labels."""
    if effect in ("MISSILE", "SHELL"):
        # 회피한 기체 아래로 고유한 탄체가 계속 날아간다.
        if tick < 5:
            draw_projectile(display,effect,min(71,53+tick*5),25)
        return True
    if effect == "SALVO":
        lanes=((0,13),(1,18),(2,23))
        length=5
    elif effect == "BURST":
        lanes=((0,18),(1,18),(2,18))
        length=3
    elif effect in ("PISTOL","SNIPE"):
        lanes=((0,18),)
        length=4 if effect=="PISTOL" else 11
    else:
        return False
    for delay,y in lanes:
        phase=tick-delay
        if phase < 0:
            continue
        head=57+phase*4
        tail=head-length
        if tail < 72:
            display.drawLine(tail,y,min(71,head),y,0)
    return True


def evade_offset(tick):
    """회피는 빠르게 16px 후퇴하고 4px 상승한 뒤 원위치로 돌아온다."""
    step = max(0, min(16, tick * 6, (11 - tick) * 4))
    return step, -(step * 4 // 16)


def draw_evade_trail(display, x, y, step):
    # 움직이는 기체의 뒤쪽에 두 줄만 남겨 1비트 화면에서도 방향을 읽는다.
    display.drawLine(x-step-3, y+15, x-2, y+11, 0)
    display.drawLine(x-step-1, y+18, x-2, y+15, 0)


def draw_basic_fx(display, style, tick, attacker_x):
    """일반 무장도 근접·탄환·빔의 특성이 눈에 들어오게 한다."""
    if style in ("fist", "blade"):
        if tick >= 5:
            p = min(48, attacker_x + 12)
            if style == "fist":
                display.drawLine(p-6, 15, p+10, 15, 0)
                display.drawLine(p-8, 21, p+10, 19, 0)
                draw_flash(display, min(58,p+10), 18)
            else:
                display.drawLine(p-3, 25, p+10, 11, 0)
                display.drawLine(p, 26, p+11, 12, 0)
                display.drawLine(p+2, 25, p+12, 13, 0)
    elif style == "beam":
        end = min(71, 24 + tick * 10)
        display.drawFilledRectangle(23, 16, end-22, 5, 0)
        display.drawLine(23, 18, end, 18, 1)
        if tick < 3:
            draw_flash(display, 22, 18)
    else:
        if tick % 3 == 0:
            draw_flash(display, 22, 18)
        for delay, y in ((0,16),(1,20),(2,24)):
            phase = tick-delay
            if 0 <= phase <= 5:
                end = min(71, 24 + phase*10)
                display.drawLine(end-4, y, end, y, 0)
                display.setPixel(end-7, y, 0)


def draw_incoming_fx(display, style, effect, tick, landed):
    """컷 전환 직후에도 공격이 반대 화면으로 이어지게 한다."""
    if tick >= 3:
        return
    y = 18 if landed else 25
    if style == "beam":
        end = min(71, 28 + tick*22)
        display.drawFilledRectangle(0, y-2, end+1, 5, 0)
        display.drawLine(0, y, end, y, 1)
    elif effect in ("MISSILE", "SHELL"):
        draw_projectile(display,effect,min(71,23+tick*18),y)
    else:
        head = min(71, 23 + tick*18)
        length = 11 if effect == "SNIPE" else 5
        display.drawLine(max(0,head-length), y, head, y, 0)
        display.setPixel(max(0,head-length-3), y, 0)
        if effect in ("BURST", "SALVO"):
            display.drawLine(max(0,head-length-8), y+3, max(0,head-7), y+3, 0)


def draw_projectile(display, effect, head, y):
    """탄환의 모양만 바꾼다. 사거리·피해량·탄수 판정은 그대로 유지한다."""
    if effect == "MISSILE":
        tail=max(0,head-7)
        display.drawFilledRectangle(tail,y-1,head-tail+1,3,0)
        display.drawLine(tail,y-3,tail+2,y-1,0)
        display.drawLine(tail,y+3,tail+2,y+1,0)
        display.drawLine(max(0,tail-5),y,max(0,tail-2),y,0)
        display.setPixel(max(0,tail-8),y+1,0)
    else:
        # 포탄은 굵은 탄두와 짧은 잔상으로 미사일과 구별한다.
        tail=max(0,head-4)
        display.drawFilledRectangle(tail,y-1,head-tail+1,3,0)
        display.setPixel(head-1,y-2,0)
        display.setPixel(head-1,y+2,0)
        display.drawLine(max(0,tail-4),y,max(0,tail-1),y,0)


def draw_hit_spark(display, tick):
    """생존한 기체는 한 번만 충격 섬광을 내고, 폭발은 격추에만 쓰인다."""
    if tick < 3:
        r=3+tick*2
        for dx,dy in ((1,0),(0,1),(1,1),(1,-1)):
            display.drawLine(58-dx*r,19-dy*r,58+dx*r,19+dy*r,0)
        display.drawFilledRectangle(57,18,3,3,0)
    elif tick < 5:
        display.setPixel(51,16,0)
        display.setPixel(65,22,0)
