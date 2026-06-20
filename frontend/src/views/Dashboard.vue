<template>
  <main class="p-6 space-y-6">
    <!-- KPI cards -->
    <section class="grid grid-cols-2 lg:grid-cols-4 gap-4">
      <KpiCard label="STP Rate"        :value="stats.stpRate"        is-percent target=">60%"  :target-min="0.60"
               tip="Straight-Through Processing rate — % of invoices approved automatically without human intervention. Target: above 60%." />
      <KpiCard label="Total Processed" :value="stats.total"
               tip="Total number of invoices processed since the system started (approved + rejected + escalated)." />
      <KpiCard label="Escalation Rate" :value="stats.escalationRate" is-percent target="<15%" :target-max="0.15"
               tip="% of invoices escalated to Finance for manual review (high amount, no match, discrepancy, or low confidence). Target: below 15%." />
      <KpiCard label="Rejected"        :value="stats.rejected"
               tip="Number of invoices automatically rejected due to validation errors (missing fields, invalid VAT, mismatched amounts, etc.)." />
    </section>

    <!-- Charts row -->
    <section class="grid grid-cols-1 lg:grid-cols-3 gap-4">
      <!-- Volume over time -->
      <div class="card lg:col-span-2">
        <p class="text-xs text-muted uppercase tracking-wider mb-4">Invoice Volume (last 60 min)</p>
        <Line :data="volumeData" :options="lineOptions" class="max-h-48" />
      </div>

      <!-- Distribution donut -->
      <div class="card">
        <p class="text-xs text-muted uppercase tracking-wider mb-4">Decision Distribution</p>
        <Doughnut :data="donutData" :options="donutOptions" class="max-h-48 mx-auto" />
        <div class="mt-4 space-y-1">
          <LegendItem color="bg-green-500" :label="`Approved — ${pct(stats.stpRate)}`" />
          <LegendItem color="bg-red-500"   :label="`Rejected — ${pct(stats.rejectionRate)}`" />
          <LegendItem color="bg-amber-500" :label="`Escalated — ${pct(stats.escalationRate)}`" />
        </div>
      </div>
    </section>

    <!-- Recent invoices table -->
    <section class="card">
      <div class="flex items-center justify-between mb-4">
        <p class="text-sm font-medium">Recent Invoices</p>
        <div class="flex items-center gap-3">
          <span class="text-xs text-muted">{{ invoices.list.length }} loaded</span>
          <button
            class="text-xs px-3 py-1 rounded border border-border hover:bg-surface-2 transition disabled:opacity-50"
            :disabled="exporting"
            @click="downloadExport"
          >{{ exporting ? 'Exporting…' : 'Export Backup' }}</button>
        </div>
      </div>
      <div class="overflow-x-auto">
        <table class="w-full text-left">
          <thead>
            <tr class="text-xs text-muted uppercase border-b border-border">
              <th class="px-4 py-2">ID</th>
              <th class="px-4 py-2">Supplier</th>
              <th class="px-4 py-2 text-right">Amount</th>
              <th class="px-4 py-2">Actor</th>
              <th class="px-4 py-2">Status</th>
              <th class="px-4 py-2 text-right">Time</th>
              <th class="px-4 py-2"></th>
            </tr>
          </thead>
          <TransitionGroup tag="tbody" name="row">
            <InvoiceRow
              v-for="inv in invoices.list.slice(0, 30)"
              :key="inv.invoice_id"
              :invoice="inv"
              @select="invoices.select($event)"
            />
          </TransitionGroup>
        </table>
      </div>
    </section>

    <!-- Detail modal -->
    <Teleport to="body">
      <div v-if="invoices.selected"
           class="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4"
           @click.self="invoices.select(null)">
        <div class="card w-full max-w-lg max-h-[80vh] overflow-y-auto space-y-4">
          <div class="flex items-center justify-between">
            <h2 class="font-semibold">{{ invoices.selected.invoice_id }}</h2>
            <Tooltip tip="Close">
              <button class="btn-ghost btn" @click="invoices.select(null)">✕</button>
            </Tooltip>
          </div>
          <StatusBadge :status="invoices.selected.decision?.status" />
          <div class="text-sm space-y-1 text-slate-300">
            <p><span class="text-muted">Supplier:</span> {{ invoices.selected.payload?.supplier_name }}</p>
            <p><span class="text-muted">Amount:</span> {{ invoices.selected.payload?.currency }} {{ invoices.selected.payload?.amount }}</p>
            <p><span class="text-muted">VAT:</span> {{ invoices.selected.payload?.supplier_vat }}</p>
            <p><span class="text-muted">Actor:</span> {{ invoices.selected.actor_type }}</p>
          </div>
          <div v-if="invoices.selected.decision?.feedback" class="bg-surface rounded-lg p-3 text-xs text-slate-400 whitespace-pre-wrap">
            {{ invoices.selected.decision.feedback }}
          </div>
          <PipelineTimeline :invoice="invoices.selected" />
        </div>
      </div>
    </Teleport>
  </main>
