<template>
  <div class="px-6 py-8 max-w-5xl mx-auto">

    <div class="flex items-center justify-between mb-6">
      <div>
        <h1 class="text-xl font-semibold text-slate-100">Transaction Ledger</h1>
        <p class="text-sm text-muted mt-0.5">Transactions the matcher uses to approve invoices.</p>
      </div>
      <Tooltip tip="Add a new payment transaction to the ledger. The invoice matcher reads this ledger in real time to find corresponding payments.">
        <button @click="showForm = !showForm"
          class="flex items-center gap-2 px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors">
          <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 4v16m8-8H4"/>
          </svg>
          Add Transaction
        </button>
      </Tooltip>
    </div>

    <!-- ── Add / Edit form ───────────────────────────────────────────────────── -->
    <div v-if="showForm" class="card mb-6 space-y-4">
      <h2 class="text-sm font-medium text-slate-200">{{ editing ? 'Edit Transaction' : 'New Transaction' }}</h2>

      <div class="grid grid-cols-2 gap-3 sm:grid-cols-3">
        <div>
          <label class="field-label">Supplier Name</label>
          <input v-model="form.supplier" class="field-input" placeholder="Roma Cucina" />
        </div>
        <div>
          <label class="field-label">Amount</label>
          <input v-model="form.amount" type="number" step="0.01" class="field-input" placeholder="320.00" />
        </div>
        <div>
          <label class="field-label">Currency</label>
          <select v-model="form.currency" class="field-input">
            <option>EUR</option><option>USD</option><option>GBP</option><option>CHF</option>
          </select>
        </div>
        <div>
          <label class="field-label">Transaction Date</label>
          <input v-model="form.date" type="date" class="field-input" />
        </div>
        <div class="col-span-2">
          <Tooltip tip="An internal payment reference code used to cross-check with the invoice. Optional but improves matching accuracy.">
            <label class="field-label cursor-default border-b border-dotted border-slate-600">Reference (optional)</label>
          </Tooltip>
          <input v-model="form.reference" class="field-input mt-1" placeholder="REF-2024-001" />
        </div>
      </div>

      <div class="flex gap-2 pt-1">
        <Tooltip :tip="editing ? 'Save the edited transaction back to the ledger' : 'Add this transaction to the payment ledger'">
          <button @click="save"
            class="px-4 py-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors">
            {{ editing ? 'Save Changes' : 'Add' }}
          </button>
        </Tooltip>
        <Tooltip tip="Discard changes and close the form">
          <button @click="cancelForm"
            class="px-4 py-2 rounded-xl border border-border hover:bg-border text-slate-300 text-sm transition-colors">
            Cancel
          </button>
        </Tooltip>
        <span v-if="formError" class="text-sm text-red-400 self-center ml-2">{{ formError }}</span>
      </div>
    </div>

    <!-- ── Table ─────────────────────────────────────────────────────────────── -->
    <div class="card overflow-hidden p-0">
      <div v-if="loading" class="py-12 text-center text-muted text-sm">Loading…</div>

      <table v-else class="w-full text-sm">
        <thead>
          <tr class="border-b border-border text-xs text-muted uppercase tracking-widest">
            <th class="text-left px-4 py-3">ID</th>
            <th class="text-left px-4 py-3">Supplier</th>
            <th class="text-right px-4 py-3">Amount</th>
            <th class="text-left px-4 py-3">Currency</th>
            <th class="text-left px-4 py-3">Date</th>
            <th class="text-left px-4 py-3">Reference</th>
            <th class="px-4 py-3"></th>
          </tr>
        </thead>
        <tbody>
          <tr v-if="!transactions.length">
            <td colspan="7" class="px-4 py-8 text-center text-muted">No transactions yet.</td>
          </tr>
          <tr v-for="txn in transactions" :key="txn.id"
            class="border-b border-border last:border-0 hover:bg-white/[0.02] transition-colors">
            <td class="px-4 py-3 font-mono text-xs text-muted">{{ txn.id }}</td>
            <td class="px-4 py-3 text-slate-200">{{ txn.supplier }}</td>
            <td class="px-4 py-3 text-right text-slate-100 font-medium">{{ txn.amount.toFixed(2) }}</td>
            <td class="px-4 py-3 text-muted">{{ txn.currency }}</td>
            <td class="px-4 py-3 text-muted">{{ txn.date }}</td>
            <td class="px-4 py-3 text-muted text-xs">{{ txn.reference || '—' }}</td>
            <td class="px-4 py-3">
              <div class="flex items-center gap-2 justify-end">
                <Tooltip tip="Edit this transaction's details">
                  <button @click="startEdit(txn)"
                    class="text-xs text-indigo-400 hover:text-indigo-300 transition-colors">Edit</button>
                </Tooltip>
                <Tooltip tip="Permanently remove this transaction from the ledger — invoices will no longer match against it">
                  <button @click="remove(txn.id)"
                    class="text-xs text-red-400 hover:text-red-300 transition-colors">Delete</button>
                </Tooltip>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

  </div>
</template>

<script setup>
import { ref, reactive, onMounted } from "vue";
import Tooltip from "../components/Tooltip.vue";

const API          = import.meta.env.VITE_API_URL || "/api";
const transactions = ref([]);
const loading      = ref(true);
const showForm     = ref(false);
const editing      = ref(null);   // txn id being edited
const formError    = ref("");

const form = reactive({ supplier: "", amount: "", currency: "EUR", date: today(), reference: "" });

function today() {
  return new Date().toISOString().slice(0, 10);
}

async function load() {
  loading.value = true;
  try {
    const r = await fetch(`${API}/transactions`);
    transactions.value = await r.json();
  } finally {
    loading.value = false;
  }
}

async function save() {
  formError.value = "";
  if (!form.supplier || !form.amount || !form.date)
    return (formError.value = "Supplier, amount and date are required.");

  const url    = editing.value ? `${API}/transactions/${editing.value}` : `${API}/transactions`;
  const method = editing.value ? "PUT" : "POST";

  const r = await fetch(url, {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...form, amount: Number(form.amount) }),
  });
  if (!r.ok) {
    const b = await r.json().catch(() => ({}));
    return (formError.value = b.error || "Request failed");
  }
  cancelForm();
  load();
}

async function remove(id) {
  if (!confirm(`Delete transaction ${id}?`)) return;
  await fetch(`${API}/transactions/${id}`, { method: "DELETE" });
  load();
}

function startEdit(txn) {
  editing.value  = txn.id;
  form.supplier  = txn.supplier;
  form.amount    = txn.amount;
  form.currency  = txn.currency;
  form.date      = txn.date;
  form.reference = txn.reference || "";
  showForm.value = true;
}

function cancelForm() {
  showForm.value  = false;
  editing.value   = null;
  formError.value = "";
  Object.assign(form, { supplier: "", amount: "", currency: "EUR", date: today(), reference: "" });
}

onMounted(load);
</script>

<style scoped>
.field-label { @apply block text-xs text-muted uppercase tracking-widest mb-1; }
.field-input { @apply w-full bg-black/30 border border-border rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:border-indigo-500 transition-colors; }
</style>
