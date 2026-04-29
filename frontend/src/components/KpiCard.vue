<template>
  <div class="card flex flex-col gap-2 relative group/tip cursor-default">
    <p class="text-xs text-muted uppercase tracking-wider">{{ label }}</p>
    <p class="text-3xl font-bold text-slate-100">{{ displayValue }}</p>
    <p v-if="target" class="text-xs" :class="onTrack ? 'text-green-400' : 'text-amber-400'">
      {{ onTrack ? "✓" : "⚠" }} target {{ target }}
    </p>
    <span v-if="tip"
      class="pointer-events-none absolute bottom-full left-1/2 -translate-x-1/2 mb-2
             w-max max-w-[15rem] rounded-lg bg-slate-800 border border-slate-700
             px-2.5 py-1.5 text-xs text-slate-200 shadow-xl
             opacity-0 group-hover/tip:opacity-100 transition-opacity duration-150
             z-[9999] text-center leading-snug whitespace-normal"
    >{{ tip }}</span>
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  label:      { type: String, required: true },
  value:      { type: Number, default: 0 },
  isPercent:  { type: Boolean, default: false },
  target:     { type: String, default: "" },
  targetMin:  { type: Number, default: null },
  targetMax:  { type: Number, default: null },
  tip:        { type: String, default: "" },
});

const displayValue = computed(() =>
  props.isPercent ? `${(props.value * 100).toFixed(1)}%` : props.value.toLocaleString()
);

const onTrack = computed(() => {
  if (props.targetMin !== null && props.value < props.targetMin) return false;
  if (props.targetMax !== null && props.value > props.targetMax) return false;
  return true;
});
</script>
