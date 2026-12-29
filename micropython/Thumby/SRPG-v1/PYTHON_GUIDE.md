# Thumby SRPG Python 코드 읽기

이 게임은 72×40 흑백 화면에서 동작하는 턴제 로봇 전략 게임입니다. 화면을 그리는 코드와 게임의 규칙을 나누어 두었기 때문에, 기기 없이도 일반 Python으로 전투·이동·캠페인을 검증할 수 있습니다.

## 1. 어떤 파일부터 읽을까?

| 파일 | 역할 | 먼저 볼 함수 |
| --- | --- | --- |
| `SteelLink.py` | 버튼 입력, 화면, 게임 상태 전환 | `main`, `update`, `render` |
| `rules.py` | 기체 데이터, 이동, 명중, 피해, 보급, 경험치 | `create_units`, `reachable_tiles`, `resolve_attack` |
| `campaign.py` | 스테이지, 분기 합류, 개조, 저장 데이터 | `stage_units`, `valid_checkpoint` |
| `enemy_ai.py` | 적의 이동 위치와 공격 대상 결정 | `plan_regular_enemy`, `plan_special_enemy` |
| `assets.py`, `finisher_fx.py` | 도트 그림과 전투 연출 | 전투용 그림, 효과 함수 |

## 2. 게임이 움직이는 이유: 반복과 상태

`main()`의 핵심은 게임이 켜져 있는 동안 입력 처리와 그리기를 계속 반복하는 것입니다. 화면에 그린 그림 자체가 움직이는 것이 아니라, 변수를 바꾸고 다음 프레임에 다시 그립니다.

예를 들어 `move_cursor()`:

```python
def move_cursor(dx, dy):
    global cursor_x, cursor_y
    cursor_x = max(0, min(MAP_WIDTH - 1, cursor_x + dx))
    cursor_y = max(0, min(MAP_HEIGHT - 1, cursor_y + dy))
```

오른쪽 버튼을 누르면 `move_cursor(1, 0)`이 실행됩니다. 현재 x 좌표에 1을 더한 뒤 0~14 범위로 제한합니다. `min()`과 `max()`는 Python 내장 함수이고, `MAP_WIDTH`, `cursor_x`는 이 게임이 정의한 변수/상수입니다. `thumby.buttonR.justPressed()`와 `thumby.display`는 기기의 API입니다.

버튼 A도 항상 같은 동작을 하지는 않습니다. `update()`가 현재 `state`를 검사해서 맵에서는 기체 선택, 명령 창에서는 무기 선택, 전투 대상 화면에서는 공격 확정으로 처리합니다. 이런 구조를 **상태 머신**이라고 부릅니다.

## 3. 기체는 딕셔너리, 편성은 리스트

`create_units()`에서는 하나의 기체를 키와 값으로 구성된 딕셔너리로 만들고 리스트에 넣습니다. 예를 들어 `unit["hp"]`는 현재 체력을 읽고, `unit["hp"] -= 20`은 20만큼 체력을 줄입니다.

카이트와 RZ의 첫 세 무장은 공통 생성 함수로 만듭니다.

```python
weapons[:3] = infantry_weapons((175, 155, 145))
```

`[:3]`은 리스트 처음 세 칸을 뜻합니다. 함수가 새로운 리스트와 딕셔너리를 반환하므로 두 기체의 탄약은 서로 공유되지 않습니다. 동일한 리스트를 복사 없이 두 기체에 대입하면 한쪽의 탄약 감소가 다른 쪽에도 반영될 수 있습니다.

## 4. 이동 범위: 네 방향으로 한 칸씩

`rules.py`의 `reachable_tiles()`는 현재 위치를 거리 0으로 기록합니다. 이후 큐에 들어 있는 위치를 차례로 꺼내 네 방향을 확인합니다.

```python
for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
    point = (nx, ny)
    if (point not in reached and 0 <= nx < MAP_WIDTH
            and 0 <= ny < MAP_HEIGHT and point != BASE_TILE
            and terrain[ny][nx] != "#" and not occupied[ny * MAP_WIDTH + nx]):
        reached[point] = distance + 1
        queue.append(point)
```

