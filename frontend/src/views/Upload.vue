<template>
  <div class="min-h-[calc(100vh-56px)] flex flex-col items-center justify-center px-4 py-12">

    <!-- ── IDLE ─────────────────────────────────────────────────────────────── -->
    <template v-if="phase === 'idle'">
      <h1 class="text-2xl font-semibold text-slate-100 mb-2">Upload an Invoice</h1>
      <p class="text-muted text-sm mb-1">Upload an invoice image or PDF and Claude AI will extract all the key fields for you to review.</p>
      <p class="text-muted text-sm mb-6">Once you confirm the extracted data, the invoice is submitted into the processing pipeline — it will be validated, matched against the payment ledger, and routed to <span class="text-green-400 font-medium">Approved</span>, <span class="text-red-400 font-medium">Rejected</span>, or <span class="text-yellow-400 font-medium">Escalated</span>. Results appear live on the Dashboard.</p>

      <div
        class="w-full max-w-lg h-52 rounded-2xl border-2 border-dashed border-border flex flex-col items-center justify-center gap-3 cursor-pointer transition-colors hover:border-indigo-500 hover:bg-indigo-500/5"
        :class="{ 'border-indigo-500 bg-indigo-500/10': dragging }"
        title="Click to browse files, or drag and drop an invoice image or PDF here"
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
        <span class="text-xs text-muted">JPG, PNG, WEBP, GIF, BMP, TIFF, PDF · max 10 MB</span>
      </div>

      <input ref="fileInput"   type="file" accept="image/*,application/pdf"                       class="hidden" @change="onFileSelect" />
      <input ref="cameraInput" type="file" accept="image/*"                    capture="environment" class="hidden" @change="onFileSelect" />

      <div class="mt-5">
        <Tooltip tip="Open your device camera to photograph an invoice directly">
          <button
            class="flex items-center gap-2 px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors"
            @click="cameraInput.click()"
          >
            <svg class="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                d="M3 9a2 2 0 012-2h.93a2 2 0 001.664-.89l.812-1.22A2 2 0 0110.07 4h3.86a2 2 0 011.664.89l.812 1.22A2 2 0 0018.07 7H19a2 2 0 012 2v9a2 2 0 01-2 2H5a2 2 0 01-2-2V9z"/>
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 13a3 3 0 11-6 0 3 3 0 016 0z"/>
            </svg>
            Take Photo
          </button>
        </Tooltip>
      </div>
    </template>

    <!-- ── PREVIEW ───────────────────────────────────────────────────────────── -->
    <template v-else-if="phase === 'preview'">
      <h2 class="text-xl font-semibold text-slate-100 mb-6">Review your invoice</h2>
      <div class="rounded-2xl overflow-hidden border border-border shadow-xl mb-6 max-w-sm w-full">
        <img v-if="!isPdf" :src="previewUrl" alt="Invoice preview" class="w-full object-contain max-h-96 bg-black" />
        <div v-else class="flex flex-col items-center justify-center gap-3 py-12 bg-black/30">
          <svg class="w-14 h-14 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
              d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z"/>
          </svg>
          <span class="text-slate-300 text-sm font-medium max-w-xs truncate px-4">{{ selectedFile?.name }}</span>
        </div>
      </div>
      <div class="flex gap-3">
        <Tooltip tip="Send the file to Claude AI for OCR — fields will be extracted and pre-filled for your review">
          <button class="px-5 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors" @click="extractFields">
            Extract Fields
          </button>
        </Tooltip>
        <Tooltip tip="Go back and select a different file">
          <button class="px-5 py-2.5 rounded-xl border border-border hover:bg-border text-slate-300 text-sm transition-colors" @click="reset">
            Choose Different
          </button>
        </Tooltip>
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

        <!-- ── Context check banner ───────────────────────────────────────────── -->
        <div v-if="context" class="mb-5 rounded-xl border px-4 py-3 text-sm"
             :class="context.is_invoice ? 'border-emerald-500/40 bg-emerald-500/5' : 'border-amber-500/50 bg-amber-500/10'">
          <div class="flex items-start gap-3">
            <svg class="w-5 h-5 flex-shrink-0 mt-0.5"
                 :class="context.is_invoice ? 'text-emerald-400' : 'text-amber-400'"
                 fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path v-if="context.is_invoice" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                    d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"/>
              <path v-else stroke-linecap="round" stroke-linejoin="round" stroke-width="2"
                    d="M12 9v2m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z"/>
            </svg>
            <div class="flex-1">
              <p :class="context.is_invoice ? 'text-emerald-200' : 'text-amber-200'" class="font-medium">
                Detected: <span class="capitalize">{{ context.document_type }}</span>
                <span v-if="!context.is_invoice" class="ml-2 text-amber-300">— this may not be an invoice</span>
              </p>
              <p class="text-slate-400 text-xs mt-1">{{ context.summary }}</p>
              <div class="flex flex-wrap gap-x-4 gap-y-1 mt-2 text-xs text-muted font-mono">
                <span>{{ context.page_count }} {{ context.page_count === 1 ? 'page' : 'pages' }}</span>
                <span>{{ context.file_size_human }}</span>
                <span>{{ context.mime_type }}</span>
                <Tooltip tip="How many of the 9 key invoice fields were successfully extracted">
                  <span class="cursor-default border-b border-dotted border-slate-600">{{ context.fields_filled }}/9 fields</span>
                </Tooltip>
                <Tooltip tip="Time taken by the AI to process this document">
                  <span class="cursor-default border-b border-dotted border-slate-600">{{ context.processing_ms }} ms</span>
                </Tooltip>
              </div>
            </div>
          </div>
        </div>

        <div class="flex gap-6">
          <!-- Thumbnail -->
          <div class="flex-shrink-0">
            <img v-if="!isPdf" :src="previewUrl" alt="Invoice" class="w-32 rounded-xl border border-border object-contain bg-black" />
            <div v-else class="w-32 h-40 rounded-xl border border-border bg-black/40 flex items-center justify-center">
              <svg class="w-10 h-10 text-red-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path stroke-linecap="round" stroke-linejoin="round" stroke-width="1.5"
                  d="M19.5 14.25v-2.625a3.375 3.375 0 00-3.375-3.375h-1.5A1.125 1.125 0 0113.5 7.125v-1.5a3.375 3.375 0 00-3.375-3.375H8.25m0 12.75h7.5m-7.5 3H12M10.5 2.25H5.625c-.621 0-1.125.504-1.125 1.125v17.25c0 .621.504 1.125 1.125 1.125h12.75c.621 0 1.125-.504 1.125-1.125V11.25a9 9 0 00-9-9z"/>
              </svg>
            </div>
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
          <Tooltip tip="Confirm the extracted fields and send the invoice into the Kafka processing pipeline">
            <button
              class="px-6 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors"
              @click="confirm"
            >
              Submit Invoice
            </button>
          </Tooltip>
          <Tooltip tip="Discard this invoice and start over">
            <button
              class="px-5 py-2.5 rounded-xl border border-border hover:bg-border text-slate-300 text-sm transition-colors"
              @click="reset"
            >
              Cancel
            </button>
          </Tooltip>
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
          <Tooltip tip="Go to the Operator view to watch this invoice move through validation, matching and routing in real time">
            <RouterLink to="/operator" class="px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors">
              Track in Operator Workbench
            </RouterLink>
          </Tooltip>
          <Tooltip tip="Upload and process another invoice">
            <button class="px-4 py-2.5 rounded-xl border border-border hover:bg-border text-slate-300 text-sm transition-colors" @click="reset">
              Upload Another
            </button>
          </Tooltip>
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
import Tooltip from "../components/Tooltip.vue";

const phase        = ref("idle");
const previewUrl   = ref(null);
const selectedFile = ref(null);
const isPdf        = ref(false);
const dragging     = ref(false);
const fileInput    = ref(null);
const cameraInput  = ref(null);
const result       = ref(null);
const errorMsg     = ref("");

// Extracted invoice data
const invoiceId    = ref(null);
const rawText      = ref("");
const imageFilename = ref("");
const context      = ref(null);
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
  if (file && (file.type.startsWith("image/") || file.type === "application/pdf")) loadPreview(file);
}

function loadPreview(file) {
  selectedFile.value = file;
  isPdf.value        = file.type === "application/pdf";
  previewUrl.value   = isPdf.value ? null : URL.createObjectURL(file);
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
    context.value       = data.context || null;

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
  isPdf.value        = false;
  invoiceId.value    = null;
  rawText.value      = "";
  context.value      = null;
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
