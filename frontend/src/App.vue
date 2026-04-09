<template>
  <div class="min-h-screen bg-surface">
    <!-- Nav -->
    <nav class="border-b border-border px-6 py-3 flex items-center justify-between">
      <div class="flex items-center gap-3">
        <span class="text-indigo-400 text-xl">⬡</span>
        <span class="font-semibold text-slate-100 tracking-tight">Fainance Automation</span>
      </div>
      <div class="flex items-center gap-1">
        <RouterLink to="/"             class="nav-link">Upload</RouterLink>
        <RouterLink to="/dashboard"    class="nav-link">Dashboard</RouterLink>
        <RouterLink to="/operator"     class="nav-link">Operator</RouterLink>
        <RouterLink to="/transactions" class="nav-link">Transactions</RouterLink>
      </div>
      <div class="flex items-center gap-2 text-xs text-muted">
        <span class="live-dot w-2 h-2 rounded-full bg-green-400 inline-block"></span>
        Live
      </div>
    </nav>

    <RouterView />
  </div>
</template>

<script setup>
import { onMounted } from "vue";
import { RouterLink, RouterView } from "vue-router";
import { useSocket } from "./composables/useSocket";

onMounted(() => useSocket());
</script>

<style scoped>
.nav-link {
  @apply px-3 py-1.5 rounded-lg text-sm text-slate-400 hover:text-slate-100 hover:bg-border transition-colors;
}
.router-link-active.nav-link {
  @apply text-slate-100 bg-border;
}
</style>
