<template>
  <span :class="cls" class="badge">{{ icon }} {{ label }}</span>
</template>

<script setup>
import { computed } from "vue";

const props = defineProps({ status: { type: String, default: "pending" } });

const MAP = {
  approved:  { cls: "badge-approved",  icon: "✓", label: "Approved"  },
  rejected:  { cls: "badge-rejected",  icon: "✗", label: "Rejected"  },
  escalated: { cls: "badge-escalated", icon: "↑", label: "Escalated" },
  pending:   { cls: "badge-pending",   icon: "⟳", label: "Pending"   },
};

const entry = computed(() => MAP[props.status] || MAP.pending);
const cls   = computed(() => entry.value.cls);
const icon  = computed(() => entry.value.icon);
const label = computed(() => entry.value.label);
</script>