예를 들어 이동력 3이면 거리 3인 칸까지 기록됩니다. 벽, 맵 밖, 생존 기체가 있는 칸은 건너뜁니다. 이것은 **너비 우선 탐색(BFS)** 입니다. 단순히 x/y 거리만 계산하면 벽 너머까지 이동 가능하다고 잘못 표시할 수 있습니다. 큐를 리스트로 보관하고 인덱스만 증가시켜 맨 앞 원소를 계속 삭제하는 비용도 피합니다.

`occupied`는 15×10=150바이트의 점유표입니다. `y * MAP_WIDTH + x`는 2차원 좌표를 일차원 인덱스로 바꿉니다. 이 값은 화면 픽셀이 아니라 맵의 칸을 나타냅니다.

### 동점인 이동 후보도 일정하게 선택하기

```python
reached, order = reachable_tiles(enemy, units, terrain, with_order=True)
destination = min(order, key=score)
```

`reached`는 좌표별 이동 거리 딕셔너리이고, `order`는 BFS가 발견한 좌표의 리스트입니다. `min(..., key=score)`는 점수가 같으면 먼저 만난 항목을 선택합니다. PC Python과 MicroPython의 딕셔너리 순회 순서가 달라지면 같은 점수의 적이 다른 칸으로 움직일 수 있습니다. 이미 BFS에 있는 리스트를 함께 반환하면 거리와 이동 순서가 분리되어, 두 환경에서 똑같은 동점 결과를 얻을 수 있습니다. 전투 능력치나 난이도 자체는 변경하지 않습니다.

## 5. 전투: 계산을 그리기와 분리

`damage_for()`:

```python
def damage_for(attacker, defender, power, terrain=None):
    armor = terrain_armor(defender, terrain)
    size_gap = max(0, defender.get("size", MEDIUM) - attacker.get("size", MEDIUM))
    return max(1, max(0, power - armor) * (100 - 10 * size_gap) // 100)
```

공격력 155, 장갑 50, 크기 차이 1이라면 (155-50)×90%를 정수로 계산하여 94 피해가 됩니다. `//`는 정수 나눗셈입니다. `dict.get("size", MEDIUM)`은 키가 없다면 기본값을 반환합니다.

공격 버튼을 눌러 확정하면 `resolve_attack()`이 탄약/EN과 충전량을 갱신하고 명중·피해를 처리합니다. `battle_forecast()`는 같은 명중/피해 함수를 읽기만 하므로 미리보기를 열거나 닫아도 탄약을 소비하지 않습니다. 전투 연출은 계산 결과를 화면에 나타냅니다.

### 반격 예측과 조건문의 순서

`choose_enemy_response()`은 방어에 성공하면 생존할 수 있는지 먼저 확인합니다. 그 다음에 다음 조건으로 확정 격추를 구분합니다.

```python
if chance == 100 and projected >= target["hp"]:
    return 0, None
```

`and`는 양쪽 조건이 모두 참일 때만 참입니다. 명중률 100%이고 피해가 적의 현재 HP 이상이면 적은 반격할 수 없습니다. 그러나 99%라면 1% 확률로 빗나갈 수 있으므로 반격 가능성이 남습니다. 방어로 살 수 있는 적을 먼저 판단하는 것도 중요합니다. 조건문의 순서가 바뀌면 같은 데이터로도 다른 결과가 나옵니다.

`test_combat_forecast.py`에서 명중률 100% 확정 격추, 99% 빗나감 뒤 반격, 방어로 생존하는 세 경우를 시험합니다.

### 반격 선택 화면에서 HP와 피해 비교

```python
projected = damage_for(selected_unit, attack_target,
                       incoming_weapon["power"], terrain)
if reaction_choice == 1:
    projected = max(1, projected // 2)
draw_text("A H" + str(attack_target["hp"]) + " D" + str(projected), 0, 32)
```

