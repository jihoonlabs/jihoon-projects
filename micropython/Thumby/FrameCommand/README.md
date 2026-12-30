# Frame Command — Thumby 기본 예제

72×40 흑백 기기의 최소 턴제 게임 구조를 보여 주는 단일 맵 실습입니다.
일반 도형만 사용하며, 이동·공격·적 턴·승패 처리로 한 판을 완성할 수 있습니다.

## 설치 및 조작

기기의 `/Games/FrameCommandDemo/` 폴더에 `FrameCommandDemo.py`와 `rules.py`를 함께 넣고 게임 메뉴에서 FrameCommandDemo를 실행합니다. 공개 예제의 설치 폴더는 완성 게임과 다릅니다.

- 방향키: 칸 선택
- A: 현재 위치와 인접한 빈 칸으로 이동하거나 인접 적 공격
- B: 행동 없이 적 턴으로 진행
- 승패 화면에서 A: 재시작

## 구조 및 검증

`rules.py`는 게임 상태와 판정을 담당하고 `FrameCommandDemo.py`는 버튼 입력과 도형 렌더링을 처리합니다. Python으로 규칙을 실행하는 방법:

```sh
python3 -m unittest discover -s micropython/Thumby/FrameCommand -p 'test_*.py'
```

공개 예제는 한 맵의 최소 로직만 포함합니다.
