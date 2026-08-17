<template>
  <span class="status-pill" :class="statusClass">{{ label }}</span>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  status: { type: [Number, String], default: 0 },
  labelMap: { type: Object, default: () => ({ 1: "启用", 0: "停用" }) },
  classMap: { type: Object, default: () => ({ 1: "is-on", 0: "is-off" }) }
});

const label = computed(() => {
  const key = String(props.status);
  return props.labelMap[key] ?? props.status ?? "-";
});

const statusClass = computed(() => {
  const key = String(props.status);
  return props.classMap[key] || "";
});
</script>