</template>

<script setup>
import { computed, reactive, ref, onMounted, watch } from "vue";
import { Line, Doughnut } from "vue-chartjs";
import {
  Chart as ChartJS, LineElement, PointElement, LinearScale, CategoryScale,
  ArcElement, Tooltip as ChartTooltip, Legend, Filler,
} from "chart.js";

import KpiCard          from "../components/KpiCard.vue";
import Tooltip          from "../components/Tooltip.vue";
import InvoiceRow       from "../components/InvoiceRow.vue";
import StatusBadge      from "../components/StatusBadge.vue";
import PipelineTimeline from "../components/PipelineTimeline.vue";
import { useStatsStore }   from "../stores/stats";
import { useInvoiceStore } from "../stores/invoices";

ChartJS.register(LineElement, PointElement, LinearScale, CategoryScale, ArcElement, ChartTooltip, Legend, Filler);

const stats   = useStatsStore();
const invoices = useInvoiceStore();

// ── Volume chart (60 one-minute buckets) ────────────────────────────────────

const buckets = reactive(new Array(60).fill(0));

function nowBucket() {
  return new Date().getMinutes();
}
let lastBucket = nowBucket();

watch(() => invoices.list.length, () => {
  const b = nowBucket();
  if (b !== lastBucket) { buckets.fill(0); lastBucket = b; }
  buckets[b]++;
});

const volumeData = computed(() => ({
  labels:   buckets.map((_, i) => i % 5 === 0 ? `${i}m` : ""),
  datasets: [{
    data:            [...buckets],
    borderColor:     "#6366f1",
    backgroundColor: "rgba(99,102,241,0.15)",
    fill:            true,
    tension:         0.4,
    pointRadius:     0,
  }],
}));

const lineOptions = {
  responsive: true,
  plugins:    { legend: { display: false } },
  scales: {
    x: { grid: { color: "#334155" }, ticks: { color: "#64748b" } },
    y: { grid: { color: "#334155" }, ticks: { color: "#64748b" }, beginAtZero: true },
  },
};

// ── Donut chart ──────────────────────────────────────────────────────────────

const donutData = computed(() => ({
  labels:   ["Approved", "Rejected", "Escalated"],
  datasets: [{
    data:            [stats.approved, stats.rejected, stats.escalated],
    backgroundColor: ["#22c55e", "#ef4444", "#f59e0b"],
    borderWidth:     0,
    hoverOffset:     4,
  }],
}));

const donutOptions = {
  responsive: true,
  cutout:     "70%",
  plugins: {
    legend: { display: false },
    tooltip: { callbacks: { label: (c) => ` ${c.label}: ${c.raw}` } },
  },
};

// ── Helpers ──────────────────────────────────────────────────────────────────

function pct(v) { return `${(v * 100).toFixed(1)}%`; }
</script>

<!-- LegendItem defined inline for simplicity -->
<script>
const LegendItem = {
  props: { color: String, label: String },
  template: `<div class="flex items-center gap-2 text-xs text-slate-400">
    <span :class="color" class="w-2 h-2 rounded-full inline-block flex-shrink-0"></span>
    {{ label }}
  </div>`,
};

const exporting = ref(false);
async function downloadExport() {
  exporting.value = true;
  try {
    const res = await fetch("/api/export");
    if (!res.ok) throw new Error("Export failed: " + res.status);
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `fainance-backup-${new Date().toISOString().slice(0, 10)}.json`;
    a.click();
    URL.revokeObjectURL(url);
  } catch (e) {
    alert(e.message);
  } finally {
    exporting.value = false;
  }
}

export default { components: { LegendItem } };
</script>
