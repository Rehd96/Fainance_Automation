<template>
  <div class="space-y-2">
    <div v-for="step in steps" :key="step.stage"
         class="flex items-center gap-3 text-sm">
      <span :class="step.done ? 'text-green-400' : 'text-border'" class="text-lg">
        {{ step.done ? "✓" : "○" }}
      </span>
      <span :class="step.done ? 'text-slate-200' : 'text-muted'">{{ step.label }}</span>
      <span v-if="step.ts" class="ml-auto text-xs text-muted tabular-nums">
        {{ formatTime(step.ts) }}
      </span>
    </div>
  </div>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({ invoice: Object });

const STAGE_ORDER = ["raw", "parsed", "ai_enriched", "validated", "matched", "decided"];
const STAGE_LABEL = {
  raw:         "Received",
  parsed:      "Parsed",
  ai_enriched: "AI Enriched",
  validated:   "Validated",
  matched:     "Transaction matched",
  decided:     "Decision made",
};

const currentStageIndex = computed(() => {
  const stage = props.invoice?.stage || "raw";
  return STAGE_ORDER.indexOf(stage);
});

const steps = computed(() =>
  STAGE_ORDER.map((s, i) => ({
    stage: s,
    label: STAGE_LABEL[s],
    done:  i <= currentStageIndex.value,
    ts:    i === currentStageIndex.value ? props.invoice?.processed_at : null,
  }))
);

function formatTime(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString("en-GB", { hour12: false });
}
</script>
