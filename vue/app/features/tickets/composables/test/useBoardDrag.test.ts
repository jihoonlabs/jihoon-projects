import { computed } from 'vue';
import { describe, expect, it, vi } from 'vitest';

import { toTicket } from '../../api/ticketMapper';
import { ticketFixture } from '../../api/test/ticketFixture';
import type { Ticket } from '../../types/ticket';
import { useBoardDrag } from '../useBoardDrag';

const ticket = (overrides: Parameters<typeof ticketFixture>[0] = {}) =>
  toTicket(ticketFixture(overrides));

const board: Ticket[] = [
  ticket({ id: 'a', status: 'TODO', position: 0 }),
  ticket({ id: 'b', status: 'TODO', position: 1 }),
  ticket({ id: 'c', status: 'DONE', position: 0 }),
];

const keyEvent = (key: string, onCard = true) => {
  const card = {};
  return {
    key,
    target: onCard ? card : {},
    currentTarget: card,
    preventDefault: vi.fn(),
  } as unknown as KeyboardEvent & { preventDefault: ReturnType<typeof vi.fn> };
};

const setup = (enabled = true) => {
  const onMove = vi.fn();
  const drag = useBoardDrag({
    enabled: computed(() => enabled),
    tickets: computed(() => board),
    onMove,
  });
  return { drag, onMove };
};

describe('ボードのドラッグ（キーボード）', () => {
  it('Space で掴み、方向キーで動かし、Space で置くと移動を 1 回だけ通知すること', () => {
    const { drag, onMove } = setup();

    drag.onCardKeydown(board[0]!, keyEvent(' '));
    expect(drag.picked.value?.ticketId).toBe('a');

    drag.onCardKeydown(board[0]!, keyEvent('ArrowDown'));
    drag.onCardKeydown(board[0]!, keyEvent('ArrowRight'));
    drag.onCardKeydown(board[0]!, keyEvent(' '));

    expect(drag.picked.value).toBeNull();
    expect(onMove).toHaveBeenCalledTimes(1);
    expect(onMove).toHaveBeenCalledWith('a', 'IN_PROGRESS', 0);
  });

  it('Esc で掴みを取り消し、移動を通知しないこと', () => {
    const { drag, onMove } = setup();

    drag.onCardKeydown(board[0]!, keyEvent(' '));
    drag.onCardKeydown(board[0]!, keyEvent('ArrowRight'));
    drag.onCardKeydown(board[0]!, keyEvent('Escape'));

    expect(drag.picked.value).toBeNull();
    expect(onMove).not.toHaveBeenCalled();
  });

  it('掴んだままフォーカスが別の要素へ移ったら、掴みを取り消して保存しないこと', () => {
    const { drag, onMove } = setup();
    const card = {};
    const button = {};
    const press = (key: string, target: object) =>
      ({
        key,
        target,
        currentTarget: card,
        preventDefault: vi.fn(),
      }) as unknown as KeyboardEvent;

    drag.onCardKeydown(board[0]!, press(' ', card));
    drag.onCardKeydown(board[0]!, press(' ', button));

    expect(drag.picked.value).toBeNull();
    expect(onMove).not.toHaveBeenCalled();
  });

  it('掴んだまま別のカードにフォーカスが移ったら、そのカードの Space で保存しないこと', () => {
    const { drag, onMove } = setup();
    const cardA = {};
    const cardB = {};
    const press = (key: string, card: object) =>
      ({
        key,
        target: card,
        currentTarget: card,
        preventDefault: vi.fn(),
      }) as unknown as KeyboardEvent;

    drag.onCardKeydown(board[0]!, {
      ...press(' ', cardA),
      currentTarget: cardA,
      target: cardA,
    } as unknown as KeyboardEvent);
    drag.onCardKeydown(board[0]!, {
      ...press('ArrowRight', cardA),
      currentTarget: cardA,
      target: cardA,
    } as unknown as KeyboardEvent);
    drag.onCardKeydown(board[1]!, press(' ', cardB));

    expect(drag.picked.value).toBeNull();
    expect(onMove).not.toHaveBeenCalled();
  });

  it('掴んだままフォーカスがカードから出たら、戻ってからの Space で前の移動を保存しないこと', () => {
    const { drag, onMove } = setup();
    const card = {};
    const key = (k: string) =>
      ({
        key: k,
        target: card,
        currentTarget: card,
        preventDefault: vi.fn(),
      }) as unknown as KeyboardEvent;
    const focusOut = {
      target: card,
      currentTarget: card,
    } as unknown as FocusEvent;

    drag.onCardKeydown(board[0]!, key(' '));
    drag.onCardKeydown(board[0]!, key('ArrowRight'));
    drag.onCardFocusOut(board[0]!, focusOut);
    expect(drag.picked.value).toBeNull();

    drag.onCardKeydown(board[0]!, key(' '));
    drag.onCardKeydown(board[0]!, key(' '));

    expect(onMove).not.toHaveBeenCalled();
  });

  it('元の位置に置いたときは移動を通知しないこと', () => {
    const { drag, onMove } = setup();

    drag.onCardKeydown(board[0]!, keyEvent(' '));
    drag.onCardKeydown(board[0]!, keyEvent(' '));

    expect(onMove).not.toHaveBeenCalled();
  });

  it('掴んでいない間は Tab などのキーを止めないこと', () => {
    const { drag } = setup();
    const tab = keyEvent('Tab');

    drag.onCardKeydown(board[0]!, tab);

    expect(tab.preventDefault).not.toHaveBeenCalled();
  });

  it('カード以外（タイトルのボタン）の Space では掴まないこと', () => {
    const { drag } = setup();

    drag.onCardKeydown(board[0]!, keyEvent(' ', false));

    expect(drag.picked.value).toBeNull();
  });

  it('無効なとき（全体表示や絞り込み中）は何もしないこと', () => {
    const { drag, onMove } = setup(false);

    drag.onCardKeydown(board[0]!, keyEvent(' '));
    drag.onPointerDrop('a', 'DONE', 0);

    expect(drag.picked.value).toBeNull();
    expect(onMove).not.toHaveBeenCalled();
  });

  it('マウスで列を越えてドロップしたら、移動先の位置で通知すること', () => {
    const { drag, onMove } = setup();

    drag.onPointerDrop('a', 'DONE', 0);

    expect(onMove).toHaveBeenCalledWith('a', 'DONE', 0);
  });
});
