import type { ComputedRef } from 'vue';

import { BOARD_CHANGED_MESSAGE } from '../api/ticketMoveApi';
import { TICKET_ERROR_MESSAGE, TicketApiError } from '../api/apiErrors';
import type { useTicketStore } from '../store/useTicketStore';
import type { TicketStatus } from '../types/ticket';

interface TicketMoveDeps {
  store: ReturnType<typeof useTicketStore>;
  /** 移動できるプロジェクト（単一選択かつ書き込み可能な時だけ値がある） */
  projectId: ComputedRef<string | null>;
  /** そのプロジェクトの直前に読んだボード版番号 */
  boardVersion: ComputedRef<number | null>;
  setBoardVersion: (projectId: string, version: number) => void;
  refreshBoardVersions: () => Promise<void>;
}

/**
 * ボード上の移動を、サーバーへ送って結果を反映する。
 * 409（ボードが他の人により変わった）のときは、保存されていない位置を残さず、
 * チケットとボード版番号を読み直してから案内を出す。
 */
export function useTicketMove(deps: TicketMoveDeps) {
  async function moveTicket(
    ticketId: string,
    status: TicketStatus,
    position: number,
  ): Promise<void> {
    const projectId = deps.projectId.value;
    const boardVersion = deps.boardVersion.value;
    if (projectId === null || boardVersion === null) return;

    try {
      const next = await deps.store.moveTicket(ticketId, {
        status,
        position,
        boardVersion,
      });
      deps.setBoardVersion(projectId, next);
    } catch (failure) {
      const boardChanged =
        failure instanceof TicketApiError && failure.status === 409;

      if (boardChanged) {
        await Promise.all([
          deps.store.fetchTickets(),
          deps.refreshBoardVersions(),
        ]);
      }
      // 読み直しで消えるので、取得の後に案内を出す
      deps.store.error = boardChanged
        ? BOARD_CHANGED_MESSAGE
        : TICKET_ERROR_MESSAGE;
    }
  }

  return { moveTicket };
}
