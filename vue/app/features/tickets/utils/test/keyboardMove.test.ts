import { describe, expect, it } from 'vitest';

import { toTicket } from '../../api/ticketMapper';
import { ticketFixture } from '../../api/test/ticketFixture';
import { startKeyboardMove, stepKeyboardMove } from '../keyboardMove';

const ticket = (overrides: Parameters<typeof ticketFixture>[0] = {}) =>
  toTicket(ticketFixture(overrides));

const board = [
  ticket({ id: 'a', status: 'TODO', position: 0 }),
  ticket({ id: 'b', status: 'TODO', position: 1 }),
  ticket({ id: 'c', status: 'DONE', position: 0 }),
];

describe('キーボードでの掴んで移動', () => {
  it('掴んだ直後は、今の列と今の位置を移動先として持つこと', () => {
    expect(startKeyboardMove(board, 'b')).toEqual({
      ticketId: 'b',
      status: 'TODO',
      index: 1,
    });
  });

  it('対象が無ければ掴めないこと', () => {
    expect(startKeyboardMove(board, 'missing')).toBeNull();
  });

  it('上下キーで列の中の位置を変え、範囲の外へ出ないこと', () => {
    const start = startKeyboardMove(board, 'a')!;

    const down = stepKeyboardMove(start, board, 'ArrowDown');
    expect(down.index).toBe(1);
    expect(stepKeyboardMove(down, board, 'ArrowDown').index).toBe(1);
    expect(stepKeyboardMove(start, board, 'ArrowUp').index).toBe(0);
  });

  it('左右キーで隣の列へ移り、位置は移動先の件数に収めること', () => {
    const start = startKeyboardMove(board, 'a')!;

    const right = stepKeyboardMove({ ...start, index: 1 }, board, 'ArrowRight');

    expect(right).toEqual({ ticketId: 'a', status: 'IN_PROGRESS', index: 0 });
  });

  it('列の端では左右キーで動かないこと', () => {
    const start = { ticketId: 'a', status: 'BACKLOG' as const, index: 0 };

    expect(stepKeyboardMove(start, board, 'ArrowLeft')).toEqual(start);
  });

  it('関係のないキーでは状態を変えないこと', () => {
    const start = startKeyboardMove(board, 'a')!;

    expect(stepKeyboardMove(start, board, 'x')).toEqual(start);
  });
});
