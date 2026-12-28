import { type ComputedRef, ref } from 'vue';

import type { Ticket, TicketStatus } from '../types/ticket';
import {
  type KeyboardMoveState,
  startKeyboardMove,
  stepKeyboardMove,
} from '../utils/keyboardMove';
import { resolveMove } from '../utils/resolveMove';

interface BoardDragDeps {
  /** 単一の書き込み可能なプロジェクトを、絞り込みなしで表示しているときだけ true */
  enabled: ComputedRef<boolean>;
  /** 移動判定に使う、そのプロジェクトのチケット全件 */
  tickets: ComputedRef<Ticket[]>;
  onMove: (ticketId: string, status: TicketStatus, position: number) => void;
}

const MOVE_KEYS = ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'];

/**
 * ボードのドラッグ操作。マウスは SortableJS（vue-draggable-plus）の終了通知を受け取り、
 * キーボードは Space で掴み、方向キーで動かし、Space で置く。Esc で取り消す。
 */
export function useBoardDrag(deps: BoardDragDeps) {
  // 掴んでいるカードの状態（キーボード）。掴んでいなければ null。
  const picked = ref<KeyboardMoveState | null>(null);

  function drop(ticketId: string, status: TicketStatus, index: number): void {
    const resolved = resolveMove(deps.tickets.value, ticketId, status, index);
    if (!resolved) return;

    const current = deps.tickets.value.find((t) => t.id === ticketId);
    if (
      current &&
      current.status === resolved.status &&
      current.position === resolved.position
    ) {
      return;
    }

    deps.onMove(ticketId, resolved.status, resolved.position);
  }

  /** マウスでドロップされたとき（移動先の列と、列の中の新しい位置） */
  function onPointerDrop(
    ticketId: string,
    status: TicketStatus,
    index: number,
  ): void {
    if (!deps.enabled.value) return;
    drop(ticketId, status, index);
  }

  /**
   * カードのキー操作。カード自身にフォーカスがあるときだけ掴める
   * （タイトルのボタンの Space は従来どおり開く操作のまま）。
   * 掴んでいる間は、移動に関係するキーだけを横取りする（Tab などは通す）。
   */
  function onCardKeydown(ticket: Ticket, event: KeyboardEvent): void {
    if (!deps.enabled.value) return;

    if (picked.value === null) {
      if (event.key !== ' ' || event.target !== event.currentTarget) return;

      const started = startKeyboardMove(deps.tickets.value, ticket.id);
      if (!started) return;

      event.preventDefault();
      picked.value = started;
      return;
    }

    // 掴んだまま別の要素（タイトルのボタン）や別のカードにフォーカスが移ったら、掴みは取り消す。
    // そのキーで、掴んでいたカードが保存されないようにするため。
    if (
      event.target !== event.currentTarget ||
      ticket.id !== picked.value.ticketId
    ) {
      picked.value = null;
      return;
    }

    const isControl = event.key === 'Escape' || event.key === ' ';
    if (!isControl && !MOVE_KEYS.includes(event.key)) return;

    event.preventDefault();

    if (event.key === 'Escape') {
      picked.value = null;
      return;
    }

    if (event.key === ' ') {
      const current = picked.value;
      picked.value = null;
      drop(current.ticketId, current.status, current.index);
      return;
    }

    picked.value = stepKeyboardMove(
      picked.value,
      deps.tickets.value,
      event.key,
    );
  }

  /**
   * 掴んでいるカードからフォーカスが出たら、掴みを取り消す。
   * キーが押されるまで待つと、Tab などで離れた後の操作で古い掴みが残ってしまうため。
   */
  function onCardFocusOut(ticket: Ticket, event: FocusEvent): void {
    if (picked.value?.ticketId !== ticket.id) return;

    // カード内の要素同士の移動は掴みを保つ。カードの外に出たときだけ取り消す。
    const next = event.relatedTarget;
    const card = event.currentTarget;
    if (next instanceof Node && card instanceof Node && card.contains(next))
      return;

    picked.value = null;
  }

  return {
    picked,
    onPointerDrop,
    onCardKeydown,
    onCardFocusOut,
  };
}
