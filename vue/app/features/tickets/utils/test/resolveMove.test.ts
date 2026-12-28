import { describe, expect, it } from 'vitest';

import { toTicket } from '../../api/ticketMapper';
import { ticketFixture } from '../../api/test/ticketFixture';
import { resolveMove } from '../resolveMove';

const ticket = (overrides: Parameters<typeof ticketFixture>[0] = {}) =>
  toTicket(ticketFixture(overrides));

const board = [
  ticket({ id: 'a', status: 'TODO', position: 0 }),
  ticket({ id: 'b', status: 'TODO', position: 1 }),
  ticket({ id: 'c', status: 'DONE', position: 0 }),
];

describe('ドロップ位置の解決', () => {
  it('別の列の途中へ入れると、その列の位置をそのまま返すこと', () => {
    expect(resolveMove(board, 'c', 'TODO', 1)).toEqual({
      status: 'TODO',
      position: 1,
    });
  });

  it('同じ列で動かすとき、動かすカード自身を数えないこと', () => {
    // a を末尾へ動かす: 列の件数は a を除いて 1（b のみ）。
    expect(resolveMove(board, 'a', 'TODO', 1)).toEqual({
      status: 'TODO',
      position: 1,
    });
  });

  it('列の件数を超える位置は末尾に丸めること', () => {
    expect(resolveMove(board, 'c', 'TODO', 99)).toEqual({
      status: 'TODO',
      position: 2,
    });
  });

  it('負の位置は先頭に丸めること', () => {
    expect(resolveMove(board, 'c', 'TODO', -3)).toEqual({
      status: 'TODO',
      position: 0,
    });
  });

  it('空の列へは位置 0 になること', () => {
    expect(resolveMove(board, 'a', 'IN_REVIEW', 0)).toEqual({
      status: 'IN_REVIEW',
      position: 0,
    });
  });

  it('対象のチケットが無ければ null を返すこと', () => {
    expect(resolveMove(board, 'missing', 'TODO', 0)).toBeNull();
  });
});
