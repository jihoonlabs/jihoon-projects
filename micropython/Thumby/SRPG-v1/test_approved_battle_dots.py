"""승인된 15기체의 16×16 도트 및 기본 무장 일치 검사."""
import hashlib
import unittest
import assets
EXPECTED = {'RK': '01eab21fe741f36c64bb34961bba5de7c0b63c51d8876633a7668d53f8336a6d', 'RF': 'ab7f43cce405536f5ff940215789d368c15d121ed5e827e1647ddf3b35219c5c', 'SM': 'a865d1bba369855e280a4d52c7fa7884859aaa4ad440585ab77eb1cda5e6591b', 'RV': 'e063ecb09fc749c8440962e76bb0d74fe58f540a0bfe90e8501fa29fabd729e8', 'RZ': 'a4272f611c27912145d2c9f5a48ebd21387b947fb83779557681cb95aeeff17b', 'RL': 'a5ee5156f4c7bb7f6b71d3edda127a370d9ee9f50d897c5ab372f758d7773cc1', 'SG': 'd790b3b08be585cc314d35ad29a5b08de1f1c17ff9acdc68907b90d9e4818783', 'ST': '7bf1fe485c6795564a8dd7ea95d2270f5630e53d0af9bbdb1b5f87750e628bef', 'SB': '1f6f2d2e1a72e217080bd7f9483b2d90a47b53d36e3aca9102ee50d87b549175', 'SX': '570df2c14c402ff4dcb7e1a62e258864c95fb553051d1894e57bab03f537adac', 'SH': '0c72255b2a451d00a41035b38e4d89e7bce24cd3ba779bba77bbc2f7e6858ac5', 'ENEMY': '606a9923ce89a42e46c2e4dfa886be3099e3ea83b742a7d74c12343b1d448ab0', 'SCOUT': '34656e6563df2dd607dbce2f085e6284acea91c9b3be070bcb47abb4c692aaba', 'ARTILLERY': '3e04e2b0e6e46922e73ec9a80d7f589b42f9819f1ad2f907002a0af55accef2e', 'BX': 'c0b8169f3e95baa9c6f497349b415c7bf6b6ab6f89154d4b2c45a1ff321d62b1'}

class ApprovedBattleDots(unittest.TestCase):
    def test_all_approved_dots_are_distinct_and_exact(self):
        actual = dict(assets.CUSTOM_BATTLE)
        actual.update(ENEMY=assets.ENEMY_BATTLE, SCOUT=assets.ENEMY_ROLE_BATTLE["scout"], ARTILLERY=assets.ENEMY_ROLE_BATTLE["artillery"])
        for uid,layers in (("RK",assets.KITE_WEAPON_LAYERS),("RZ",assets.RZ_WEAPON_LAYERS)):
            actual[uid] = tuple("".join("#" if a == "#" or b == "#" else "." for a,b in zip(body,weapon)) for body,weapon in zip(actual[uid],layers["BURST"]))
        self.assertEqual(set(actual),set(EXPECTED))
        self.assertEqual(len({tuple(v) for v in actual.values()}),15)
        for uid,rows in actual.items():
            self.assertEqual(len(rows),16)
            self.assertTrue(all(len(row)==16 and set(row)<={"#","."} for row in rows))
            self.assertEqual(hashlib.sha256("".join(rows).encode()).hexdigest(),EXPECTED[uid],uid)
