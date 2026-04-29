import { defineStore } from "pinia";
import { ref } from "vue";

const MAX = 200;

export const useInvoiceStore = defineStore("invoices", () => {
  const list     = ref([]);         // newest first
  const selected = ref(null);       // invoice open in detail panel
  const stages   = ref({});         // invoice_id → latest stage update
  const newIds   = ref(new Set());  // IDs that arrived after initial snapshot

  function setAll(invoices) {
    list.value = invoices.slice(0, MAX);
    newIds.value = new Set();
  }

  function prepend(envelope) {
    const isNew = !list.value.some((i) => i.invoice_id === envelope.invoice_id);
    list.value = list.value.filter((i) => i.invoice_id !== envelope.invoice_id);
    list.value.unshift(envelope);
    if (list.value.length > MAX) list.value.length = MAX;
    if (isNew) {
      const next = new Set(newIds.value);
      next.add(envelope.invoice_id);
      newIds.value = next;
      setTimeout(() => {
        const n = new Set(newIds.value);
        n.delete(envelope.invoice_id);
        newIds.value = n;
      }, 30_000);
    }
  }

  function patchStage(update) {
    stages.value[update.invoice_id] = update;
  }

  function select(invoice) {
    selected.value = invoice;
  }

  return { list, selected, stages, newIds, setAll, prepend, patchStage, select };
});
