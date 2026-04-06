<template>
  <div class="flex h-[calc(100vh-53px)] overflow-hidden">

    <!-- ── LEFT: Invoice queue ────────────────────────────────────── -->
    <aside class="w-80 flex-shrink-0 border-r border-border flex flex-col">
      <!-- Filters -->
      <div class="p-3 border-b border-border space-y-2">
        <input v-model="search"
               placeholder="Search supplier / ID…"
               class="w-full bg-surface border border-border rounded-lg px-3 py-1.5 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-500 text-slate-100 placeholder-muted" />
        <div class="flex gap-1 flex-wrap">
          <button v-for="f in STATUS_FILTERS" :key="f.value"
                  @click="filter = f.value"
                  :class="filter === f.value ? 'bg-indigo-600 text-white' : 'btn-ghost'"
                  class="btn text-xs">{{ f.label }}</button>
        </div>
      </div>

      <!-- List -->
      <div class="flex-1 overflow-y-auto divide-y divide-border">
        <TransitionGroup name="row">
          <div v-for="inv in filteredList" :key="inv.invoice_id"
               @click="invoices.select(inv)"
               :class="['p-3 cursor-pointer hover:bg-slate-800/50 transition-colors slide-in',
                        invoices.selected?.invoice_id === inv.invoice_id ? 'bg-slate-800' : '']">
            <div class="flex items-center justify-between mb-1">
              <span class="font-mono text-xs text-indigo-300">{{ inv.invoice_id }}</span>
              <StatusBadge :status="inv.decision?.status || 'pending'" />
            </div>
            <p class="text-sm truncate text-slate-300">{{ inv.payload?.supplier_name || "Unextracted" }}</p>
            <div class="flex items-center justify-between mt-1">
              <span class="text-xs text-muted">{{ inv.actor_type }}</span>
              <span v-if="inv.ai_processed" class="badge badge-pending text-[10px]">AI</span>
              <span class="text-xs text-muted tabular-nums">
                {{ inv.payload?.amount ? `${inv.payload.currency} ${inv.payload.amount.toLocaleString()}` : "—" }}
              </span>
            </div>
          </div>
        </TransitionGroup>
        <p v-if="filteredList.length === 0" class="p-6 text-center text-muted text-sm">
          No invoices yet
        </p>
      </div>
    </aside>

    <!-- ── RIGHT: Detail panel ────────────────────────────────────── -->
    <main class="flex-1 overflow-y-auto p-6">
      <div v-if="!invoices.selected" class="h-full flex items-center justify-center text-muted text-sm">
        Select an invoice to inspect
      </div>

      <div v-else class="space-y-5 max-w-2xl">
        <!-- Header -->
        <div class="flex items-start justify-between">
          <div>
            <h1 class="text-xl font-semibold text-slate-100">{{ inv.invoice_id }}</h1>
            <p class="text-muted text-sm">{{ inv.actor_type }} · {{ inv.ai_processed ? "AI processed" : "Auto parsed" }}</p>
          </div>
          <StatusBadge :status="inv.decision?.status || 'pending'" />
        </div>

        <!-- Pipeline stages -->
        <div class="card">
          <p class="text-xs text-muted uppercase tracking-wider mb-3">Pipeline</p>
          <PipelineTimeline :invoice="inv" />
        </div>

        <!-- Invoice data -->
        <div class="card" v-if="inv.payload">
          <p class="text-xs text-muted uppercase tracking-wider mb-3">Invoice Data</p>
          <dl class="grid grid-cols-2 gap-x-6 gap-y-2 text-sm">
            <div><dt class="text-muted">Supplier</dt>      <dd>{{ inv.payload.supplier_name || "—" }}</dd></div>
            <div><dt class="text-muted">VAT</dt>           <dd class="font-mono text-xs">{{ inv.payload.supplier_vat || "—" }}</dd></div>
            <div><dt class="text-muted">Invoice #</dt>     <dd class="font-mono text-xs">{{ inv.payload.invoice_number || "—" }}</dd></div>
            <div><dt class="text-muted">Date</dt>          <dd>{{ inv.payload.invoice_date || "—" }}</dd></div>
            <div><dt class="text-muted">Due</dt>           <dd>{{ inv.payload.due_date || "—" }}</dd></div>
            <div><dt class="text-muted">Amount</dt>        <dd class="font-semibold">{{ inv.payload.currency }} {{ inv.payload.amount?.toLocaleString() }}</dd></div>
          </dl>

          <!-- Line items -->
          <div v-if="inv.payload.line_items?.length" class="mt-4">
            <p class="text-xs text-muted mb-2">Line items</p>
            <div v-for="(li, i) in inv.payload.line_items" :key="i"
                 class="flex justify-between text-xs text-slate-400 py-1 border-b border-border last:border-0">
              <span>{{ li.description }}</span>
              <span class="tabular-nums">{{ li.total?.toLocaleString() }}</span>
            </div>
          </div>
        </div>

        <!-- Validation -->
        <div class="card" v-if="inv.validation">
          <p class="text-xs text-muted uppercase tracking-wider mb-3">Validation</p>
          <div v-if="inv.validation.errors.length" class="space-y-1 mb-2">
            <p v-for="e in inv.validation.errors" :key="e" class="text-xs text-red-400">✗ {{ e }}</p>
          </div>
          <div v-if="inv.validation.warnings.length" class="space-y-1 mb-2">
            <p v-for="w in inv.validation.warnings" :key="w" class="text-xs text-amber-400">⚠ {{ w }}</p>
          </div>
          <p v-if="!inv.validation.errors.length && !inv.validation.warnings.length" class="text-xs text-green-400">
            ✓ All checks passed
          </p>
        </div>

        <!-- Transaction match -->
        <div class="card" v-if="inv.match">
          <p class="text-xs text-muted uppercase tracking-wider mb-3">Transaction Match</p>
          <div v-if="inv.match.matched" class="text-sm space-y-1">
            <p><span class="text-muted">Transaction ID:</span> <span class="font-mono text-xs text-indigo-300">{{ inv.match.transaction_id }}</span></p>
            <p><span class="text-muted">Matched amount:</span> {{ inv.match.transaction_amount }}</p>
            <p><span class="text-muted">Discrepancy:</span>
               <span :class="inv.match.discrepancy > 50 ? 'text-red-400' : 'text-green-400'">
                 {{ inv.match.discrepancy ?? 0 }}
               </span>
            </p>
            <p><span class="text-muted">Confidence:</span>
               <span :class="inv.match.confidence >= 0.75 ? 'text-green-400' : 'text-amber-400'">
                 {{ (inv.match.confidence * 100).toFixed(0) }}%
               </span>
            </p>
          </div>
          <p v-else class="text-sm text-red-400">No matching transaction found.</p>
        </div>

        <!-- Feedback / escalation reason -->
        <div class="card" v-if="inv.decision?.feedback">
          <p class="text-xs text-muted uppercase tracking-wider mb-2">Feedback to actor</p>
          <pre class="text-xs text-slate-400 whitespace-pre-wrap">{{ inv.decision.feedback }}</pre>
        </div>

        <!-- Manual override actions (Operator only) -->
        <div class="flex gap-2" v-if="inv.decision?.status === 'escalated'">
          <button class="btn btn-green">✓ Approve</button>
          <button class="btn btn-red">✗ Reject</button>
          <button class="btn btn-amber">↑ Re-escalate</button>
        </div>
      </div>
    </main>
  </div>
</template>

<script setup>
import { computed, ref } from "vue";
import StatusBadge      from "../components/StatusBadge.vue";
import PipelineTimeline from "../components/PipelineTimeline.vue";
import { useInvoiceStore } from "../stores/invoices";

const invoices = useInvoiceStore();

const search = ref("");
const filter = ref("all");

const STATUS_FILTERS = [
  { value: "all",       label: "All"       },
  { value: "approved",  label: "Approved"  },
  { value: "rejected",  label: "Rejected"  },
  { value: "escalated", label: "Escalated" },
];

const filteredList = computed(() => {
  let list = invoices.list;
  if (filter.value !== "all")
    list = list.filter((i) => i.decision?.status === filter.value);
  if (search.value.trim()) {
    const q = search.value.toLowerCase();
    list = list.filter(
      (i) => i.invoice_id.toLowerCase().includes(q)
          || (i.payload?.supplier_name || "").toLowerCase().includes(q)
    );
  }
  return list;
});

const inv = computed(() => invoices.selected);
</script>