적 턴에는 `selected_unit`이 공격하는 적, `attack_target`이 방어하는 아군입니다. 예를 들어 HP 86에 피해 170이면 반격을 선택해도 격추될 수 있지만, 방어하면 피해가 85가 되어 HP 1로 생존합니다. `str()`은 숫자를 표시용 문자열로 바꾸고 `+`로 이어 붙입니다. 72픽셀 화면에서 네 자리 HP도 들어가도록 한 줄을 x=0부터 그립니다. 이 미리보기는 HP를 변경하지 않으며 실제 공격이 확정될 때만 피해가 적용됩니다.

## 6. 경험치와 개조

`award_experience()`는 경험치를 제한하고 레벨 전후의 차이로 능력치를 올립니다. 예를 들어 XP 3인 기체가 공격 경험치 1점을 얻으면 LV1에서 LV2가 되어 최대 HP와 현재 HP가 20 증가하고 명중률이 1%p 오릅니다.

개조와 경험치는 별도의 데이터입니다. 인터미션에서 구입한 개조량을 확정하고, 출격 단계가 바뀔 때 `checkpoint_data()`가 기록을 복사합니다. 저장에는 캠페인 경계만 기록하며 전투 중 좌표·탄약·난수 상태까지 저장하지 않습니다.

## 7. 전투 도트 캐시: 같은 데이터는 재사용

`mech_frame()`은 16×16 도트를 세로 20픽셀 비트맵으로 변환합니다. 같은 자세를 그릴 때마다 다시 변환하지 않도록 `POSE_FRAMES` 딕셔너리를 사용합니다.

```python
layers = (assets.KITE_WEAPON_LAYERS if uid == "RK" else
          assets.RZ_WEAPON_LAYERS if uid == "RZ" else None)
if layers is None:
    effect = None
elif effect not in layers:
    effect = "BURST"
key = (identity, size, pose, effect, variant)
if key in POSE_FRAMES:
    return POSE_FRAMES[key]
```

보병형 RK/RZ는 무기가 몸체 도트에 포함되므로 무기별로 다른 그림이 필요합니다. 다른 기체는 무기 효과를 별도 연출로 그려서, 같은 자세의 몸체 데이터는 동일합니다. 이 차이를 캐시 키에 반영하면 동일한 몸체 비트맵이 여러 개 만들어지지 않습니다. 일부 효과 이름이 없거나 등록되지 않았을 때 보병형은 기존 BURST 도트로 대체합니다.

`key`는 튜플이고 튜플을 딕셔너리의 키로 사용할 수 있습니다. 필요한 구분값만 키에 남기는 것이 중요합니다. 캐시 최대 크기는 기존과 같은 24개입니다. 피해·명중·탄약은 그림 변환과 별도입니다.

## 8. 직접 시험하기

SRPG-v1 폴더에서 일반 Python을 사용합니다.

```bash
python -m unittest discover -q
python -m unittest -v test_rules
python -m unittest -v test_full_roster
```

`test_ui.py`에는 기기의 버튼과 화면을 흉내 내는 테스트용 객체가 있습니다. 실제 화면 대신 그려야 할 문자/픽셀을 보관하므로, Mac이나 PC에서도 게임 상태를 검사할 수 있습니다. 다만 이 검사는 물리 기기에서의 프레임 속도나 메모리 사용량을 보장하지는 않습니다.

추천 읽기 순서: `move_cursor()` → `update()` → `reachable_tiles()` → `resolve_attack()` → `mech_frame()`. 각 함수의 입력, 변경하는 데이터, 반환값을 순서대로 따라가 보세요.

## 9. 기기 메뉴와 Python의 실행 진입점

```python
GAME_DIR = "/Games/SteelLink"
GAME_ENTRY = GAME_DIR + "/SteelLink"
if __name__ in ("__main__", GAME_ENTRY) and GAME_DIR not in sys.path:
    sys.path.insert(0, GAME_DIR)
# 모듈의 나머지 정의가 끝난 뒤
if __name__ in ("__main__", GAME_ENTRY):
    main()
```

