<template>
  <div class="min-h-[calc(100vh-56px)] flex flex-col items-center justify-center px-4 py-12">

    <!-- ── IDLE ─────────────────────────────────────────────────────────────── -->
    <template v-if="phase === 'idle'">
      <h1 class="text-2xl font-semibold text-slate-100 mb-2">Upload an Invoice</h1>
      <p class="text-muted text-sm mb-8">Take a photo or select an image — we'll extract and process it automatically.</p>

      <div
        class="w-full max-w-lg h-52 rounded-2xl border-2 border-dashed border-border flex flex-col items-center justify-center gap-3 cursor-pointer transition-colors hover:border-indigo-500 hover:bg-indigo-500/5"
        :class="{ 'border-indigo-500 bg-indigo-500/10': dragging }"
        @click="fileInput.click()"
        @dragover.prevent="dragging = true"
        @dragleave="dragging = false"
        @drop.prevent="onDrop"
      >
        <svg class="w-10 h-10 text-slate-500" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
            d="M3 16.5v2.25A2.25 2.25 0 005.25 21h13.5A2.25 2.25 0 0021 18.75V16.5m-13.5-9L12 3m0 0l4.5 4.5M12 3v13.5"/>
        </svg>
        <span class="text-slate-400 text-sm">Drag & drop or <span class="text-indigo-400 font-medium">browse</span></span>
        <span class="text-xs text-muted">JPG, PNG, WEBP · max 10 MB</span>
      </div>

      <input ref="fileInput"   type="file" accept="image/*"                       class="hidden" @change="onFileSelect" />
      <input ref="cameraInput" type="file" accept="image/*" capture="environment" class="hidden" @change="onFileSelect" />

      <button
        class="mt-5 flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors"
        @click="cameraInput.click()"
      >
        <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
            d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z"/>
          <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z"/>
        </svg>
        Take Photo
      </button>
    </template>

    <!-- ── PREVIEW ───────────────────────────────────────────────────────────── -->
    <template v-else-if="phase === 'preview'">
      <h2 class="text-xl font-semibold text-slate-100 mb-6">Review your invoice</h2>
      <div class="rounded-2xl overflow-hidden border border-border shadow-xl mb-6 max-w-sm w-full">
        <img :src="previewUrl" alt="Invoice preview" class="w-full object-contain max-h-96 bg-black" />
      </div>
      <div class="flex gap-3">
        <button class="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors" @click="extractFields">
          Extract Fields
        </button>
        <button class="px-5 py-2.5 rounded-xl border border-border hover:bg-border text-slate-300 text-sm transition-colors" @click="reset">
          Choose Different
        </button>
      </div>
    </template>

    <!-- ── UPLOADING / EXTRACTING ─────────────────────────────────────────────── -->
    <template v-else-if="phase === 'uploading'">
      <div class="flex flex-col items-center gap-4">
        <svg class="w-10 h-10 text-indigo-400 animate-spin" fill="none" viewBox="0 0 24 24">
          <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/>
          <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z"/>
        </svg>
        <p class="text-slate-300 text-sm">Extracting fields from invoice…</p>
      </div>
    </template>

    <!-- ── EDITING: form with pre-filled fields ───────────────────────────────── -->
    <template v-else-if="phase === 'editing'">
      <div class="w-full max-w-2xl">
        <h2 class="text-xl font-semibold text-slate-100 mb-1">Review &amp; Edit Fields</h2>
        <p class="text-muted text-sm mb-6">Check the extracted values and correct any errors before submitting.</p>

        <div class="flex gap-6">
          <!-- Thumbnail -->
          <div class="flex-shrink-0">
            <img :src="previewUrl" alt="Invoice" class="w-32 rounded-xl border border-border object-contain bg-black" />
          </div>

          <!-- Form -->
          <div class="flex-1 grid grid-cols-2 gap-3">

            <div class="col-span-2 grid grid-cols-2 gap-3">
              <div>
                <label class="field-label">Invoice Number</label>
                <input v-model="fields.invoice_number" class="field-input" placeholder="INV-2024-001" />
              </div>
              <div>
                <label class="field-label">Supplier Name</label>
                <input v-model="fields.supplier_name" class="field-input" placeholder="Acme SRL" />
              </div>
            </div>

            <div>
              <label class="field-label">Supplier VAT</label>
              <input v-model="fields.supplier_vat" class="field-input" placeholder="IT12345678901" />
            </div>
            <div>
              <label class="field-label">Bank Account (IBAN)</label>
              <input v-model="fields.bank_account" class="field-input" placeholder="IT60X..." />
            </div>

            <div>
              <label class="field-label">Invoice Date</label>
              <input v-model="fields.invoice_date" type="date" class="field-input" />
            </div>
            <div>
              <label class="field-label">Due Date</label>
              <input v-model="fields.due_date" type="date" class="field-input" />
            </div>

            <div>
              <label class="field-label">Amount</label>
              <input v-model="fields.amount" type="number" step="0.01" class="field-input" placeholder="1250.00" />
            </div>
            <div>
              <label class="field-label">Currency</label>
              <select v-model="fields.currency" class="field-input">
                <option>EUR</option>
                <option>USD</option>
                <option>GBP</option>
                <option>CHF</option>
              </select>
            </div>

            <div class="col-span-2">
              <label class="field-label">Payment Terms</label>
              <input v-model="fields.payment_terms" class="field-input" placeholder="Net 30" />
            </div>

          </div>
        </div>

        <!-- Actions -->
        <div class="flex gap-3 mt-6">
          <button
            class="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors"
            @click="confirm"
          >
            Submit Invoice
          </button>
          <button
            class="px-5 py-2.5 rounded-xl border border-border hover:bg-border text-slate-300 text-sm transition-colors"
            @click="reset"
          >
            Cancel
          </button>
        </div>
      </div>
    </template>

    <!-- ── SUBMITTING ─────────────────────────────────────────────────────────── -->
    <template v-else-if="phase === 'submitting'">
      <div class="flex flex-col items-center gap-4">
        <svg class="w-10 h-10 text-indigo-400 animate-spin" fill="none" viewBox="0 0 24 24">
          <circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"/>
          <path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8z"/>
        </svg>
        <p class="text-slate-300 text-sm">Submitting invoice for processing…</p>
      </div>
    </template>

    <!-- ── DONE ───────────────────────────────────────────────────────────────── -->
    <template v-else-if="phase === 'done'">
      <div class="w-full max-w-md card space-y-5">
        <div class="flex items-center gap-3">
          <span class="w-8 h-8 rounded-full bg-green-500/20 flex items-center justify-center">
            <svg class="w-4 h-4 text-green-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"/>
            </svg>
          </span>
          <div>
            <p class="text-slate-100 font-medium">Invoice submitted</p>
            <p class="text-xs text-muted font-mono">{{ result.invoice_id }}</p>
          </div>
        </div>
        <div class="flex gap-3">
          <RouterLink to="/operator" class="flex-1 text-center px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors">
            Track in Operator Workbench
          </RouterLink>
          <button class="px-4 py-2.5 rounded-xl border border-border hover:bg-border text-slate-300 text-sm transition-colors" @click="reset">
            Upload Another
          </button>
        </div>
      </div>
    </template>

    <!-- ── ERROR ──────────────────────────────────────────────────────────────── -->
    <template v-else-if="phase === 'error'">
      <div class="w-full max-w-sm card text-center space-y-4">
        <p class="text-red-400 font-medium">Something went wrong</p>
        <p class="text-sm text-muted">{{ errorMsg }}</p>
        <button class="px-5 py-2.5 rounded-xl border border-border hover:bg-border text-slate-300 text-sm transition-colors" @click="reset">
          Try again
        </button>
      </div>
    </template>

  </div>
