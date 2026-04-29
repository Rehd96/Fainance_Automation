<template>
  <span class="relative inline-flex group/tip">
    <slot />
    <span
      class="pointer-events-none absolute bottom-full left-1/2 -translate-x-1/2 mb-2
             w-max max-w-[13rem] rounded-lg bg-slate-800 border border-slate-700
             px-2.5 py-1.5 text-xs text-slate-200 shadow-xl
             opacity-0 group-hover/tip:opacity-100 transition-opacity duration-150
             z-[9999] text-center leading-snug whitespace-normal"
    >{{ tip }}</span>
  </span>
</template>

<script setup>
defineProps({ tip: { type: String, required: true } });
</script>