`__name__`은 Python이 현재 모듈에 붙여 주는 이름입니다. 편집기에서 직접 실행하면 `__main__`, 썸비 메뉴에서 실행하면 게임 경로를 포함한 이름입니다. `sys.path`는 모듈을 검색할 폴더 목록입니다. 기기 메뉴에서는 게임 파일의 폴더가 기본 목록에 없어 `assets.py`를 못 찾을 수 있으므로 맨 앞에 추가합니다. `insert(0, ...)`는 리스트의 첫 위치에 삽입합니다. 조건문을 사용하는 이유는 일반 Python 테스트에서 `import SteelLink`만 할 경우 무한 게임 루프를 실행하지 않기 위해서입니다. 다르게 설계한다면 별도 시작 파일을 두고 거기서 초기화와 `main()`을 호출하는 방법도 있지만, 여기서는 기존 설치 파일명을 유지합니다.

`test_entrypoint.py`는 직접 실행과 썸비 메뉴 실행 이름을 검사하며 일반 import는 루프를 시작하지 않는지 확인합니다.

## 10. 오프닝·엔딩: 숫자로 시간을 표현하는 상태 머신

```python
def advance_cinematic(limit):
    global cinematic_frame
    a, b = thumby.buttonA.justPressed(), thumby.buttonB.justPressed()
    cinematic_frame = limit if a or b else min(limit, cinematic_frame + 1)
    return cinematic_frame == limit
```

20FPS에서는 화면을 한 번 갱신할 때 프레임 값이 1씩 증가합니다. 오프닝과 엔딩은 `cinematic_frame // CINEMATIC_HOLD`로 같은 연출 프레임을 두 번씩 그리므로 약 10초와 8.4초로 느려집니다. 전투 프레임에는 영향을 주지 않습니다. `divmod` 대신 //와 %를 이용해 장면 번호와 장면 안의 프레임을 분리합니다. `tick // 50`은 0~49에서 0, 50~99에서 1이며 `tick % 50`은 각 장면마다 0~49로 반복됩니다. 기존 컷인과 기체·필살기 그리기 함수에 이 숫자를 전달하므로 영상을 별도 파일로 저장할 필요가 없습니다.

A/B를 누르면 프레임 값을 마지막으로 옮겨 연출만 건너뜁니다. 오프닝의 타이틀 진입, 엔딩의 클리어 표시, 실제 재시작은 각각 별도 상태/입력으로 처리합니다. 연출 전용 기체에는 HP·탄약·경험치가 없고, 피해 계산이나 난수 호출 또한 하지 않으므로 실제 전투 결과를 바꾸지 않습니다. 다른 방식으로 시간을 밀리초 단위로 잴 수도 있지만, 기존 20FPS 전투 연출에 맞춘 프레임 방식이 단순합니다.

## 11. 새 스테이지 출격과 메모리 회수

```python
units, terrain = [], ()
selected_unit = attack_target = selected_weapon = attack_weapon = None
inspect_unit = inspect_mask = inspect_now_mask = inspect_move_mask = None
move_range_cache = counter_weapon = None
counter_options = ()
POSE_FRAMES.clear()
gc.collect()
terrain = stage_terrain(index, route)
```

새 맵의 기체를 만들기 전에 이전 리스트·딕셔너리의 참조를 끊으면 더 이상 사용하지 않는 객체를 GC(garbage collection)가 회수할 수 있습니다. `None` 대입만으로 즉시 메모리가 늘어난다고 가정하지 않고, 스테이지 경계에서 `gc.collect()`를 호출합니다. 그림 캐시도 이전 스테이지에서 불필요한 항목을 정리합니다. 전투 프레임마다 회수하면 연출이 끊길 수 있으므로 출격과 저장 직전처럼 화면 전환 경계에서 실행합니다.

저장 데이터 생성과 파일 저장에서 `MemoryError`가 발생하면 기존 오류 표시가 나오도록 보호합니다. 실제 저장 성공 전에는 새 체크포인트를 완료된 것으로 처리하지 않습니다. 수치·개조·XP·전투 공식은 바뀌지 않습니다.


## 12. 저장 실패와 RAM 복원

```python
had_previous = save_backend.hasItem(CHECKPOINT_KEY)
previous = save_backend.getItem(CHECKPOINT_KEY)
try:
    save_backend.setItem(CHECKPOINT_KEY, data)
    save_backend.save(True)
except (OSError, MemoryError):
    if had_previous:
        save_backend.setItem(CHECKPOINT_KEY, previous)
    else:
        save_backend.delItem(CHECKPOINT_KEY)
```

