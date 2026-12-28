<script setup lang="ts">
import { useDraggable } from 'vue-draggable-plus';

import type { Ticket, TicketStatus } from '../../types/ticket';
import { restoreDragPosition } from '../../utils/restoreDragPosition';
import TicketCard from '../TicketCard/TicketCard.vue';

const props = defineProps<{
  label: string;
  status: TicketStatus;
  tickets: Ticket[];
  projectColors: Record<string, string | null>;
  dragEnabled: boolean;
  pickedId: string | null;
}>();

const emit = defineEmits<{
  open: [ticket: Ticket];
  keydown: [ticket: Ticket, event: KeyboardEvent];
  focusout: [ticket: Ticket, event: FocusEvent];
  drop: [ticketId: string, status: TicketStatus, index: number];
}>();

const list = ref<HTMLElement | null>(null);

// 列どうしの移動を許すため、全列で同じグループ名を使う。ドロップ先の列は evt.to から読む。
useDraggable(list, {
  group: 'tickets',
  animation: 150,
  get disabled() {
    return !props.dragEnabled;
  },
  onEnd(evt) {
    // 先に DOM を元へ戻す。並びは store の結果で Vue が描き直す
    restoreDragPosition(evt.item, evt.from, evt.oldIndex ?? 0);

    const target = evt.to.dataset.status as TicketStatus | undefined;
    const ticketId = evt.item.dataset.ticketId;
    if (!target || !ticketId) return;

    emit('drop', ticketId, target, evt.newIndex ?? 0);
  },
});
</script>

<template>
  <section :class="$style.column" :aria-label="label">
    <div :class="$style.header">
      <span>{{ label }}</span>
      <span :class="$style.count">{{ tickets.length }}</span>
    </div>
    <div ref="list" :class="$style.list" :data-status="status">
      <TicketCard
        v-for="ticket in tickets"
        :key="ticket.id"
        :ticket="ticket"
        :project-color="projectColors[ticket.projectId] ?? null"
        :picked="ticket.id === pickedId"
        @open="$emit('open', ticket)"
        @keydown="$emit('keydown', ticket, $event)"
        @focusout="$emit('focusout', ticket, $event)"
      />
    </div>
  </section>
</template>

<style module lang="scss">
.column {
  flex: 1 1 0;
  min-width: 14rem;
  padding: 0.75rem;
  border-radius: 0.75rem;
  background: #f3f4f6;
}

.header {
  display: flex;
  justify-content: space-between;
  margin-bottom: 0.75rem;
  color: #374151;
  font-weight: 700;
}

.count {
  color: #6b7280;
  font-weight: 500;
}

.list {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}
</style>
