import unittest
from rules import Match, walkable


class RuleTest(unittest.TestCase):
    def test_invalid_action_preserves_turn(self):
        game = Match()
        self.assertFalse(game.act((8, 1)))
        self.assertEqual((game.state, game.turn), ("PLAYER", 1))
        self.assertFalse(walkable((4, 0)))
        self.assertFalse(walkable((-1, 1)))

    def test_movement_and_enemy_response(self):
        game = Match()
        self.assertTrue(game.act((2, 1)))
        self.assertEqual(game.player, (2, 1))
        self.assertEqual(game.state, "ENEMY")
        game.enemy_step()
        self.assertEqual(game.enemy, (6, 1))
        self.assertEqual((game.state, game.turn), ("PLAYER", 2))

    def test_attack_win(self):
        game = Match()
        game.enemy = (2, 1)
        game.enemy_hp = 1
        self.assertTrue(game.act(game.enemy))
        self.assertEqual(game.state, "CLEAR")
        game.enemy_step()
        self.assertEqual(game.hp, 5)

    def test_wait_and_lose(self):
        game = Match()
        game.enemy = (2, 1)
        game.hp = 1
        game.wait()
        game.enemy_step()
        self.assertEqual(game.state, "LOSE")

    def test_board_reachable_and_complete(self):
        game = Match()
        while game.state not in ("CLEAR", "LOSE"):
            px, py = game.player
            ex, ey = game.enemy
            target = (px + 1, py) if px < ex else game.enemy
            self.assertTrue(game.act(target))
            game.enemy_step()
        self.assertEqual(game.state, "CLEAR")


if __name__ == "__main__":
    unittest.main()