</template>

<script setup>
import { ref, reactive } from "vue";
import { RouterLink } from "vue-router";

const phase        = ref("idle");
const previewUrl   = ref(null);
const selectedFile = ref(null);
const dragging     = ref(false);
const fileInput    = ref(null);
const cameraInput  = ref(null);
const result       = ref(null);
const errorMsg     = ref("");

// Extracted invoice data
const invoiceId    = ref(null);
const rawText      = ref("");
const imageFilename = ref("");
const fields = reactive({
  invoice_number: "",
  supplier_name:  "",
  supplier_vat:   "",
  invoice_date:   "",
  due_date:       "",
  amount:         "",
  currency:       "EUR",
  bank_account:   "",
  payment_terms:  "",
});

const API = import.meta.env.VITE_API_URL || "/api";

function onFileSelect(e) {
  const file = e.target.files?.[0];
  if (file) loadPreview(file);
}

function onDrop(e) {
  dragging.value = false;
  const file = e.dataTransfer.files?.[0];
  if (file && file.type.startsWith("image/")) loadPreview(file);
}

function loadPreview(file) {
  selectedFile.value = file;
  previewUrl.value   = URL.createObjectURL(file);
  phase.value        = "preview";
}

async function extractFields() {
  phase.value = "uploading";
  const form  = new FormData();
  form.append("image", selectedFile.value);

  try {
    const resp = await fetch(`${API}/upload`, { method: "POST", body: form });
    if (!resp.ok) {
      const body = await resp.json().catch(() => ({}));
      throw new Error(body.error || `HTTP ${resp.status}`);
    }
    const data = await resp.json();

    invoiceId.value     = data.invoice_id;
    rawText.value       = data.raw_text;
    imageFilename.value = data.image_url?.split("/").pop() || "";

    Object.assign(fields, {
      invoice_number: data.fields.invoice_number ?? "",
      supplier_name:  data.fields.supplier_name  ?? "",
      supplier_vat:   data.fields.supplier_vat   ?? "",
      invoice_date:   data.fields.invoice_date   ?? "",
      due_date:       data.fields.due_date        ?? "",
      amount:         data.fields.amount          ?? "",
      currency:       data.fields.currency        || "EUR",
      bank_account:   data.fields.bank_account   ?? "",
      payment_terms:  data.fields.payment_terms  ?? "",
    });

    phase.value = "editing";

  } catch (err) {
    errorMsg.value = err.message;
    phase.value    = "error";
  }
}

