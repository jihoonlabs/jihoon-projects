"""턴제 전략 게임의 최소 규칙 예제."""
WIDTH, HEIGHT = 9, 4
WALLS = ((4, 0), (4, 3))
DIRECTIONS = ((1, 0), (0, 1), (-1, 0), (0, -1))


def distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def walkable(pos):
    x, y = pos
    return 0 <= x < WIDTH and 0 <= y < HEIGHT and pos not in WALLS


class Match:
    def __init__(self):
        self.player = (1, 1)
        self.enemy = (7, 1)
        self.hp = 5
        self.enemy_hp = 4
        self.turn = 1
        self.state = "PLAYER"

    def act(self, target):
        """이동 또는 인접 공격이 유효할 때만 적 턴으로 넘어간다."""
        if self.state != "PLAYER" or distance(self.player, target) != 1:
            return False
        if target == self.enemy:
            self.enemy_hp -= 1
            if self.enemy_hp == 0:
                self.state = "CLEAR"
                return True
        elif walkable(target):
            self.player = target
        else:
            return False
        self.state = "ENEMY"
        return True

    def wait(self):
        if self.state == "PLAYER":
            self.state = "ENEMY"

    def enemy_step(self):
        if self.state != "ENEMY":
            return
        if distance(self.player, self.enemy) == 1:
            self.hp -= 1
            if self.hp == 0:
                self.state = "LOSE"
                return
        else:
            # 순서를 고정해 동일한 조작에는 동일한 결과가 나오게 한다.
            x, y = self.enemy
            best = self.enemy
            for dx, dy in DIRECTIONS:
                pos = (x + dx, y + dy)
                if (walkable(pos) and pos != self.player
                        and distance(pos, self.player) < distance(best, self.player)):
                    best = pos
            self.enemy = best
        self.turn += 1
        self.state = "PLAYER"
