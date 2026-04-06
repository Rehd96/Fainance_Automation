<template>
  <div class="card flex flex-col gap-2">
    <p class="text-xs text-muted uppercase tracking-wider">{{ label }}</p>
    <p class="text-3xl font-bold text-slate-100">{{ displayValue }}</p>
    <p v-if="target" class="text-xs" :class="onTrack ? 'text-green-400' : 'text-amber-400'">
      {{ onTrack ? "✓" : "⚠" }} target {{ target }}
    </p>
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({
  label:      { type: String, required: true },
  value:      { type: Number, default: 0 },
  isPercent:  { type: Boolean, default: false },
  target:     { type: String, default: "" },
  targetMin:  { type: Number, default: null },  // value should be >= this
  targetMax:  { type: Number, default: null },  // value should be <= this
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
