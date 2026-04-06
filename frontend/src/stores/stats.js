import { defineStore } from "pinia";
import { ref, computed } from "vue";

export const useStatsStore = defineStore("stats", () => {
  const total     = ref(0);
  const approved  = ref(0);
  const rejected  = ref(0);
  const escalated = ref(0);

  const stpRate        = computed(() => total.value ? approved.value  / total.value : 0);
  const rejectionRate  = computed(() => total.value ? rejected.value  / total.value : 0);
  const escalationRate = computed(() => total.value ? escalated.value / total.value : 0);

  function set(s) {
    total.value     = s.total     ?? 0;
    approved.value  = s.approved  ?? 0;
    rejected.value  = s.rejected  ?? 0;
    escalated.value = s.escalated ?? 0;
  }

  function bump(status) {
    total.value++;
    if (status === "approved")  approved.value++;
    if (status === "rejected")  rejected.value++;
    if (status === "escalated") escalated.value++;
  }

  return { total, approved, rejected, escalated, stpRate, rejectionRate, escalationRate, set, bump };
});