async function confirm() {
  phase.value = "submitting";
  try {
    const resp = await fetch(`${API}/upload/confirm`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        invoice_id:     invoiceId.value,
        raw_text:       rawText.value,
        image_filename: imageFilename.value,
        fields,
      }),
    });
    if (!resp.ok) {
      const body = await resp.json().catch(() => ({}));
      throw new Error(body.error || `HTTP ${resp.status}`);
    }
    result.value = await resp.json();
    phase.value  = "done";
  } catch (err) {
    errorMsg.value = err.message;
    phase.value    = "error";
  }
}

function reset() {
  phase.value        = "idle";
  previewUrl.value   = null;
  selectedFile.value = null;
  invoiceId.value    = null;
  rawText.value      = "";
  result.value       = null;
  errorMsg.value     = "";
  Object.assign(fields, { invoice_number: "", supplier_name: "", supplier_vat: "", invoice_date: "", due_date: "", amount: "", currency: "EUR", bank_account: "", payment_terms: "" });
  if (fileInput.value)   fileInput.value.value   = "";
  if (cameraInput.value) cameraInput.value.value = "";
}
</script>

<style scoped>
.field-label {
  @apply block text-xs text-muted uppercase tracking-widest mb-1;
}
.field-input {
  @apply w-full bg-black/30 border border-border rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:border-indigo-500 transition-colors;
}
</style>
