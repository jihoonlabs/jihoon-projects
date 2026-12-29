# Steel Link 캠페인 시험판

표준 Thumby의 72×40 흑백 화면에서 플레이하는 턴제 로봇 SRPG입니다.
리얼계 또는 슈퍼계로 시작해 전용 3맵을 지나면 반대 계열이 합류합니다.
이후 공통 5맵을 진행합니다. 한 번에 8맵, 두 루트를 합치면 서로 다른 맵 11개입니다. 아군은 리얼/슈퍼 각 5기와 전함입니다.

실행 시 리얼 저격·슈퍼 대검의 약 10초의 오프닝을 재생합니다. 마지막 맵을 클리어하면 약 8.4초 동안 보스 폭발과 생존 기체를 보여 준 뒤 루트 클리어 화면으로 이동합니다. 두 연출은 A/B로 건너뛸 수 있습니다.

## 실행

`SteelLink.py`, `assets.py`, `campaign.py`, `enemy_ai.py`, `finisher_fx.py`,
`rules.py`, `cutins.py` 7개를 Thumby의 `/Games/SteelLink/` 폴더에 함께 복사하고 `SteelLink.py`를 실행합니다.
`SteelLink` 저장이 우선이며, 아직 사용하지 않은 새 저장에 진행이 없으면 이전 `ThumbySRPG` 진행을 불러옵니다. 다음 정상 저장부터 `SteelLink`에 기록하고 옛 파일은 보존합니다. 현재 시험판의 실기 실행은 아직 확인하지 않았습니다. 조작은 [매뉴얼](MANUAL.md)을 참고하세요.

## 코드 읽는 순서

- [campaign.py](campaign.py): 루트별 맵 선택, 적 배치, 기체별 HP·EN·장갑·명중·회피 개조
- [enemy_ai.py](enemy_ai.py): 정찰기와 포격기의 이동 칸·표적 선택
- [rules.py](rules.py): 지형과 점유를 반영한 이동 범위, 명중, 탄약과 승패
- [SteelLink.py](SteelLink.py): 입력, 화면 전환, 전투와 인터미션 연결
- [assets.py](assets.py): 16×16 아군·전함·적 도트와 보병형 무장 레이어
- [finisher_fx.py](finisher_fx.py): 투사체·회피·필살기 연출
- [cutins.py](cutins.py): 승인된 기체별 72×40 컷인과 방향 반전 표시

저장소 루트에서 테스트를 실행할 수 있습니다.

```sh
python3 -m unittest discover -s micropython/Thumby/SRPG-v1 -p 'test_*.py' -v
```

기존 공개 그림: [72×40 컷인](../../../docs/personal-game-ai/assets/srpg-v1-cutins-preview.png),
[16×16 기체 시안](../../../docs/personal-game-ai/assets/srpg-v1-pixel-mech-sprites.svg),
[도트 에디터](tools/mech-sprite-editor.html).
