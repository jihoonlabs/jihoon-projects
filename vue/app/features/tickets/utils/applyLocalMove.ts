import type { Ticket, TicketStatus } from '../types/ticket';

/**
 * サーバーへ送る前に、画面上の一覧へ移動結果を先に反映する（同じプロジェクト内だけ並べ直す）。
 * 移動先は position の位置へ挿入し、移動元の列も詰め直す。元の配列は変更しない。
 * 対象が無ければ元の一覧をそのまま返す。
 */
export function applyLocalMove(
  tickets: readonly Ticket[],
  ticketId: string,
  status: TicketStatus,
  position: number,
): Ticket[] {
  const moving = tickets.find((ticket) => ticket.id === ticketId);
  if (!moving) return [...tickets];

  const sameProject = tickets.filter(
    (ticket) => ticket.projectId === moving.projectId,
  );
  const others = sameProject.filter((ticket) => ticket.id !== ticketId);

  const target = others
    .filter((ticket) => ticket.status === status)
    .sort((a, b) => a.position - b.position);
  const insertAt = Math.min(Math.max(Math.trunc(position), 0), target.length);
  const targetOrder = [
    ...target.slice(0, insertAt),
    moving,
    ...target.slice(insertAt),
  ];

  const newPositions = new Map<string, number>();
  targetOrder.forEach((ticket, index) => newPositions.set(ticket.id, index));

  if (moving.status !== status) {
    others
      .filter((ticket) => ticket.status === moving.status)
      .sort((a, b) => a.position - b.position)
      .forEach((ticket, index) => newPositions.set(ticket.id, index));
  }

  return tickets.map((ticket) => {
    if (ticket.id === ticketId) {
      return { ...ticket, status, position: newPositions.get(ticketId) ?? 0 };
    }
    const next = newPositions.get(ticket.id);
    return next === undefined || ticket.projectId !== moving.projectId
      ? ticket
      : { ...ticket, position: next };
  });
}
