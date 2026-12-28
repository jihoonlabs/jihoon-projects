import { computed, ref } from 'vue';
import { describe, expect, it, vi } from 'vitest';

import type { useTicketStore } from '../../store/useTicketStore';
import { useBoardMoves } from '../useBoardMoves';

type Store = ReturnType<typeof useTicketStore>;

const setup = (
  overrides: { storeLoading?: boolean; canWrite?: boolean } = {},
) => {
  const store = {
    tickets: [],
    isLoading: overrides.storeLoading ?? false,
    writeCount: 0,
    moveTicket: vi.fn(async () => 1),
    fetchTickets: vi.fn(async () => undefined),
    error: null,
  } as unknown as Store;

  return useBoardMoves({
    store,
    selectedProjectId: computed(() => '1'),
    selectedProject: computed(() => ({ boardVersion: 1 })),
    canWrite: computed(() => overrides.canWrite ?? true),
    loading: ref(false),
    searchQuery: ref(''),
    assigneeFilter: ref('ALL'),
    setBoardVersion: vi.fn(),
    refreshBoardVersions: vi.fn(async () => undefined),
  });
};

describe('ボード移動の可否', () => {
  it('単一の書き込み可能なプロジェクトで絞り込みなしなら、ドラッグできること', () => {
    expect(setup().dragEnabled.value).toBe(true);
  });

  it('チケットの読み込み中はドラッグできないこと', () => {
    expect(setup({ storeLoading: true }).dragEnabled.value).toBe(false);
  });

  it('書き込み権限が無ければドラッグできないこと', () => {
    expect(setup({ canWrite: false }).dragEnabled.value).toBe(false);
  });
});
