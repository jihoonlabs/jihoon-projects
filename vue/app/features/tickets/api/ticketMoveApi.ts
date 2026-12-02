import { useProtectedApi } from '~/features/auth/api/protectedRequest';

import type { Ticket, TicketResponse, TicketStatus } from '../types/ticket';
import { TicketApiError, translateFailure } from './apiErrors';
import { readTicket, toWriteError } from './ticketWriteApi';

export const BOARD_CHANGED_MESSAGE =
  'ボードが他の人により変更されました。最新の状態を読み込みます。';

export interface MoveTicketInput {
  status: TicketStatus;
  position: number;
  /** 直前に読んだボードの版番号。サーバーはこれと一致しない場合に 409 を返す。 */
  boardVersion: number;
}

export interface MoveTicketResult {
  ticket: Ticket;
  /** 移動後の新しいボード版番号。次の移動にはこの値を使う。 */
  boardVersion: number;
}

/**
 * チケットの移動（状態と順序）。ボード版番号が古いと 409 になり、呼び出し側は表示を読み直す。
 */
export function useTicketMoveApi() {
  const api = useProtectedApi();

  return {
    async moveTicket(
      id: string,
      input: MoveTicketInput,
      signal?: AbortSignal,
    ): Promise<MoveTicketResult> {
      const response = await translateFailure(
        api.sendJson<{
          data?: TicketResponse | null;
          board_version?: number;
        }>(
          'PATCH',
          `/api/tickets/${encodeURIComponent(id)}/move`,
          {
            status: input.status,
            position: input.position,
            board_version: input.boardVersion,
          },
          { signal },
        ),
        toMoveError,
      );

      if (!response || typeof response.board_version !== 'number') {
        throw new TicketApiError('チケットの応答形式が不正です。');
      }

      return {
        ticket: readTicket(response),
        boardVersion: response.board_version,
      };
    },
  };
}

/**
 * 409 はボード版番号の不一致として扱う（チケット単体の競合とは区別する）。
 */
const toMoveError = (error: unknown): Error => {
  if (hasConflictStatus(error)) {
    return new TicketApiError(BOARD_CHANGED_MESSAGE, 409, error.code);
  }

  return toWriteError(error);
};

/**
 * クラスの同一性に頼らず、HTTP 409 かを判定する（テストや二重読み込みでも同じ判定にする）
 */
function hasConflictStatus(
  error: unknown,
): error is { status: 409; code?: string } {
  return (
    typeof error === 'object' &&
    error !== null &&
    'status' in error &&
    (error as { status: unknown }).status === 409
  );
}
