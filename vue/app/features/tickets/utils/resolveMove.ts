import type { Ticket, TicketStatus } from '../types/ticket';

export interface ResolvedMove {
  status: TicketStatus;
  position: number;
}

/**
 * ドロップ先の列と列内の位置（動かすカードを除いた並びの何番目か）から、API に送る状態と位置を決める。
 * 位置は 0 から列の件数まで。範囲外は端に丸める。対象のチケットが無ければ null。
 */
export function resolveMove(
  tickets: readonly Ticket[],
  ticketId: string,
  targetStatus: TicketStatus,
  targetIndex: number,
): ResolvedMove | null {
  if (!tickets.some((ticket) => ticket.id === ticketId)) return null;

  const targetCount = tickets.filter(
    (ticket) => ticket.id !== ticketId && ticket.status === targetStatus,
  ).length;
  const position = Math.min(Math.max(Math.trunc(targetIndex), 0), targetCount);

  return { status: targetStatus, position };
}
