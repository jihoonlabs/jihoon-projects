<script setup lang="ts">
import type { Ticket } from '../../types/ticket';
import { getProjectBorderColor } from '../../utils/projectColor';
import { PRIORITY_LABELS } from '../../utils/ticketLabels';

const props = defineProps<{
  ticket: Ticket;
  projectColor: string | null;
  /** キーボードで掴んでいるカードか */
  picked?: boolean;
}>();

defineEmits<{
  open: [];
  keydown: [event: KeyboardEvent];
  focusout: [event: FocusEvent];
}>();

// 色は #RRGGBB だけを使い、それ以外は中立の見た目にする
const borderColor = computed(() => getProjectBorderColor(props.projectColor));
</script>

<template>
  <article
    tabindex="0"
    :data-ticket-id="ticket.id"
    :class="[$style.card, picked && $style.picked]"
    :style="borderColor ? { '--project-color': borderColor } : undefined"
    @keydown="$emit('keydown', $event)"
    @focusout="$emit('focusout', $event)"
  >
    <p v-if="ticket.issueKey" :class="$style.key">{{ ticket.issueKey }}</p>
    <p :class="$style.title">
      <button type="button" :class="$style.titleButton" @click="$emit('open')">
        {{ ticket.title }}
      </button>
    </p>
    <div :class="$style.meta">
      <span :class="$style.priority">
        優先度: {{ PRIORITY_LABELS[ticket.priority] }}
      </span>
      <span v-if="ticket.assignee" :class="$style.assignee">
        {{ ticket.assignee.name }}
      </span>
      <span v-else :class="$style.assignee">未割り当て</span>
    </div>
  </article>
</template>

<style module lang="scss">
.card {
  padding: 0.75rem;
  border: 1px solid #e5e7eb;
  border-left: 4px solid var(--project-color, #d1d5db);
  border-radius: 0.5rem;
  background: #fff;
  color: #111827;
}

.picked {
  outline: 2px solid #2563eb;
  outline-offset: 2px;
}

.key {
  margin-bottom: 0.25rem;
  color: #6b7280;
  font-size: 0.75rem;
}

.title {
  margin-bottom: 0.5rem;
  font-weight: 600;
  overflow-wrap: anywhere;
}

.titleButton {
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;

  &:focus-visible {
    outline: 2px solid #2563eb;
    outline-offset: 2px;
  }
}

.meta {
  display: flex;
  justify-content: space-between;
  gap: 0.5rem;
  color: #4b5563;
  font-size: 0.75rem;
}
</style>
