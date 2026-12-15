import type { Ticket, TicketStatus } from '../types/ticket';
import { BOARD_COLUMNS } from './boardColumns';

/**
 * キーボードで掴んでいるチケットの状態。
 * index は移動先の列で、掴んでいるカードを除いた並びの何番目か（resolveMove と同じ意味）。
 */
export interface KeyboardMoveState {
  ticketId: string;
  status: TicketStatus;
  index: number;
}

const COLUMN_IDS = BOARD_COLUMNS.map((column) => column.id);

/** 掴んでいるカードを除いた、指定の列の件数 */
function countExcluding(
  tickets: readonly Ticket[],
  ticketId: string,
  status: TicketStatus,
): number {
  return tickets.filter(
    (ticket) => ticket.id !== ticketId && ticket.status === status,
  ).length;
}

/**
 * 掴み始める。対象が無ければ null。
 */
export function startKeyboardMove(
  tickets: readonly Ticket[],
  ticketId: string,
): KeyboardMoveState | null {
  const moving = tickets.find((ticket) => ticket.id === ticketId);
  if (!moving) return null;

  const sameColumn = tickets
    .filter((ticket) => ticket.status === moving.status)
    .sort((a, b) => a.position - b.position);
  const index = sameColumn.findIndex((ticket) => ticket.id === ticketId);

  return { ticketId, status: moving.status, index: Math.max(index, 0) };
}

/**
 * キー操作で移動先を変える。
 * - 上下: 列の中の位置
 * - 左右: 隣の列（端では動かない）
 * 位置は列の件数の範囲に収める。それ以外のキーは状態をそのまま返す。
 */
export function stepKeyboardMove(
  state: KeyboardMoveState,
  tickets: readonly Ticket[],
  key: string,
): KeyboardMoveState {
  const count = countExcluding(tickets, state.ticketId, state.status);

  switch (key) {
    case 'ArrowUp':
      return { ...state, index: Math.max(state.index - 1, 0) };
    case 'ArrowDown':
      return { ...state, index: Math.min(state.index + 1, count) };
    case 'ArrowLeft':
    case 'ArrowRight': {
      const current = COLUMN_IDS.indexOf(state.status);
      const next = key === 'ArrowLeft' ? current - 1 : current + 1;
      if (next < 0 || next >= COLUMN_IDS.length) return state;

      const status = COLUMN_IDS[next]!;
      const nextCount = countExcluding(tickets, state.ticketId, status);
      return { ...state, status, index: Math.min(state.index, nextCount) };
    }
    default:
      return state;
  }
}