위 코드는 실제 `campaign.py`의 `persist_named_checkpoint()` 복원 원리를 간추린 것입니다. `setItem`은 RAM의 저장 항목만 바꾸고 `save`가 파일에 반영합니다. 저장 실패 시 이전 항목을 복원하지 않으면 다른 항목을 저장할 때 실패한 데이터까지 파일에 들어갈 수 있습니다. 이전 값의 존재 여부를 따로 기록하면 원래 없던 항목도 정확히 삭제할 수 있습니다. 실제 함수는 삭제 요청도 같은 방식으로 처리하고, 복원 자체가 실패하면 세션의 추가 저장을 중단합니다. 이는 RAM 복구이며 전원 차단이나 저장 장치 오류에 대한 파일 원자성을 보장하지는 않습니다.


## 13. 무장의 탄종과 명중·격추 화면

`rules.py`에서 무장의 공격력과 사거리는 그대로 두고 `effect`만 `SHELL`/`MISSILE`로 구분한다. `finisher_fx.py`의 `draw_projectile`은 이 값에 따라 탄두·날개·잔상을 그린다. 화면상 탄두가 달라도 `resolve_current_strike()`의 피해 판정은 그대로 한 번만 실행한다.

`update_attack()`은 공격 판정 후 마지막 12프레임을 그린다. 적 또는 아군의 HP가 0이면 마지막 폭발 프레임을 표시하고 다음 업데이트에 교전을 완료한다. 생존한 경우에만 결과 능력치 화면을 유지한다. 이처럼 **규칙 계산과 화면 연출을 분리**하면 그래픽을 발전시켜도 게임 밸런스와 저장 데이터는 그대로 유지할 수 있다.

## 14. 근접 필살기의 접근과 타격

```python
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
            ax = 30 + min(3, t)
            pose = "strike"
```

`ax`는 공격하는 기체의 화면 가로 위치입니다. 근접 필살기는 5단계에서 적까지 접근하고, 1단계에서 컷인을 표시한 뒤 2단계에서 앞서 접근한 위치(30)부터 타격합니다. `min(25,t*5)`는 이동량이 25픽셀을 넘지 못하게 제한합니다. 원거리는 다가가지 않고 준비 자세를 사용합니다. 피해는 그림이 아니라 `update_attack()`이 2단계의 마지막에 `resolve_current_strike()`를 한 번 호출할 때 적용합니다. 애니메이션을 건너뛰어도 피해·탄약 계산이 한 번이어야 합니다.

다른 방법은 각 무장에 별도 애니메이션 함수를 두는 것이지만, 현재는 단계와 좌표만 분리해 중복을 줄였습니다. **핵심 개념: 상태에 따라 같은 화면 좌표의 의미가 달라지며, 화면 상태와 게임 규칙은 분리한다.**

## 15. 저장 이름 호환: 데이터와 저장 위치를 분리

```python
backend.setName("SteelLink")
data = backend.getItem(CHECKPOINT_KEY)
if data is None and not backend.hasItem(SAVE_NAMESPACE_READY):
    try:
        backend.setName("ThumbySRPG")
        data = backend.getItem(CHECKPOINT_KEY)
    finally:
        backend.setName("SteelLink")
return data
```

새 이름의 저장이 있으면 그대로 사용합니다. 이전 이름을 읽더라도 `finally`는 성공·실패와 무관하게 새 이름으로 복귀를 시도합니다. 이름 복귀 실패 시에는 세션 저장을 멈춰 기존 파일의 덮어쓰기를 막습니다. 기존 체크포인트 구조는 그대로이고, 다음 정상 저장 때 새 이름의 `steellink_save_v1` 표시도 함께 기록합니다. 체크포인트를 지워도 표시가 남아서 예전 진행이 다시 나타나지 않습니다. 저장 실패 시 체크포인트와 추가 표시를 함께 RAM에서 복원합니다. 원본 옛 저장은 수정하지 않습니다.

**핵심 개념: `try/finally`는 예외가 발생해도 정리 작업을 실행한다.**
