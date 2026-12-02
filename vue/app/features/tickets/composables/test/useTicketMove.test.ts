import { computed } from 'vue';
import { describe, expect, it, vi } from 'vitest';

import { BOARD_CHANGED_MESSAGE } from '../../api/ticketMoveApi';
import { TICKET_ERROR_MESSAGE, TicketApiError } from '../../api/apiErrors';
import type { useTicketStore } from '../../store/useTicketStore';
import { useTicketMove } from '../useTicketMove';

type Store = ReturnType<typeof useTicketStore>;

const makeStore = (moveTicket: ReturnType<typeof vi.fn>) =>
  ({
    moveTicket,
    fetchTickets: vi.fn(async () => undefined),
    error: null,
  }) as unknown as Store;

const setup = (moveTicket: ReturnType<typeof vi.fn>, projectId = '1') => {
  const store = makeStore(moveTicket);
  const setBoardVersion = vi.fn();
  const refreshBoardVersions = vi.fn(async () => undefined);
  const move = useTicketMove({
    store,
    projectId: computed(() => projectId),
    boardVersion: computed(() => 7),
    setBoardVersion,
    refreshBoardVersions,
  });
  return { store, move, setBoardVersion, refreshBoardVersions };
};

describe('ボード上の移動（保存と失敗時の扱い）', () => {
  it('成功したら新しいボード版番号をプロジェクトに反映すること', async () => {
    const moveTicket = vi.fn(async () => 8);
    const { move, setBoardVersion, store } = setup(moveTicket);

    await move.moveTicket('t1', 'DONE', 2);

    expect(moveTicket).toHaveBeenCalledWith('t1', {
      status: 'DONE',
      position: 2,
      boardVersion: 7,
    });
    expect(setBoardVersion).toHaveBeenCalledWith('1', 8);
    expect(store.error).toBeNull();
  });

  it('409 のときは、チケットとボード版番号を読み直してから案内を出すこと', async () => {
    const moveTicket = vi.fn(async () => {
      throw new TicketApiError('conflict', 409);
    });
    const { move, store, refreshBoardVersions } = setup(moveTicket);

    await move.moveTicket('t1', 'DONE', 0);

    expect(store.fetchTickets).toHaveBeenCalledTimes(1);
    expect(refreshBoardVersions).toHaveBeenCalledTimes(1);
    expect(store.error).toBe(BOARD_CHANGED_MESSAGE);
  });

  it('クラスが別でも名前と status で 409 を判定すること（二重読み込み対策）', async () => {
    const duplicated = Object.assign(new Error('conflict'), {
      name: 'TicketApiError',
      status: 409,
    });
    const moveTicket = vi.fn(async () => {
      throw duplicated;
    });
    const { move, store, refreshBoardVersions } = setup(moveTicket);

    await move.moveTicket('t1', 'DONE', 0);

    expect(store.fetchTickets).toHaveBeenCalledTimes(1);
    expect(refreshBoardVersions).toHaveBeenCalledTimes(1);
    expect(store.error).toBe(BOARD_CHANGED_MESSAGE);
  });

  it('409 以外の失敗は一般の案内を出し、再読み込みはしないこと', async () => {
    const moveTicket = vi.fn(async () => {
      throw new TicketApiError('server', 500);
    });
    const { move, store, refreshBoardVersions, setBoardVersion } =
      setup(moveTicket);

    await move.moveTicket('t1', 'DONE', 0);

    expect(store.fetchTickets).not.toHaveBeenCalled();
    expect(refreshBoardVersions).not.toHaveBeenCalled();
    expect(setBoardVersion).not.toHaveBeenCalled();
    expect(store.error).toBe(TICKET_ERROR_MESSAGE);
  });

  it('プロジェクトが決まっていない（全体表示など）ときは保存しないこと', async () => {
    const moveTicket = vi.fn(async () => 8);
    const { move } = setup(moveTicket, null as unknown as string);

    await move.moveTicket('t1', 'DONE', 0);

    expect(moveTicket).not.toHaveBeenCalled();
  });
});
