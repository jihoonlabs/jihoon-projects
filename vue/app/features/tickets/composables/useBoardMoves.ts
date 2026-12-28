import { computed, type ComputedRef, type Ref, watch } from 'vue';

import type { useTicketStore } from '../store/useTicketStore';
import type { AssigneeFilter } from '../utils/filterTickets';
import { useBoardDrag } from './useBoardDrag';
import { useTicketMove } from './useTicketMove';

interface BoardMovesDeps {
  store: ReturnType<typeof useTicketStore>;
  selectedProjectId: { readonly value: string | null };
  selectedProject: { readonly value: { boardVersion: number } | null };
  canWrite: { readonly value: boolean };
  loading: Ref<boolean>;
  searchQuery: Ref<string>;
  assigneeFilter: Ref<AssigneeFilter>;
  setBoardVersion: (projectId: string, version: number) => void;
  refreshBoardVersions: () => Promise<void>;
}

/**
 * ボードの移動に関する全て（ドラッグ可否、キーボード、保存、ボード版番号の更新）を一つにまとめる。
 * ページは、ここが返す値を画面に渡すだけでよい。
 */
export function useBoardMoves(deps: BoardMovesDeps) {
  // 移動は「単一の書き込み可能なプロジェクト」かつ「絞り込みなし」のときだけ許す。
  // 全体表示や絞り込み中は、見えている並びと保存する位置がずれるため。
  const dragEnabled: ComputedRef<boolean> = computed(
    () =>
      Boolean(deps.selectedProject.value) &&
      deps.canWrite.value &&
      !deps.loading.value &&
      !deps.store.isLoading &&
      deps.searchQuery.value === '' &&
      deps.assigneeFilter.value === 'ALL',
  );

  const projectTickets = computed(() =>
    deps.store.tickets.filter(
      (ticket) => ticket.projectId === deps.selectedProjectId.value,
    ),
  );

  const move = useTicketMove({
    store: deps.store,
    projectId: computed(() =>
      dragEnabled.value ? deps.selectedProjectId.value : null,
    ),
    boardVersion: computed(
      () => deps.selectedProject.value?.boardVersion ?? null,
    ),
    setBoardVersion: deps.setBoardVersion,
    refreshBoardVersions: deps.refreshBoardVersions,
  });

  const drag = useBoardDrag({
    enabled: dragEnabled,
    tickets: projectTickets,
    onMove: (ticketId, status, position) => {
      void move.moveTicket(ticketId, status, position);
    },
  });

  // チケットを書き込んだら、サーバーのボード版番号が上がるので読み直す
  watch(
    () => deps.store.writeCount,
    () => {
      void deps.refreshBoardVersions();
    },
  );

  return {
    dragEnabled,
    pickedId: computed(() => drag.picked.value?.ticketId ?? null),
    onCardKeydown: drag.onCardKeydown,
    onCardFocusOut: drag.onCardFocusOut,
    onPointerDrop: drag.onPointerDrop,
  };
}
