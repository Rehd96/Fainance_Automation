import { defineStore } from "pinia";
import { ref } from "vue";

const MAX = 200;

export const useInvoiceStore = defineStore("invoices", () => {
  const list     = ref([]);   // newest first
  const selected = ref(null); // invoice open in detail panel
  const stages   = ref({});   // invoice_id → latest stage update

  function setAll(invoices) {
    list.value = invoices.slice(0, MAX);
  }

  function prepend(envelope) {
    // Remove existing entry for this id (in case of re-broadcast)
    list.value = list.value.filter((i) => i.invoice_id !== envelope.invoice_id);
    list.value.unshift(envelope);
    if (list.value.length > MAX) list.value.length = MAX;
  }

  function patchStage(update) {
    stages.value[update.invoice_id] = update;
  }

  function select(invoice) {
    selected.value = invoice;
  }

  return { list, selected, stages, setAll, prepend, patchStage, select };
});
