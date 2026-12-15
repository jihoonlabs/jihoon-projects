import { describe, expect, it } from 'vitest';

import { toTicket } from '../../api/ticketMapper';
import { ticketFixture } from '../../api/test/ticketFixture';
import { applyLocalMove } from '../applyLocalMove';

const ticket = (overrides: Parameters<typeof ticketFixture>[0] = {}) =>
  toTicket(ticketFixture(overrides));

const summary = (tickets: ReturnType<typeof applyLocalMove>) =>
  tickets
    .map((t) => `${t.id}:${t.status}:${t.position}`)
    .sort()
    .join(' ');

describe('画面上の先行移動', () => {
  it('同じ列の中で並べ替えると、列全体の位置を 0 から詰め直すこと', () => {
    const board = [
      ticket({ id: 'a', status: 'TODO', position: 0 }),
      ticket({ id: 'b', status: 'TODO', position: 1 }),
      ticket({ id: 'c', status: 'TODO', position: 2 }),
    ];

    const next = applyLocalMove(board, 'a', 'TODO', 2);

    expect(summary(next)).toBe('a:TODO:2 b:TODO:0 c:TODO:1');
  });

  it('別の列へ移すと、移動先に挿入し移動元の列を詰め直すこと', () => {
    const board = [
      ticket({ id: 'a', status: 'TODO', position: 0 }),
      ticket({ id: 'b', status: 'TODO', position: 1 }),
      ticket({ id: 'c', status: 'DONE', position: 0 }),
    ];

    const next = applyLocalMove(board, 'a', 'DONE', 0);

    expect(summary(next)).toBe('a:DONE:0 b:TODO:0 c:DONE:1');
  });

  it('移動先の位置が範囲外なら末尾に入ること', () => {
    const board = [
      ticket({ id: 'a', status: 'TODO', position: 0 }),
      ticket({ id: 'c', status: 'DONE', position: 0 }),
    ];

    const next = applyLocalMove(board, 'a', 'DONE', 99);

    expect(summary(next)).toBe('a:DONE:1 c:DONE:0');
  });

  it('同じプロジェクトの外のチケットは変更しないこと', () => {
    const board = [
      ticket({ id: 'a', project_id: '1', status: 'TODO', position: 0 }),
      ticket({ id: 'x', project_id: '2', status: 'DONE', position: 5 }),
    ];

    const next = applyLocalMove(board, 'a', 'DONE', 0);

    expect(next.find((t) => t.id === 'x')).toEqual(
      board.find((t) => t.id === 'x'),
    );
  });

  it('対象が無ければ一覧を変えずに返すこと', () => {
    const board = [ticket({ id: 'a', status: 'TODO', position: 0 })];

    expect(applyLocalMove(board, 'missing', 'DONE', 0)).toEqual(board);
  });

  it('元の配列を書き換えないこと', () => {
    const board = [
      ticket({ id: 'a', status: 'TODO', position: 0 }),
      ticket({ id: 'b', status: 'TODO', position: 1 }),
    ];
    const snapshot = JSON.stringify(board);

    applyLocalMove(board, 'a', 'TODO', 1);

    expect(JSON.stringify(board)).toBe(snapshot);
  });
});
