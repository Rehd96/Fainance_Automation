<template>
  <tr class="border-b border-border hover:bg-slate-800/50 cursor-pointer slide-in transition-colors"
      @click="$emit('select', invoice)">
    <td class="px-4 py-3 font-mono text-xs text-indigo-300">{{ invoice.invoice_id }}</td>
    <td class="px-4 py-3 text-sm">{{ invoice.payload?.supplier_name || "—" }}</td>
    <td class="px-4 py-3 text-sm text-right tabular-nums">
      {{ invoice.payload?.amount ? `${invoice.payload.currency} ${invoice.payload.amount.toLocaleString()}` : "—" }}
    </td>
    <td class="px-4 py-3">
      <span class="badge badge-pending text-[10px]">{{ invoice.actor_type }}</span>
    </td>
    <td class="px-4 py-3">
      <StatusBadge :status="invoice.decision?.status || 'pending'" />
    </td>
    <td class="px-4 py-3 text-xs text-muted text-right tabular-nums">
      {{ invoice.processing_time_ms ? `${invoice.processing_time_ms.toFixed(0)}ms` : "—" }}
    </td>
    <td class="px-4 py-3 text-xs text-muted">
      <span v-if="invoice.ai_processed" class="badge badge-pending">AI</span>
    </td>
  </tr>
</template>

<script setup>
import StatusBadge from "./StatusBadge.vue";
defineProps({ invoice: Object });
defineEmits(["select"]);
</script>
