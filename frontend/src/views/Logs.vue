<template>
  <div class="min-h-[calc(100vh-56px)] px-4 py-8">

    <!-- ── LOGIN ─────────────────────────────────────────────────────────────── -->
    <template v-if="!token">
      <div class="max-w-sm mx-auto mt-20 card space-y-4">
        <h2 class="text-lg font-semibold text-slate-100">Logs viewer</h2>
        <p class="text-muted text-sm">Enter the password to view system logs.</p>
        <form @submit.prevent="login" class="space-y-3">
          <input
            v-model="password"
            type="password"
            autocomplete="current-password"
            class="field-input"
            placeholder="Password"
            required
          />
          <button class="w-full px-4 py-2.5 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors"
                  :disabled="busy">
            {{ busy ? "Checking…" : "Sign in" }}
          </button>
          <p v-if="loginError" class="text-red-400 text-xs">{{ loginError }}</p>
        </form>
      </div>
    </template>

    <!-- ── LOGS TABLE ────────────────────────────────────────────────────────── -->
    <template v-else>
      <div class="max-w-7xl mx-auto">
        <div class="flex items-center justify-between mb-4">
          <h2 class="text-xl font-semibold text-slate-100">System Logs</h2>
          <Tooltip tip="Clear your session token and return to the login screen">
            <button class="text-sm text-muted hover:text-slate-300" @click="logout">Sign out</button>
          </Tooltip>
        </div>

        <!-- Filters -->
        <div class="grid grid-cols-2 md:grid-cols-5 gap-3 mb-4">
          <Tooltip tip="Filter by severity: debug (verbose), info (normal), warn (non-critical issues), error (failures)">
            <select v-model="filters.level" @change="reload" class="field-input w-full">
              <option value="">All levels</option>
              <option value="debug">debug</option>
              <option value="info">info</option>
              <option value="warn">warn</option>
              <option value="error">error</option>
            </select>
          </Tooltip>
          <Tooltip tip="Filter by the system component that generated the log entry">
            <select v-model="filters.source" @change="reload" class="field-input w-full">
              <option value="">All sources</option>
              <option value="upload">upload</option>
              <option value="pipeline">pipeline</option>
              <option value="transactions">transactions</option>
              <option value="auth">auth</option>
              <option value="ws">ws</option>
              <option value="consumer">consumer</option>
              <option value="system">system</option>
            </select>
          </Tooltip>
          <Tooltip tip="Filter by event name prefix — e.g. type 'invoice' to see all invoice-related events. Press Enter to apply.">
            <input v-model="filters.event" @keyup.enter="reload" class="field-input w-full" placeholder="Event prefix…" />
          </Tooltip>
          <Tooltip tip="Full-text search across the message text and JSON metadata. Press Enter to apply.">
            <input v-model="filters.q" @keyup.enter="reload" class="field-input w-full col-span-2" placeholder="Search message / metadata…" />
          </Tooltip>
        </div>

        <!-- Stats -->
        <div class="text-xs text-muted mb-2 flex items-center gap-3">
          <span>{{ total.toLocaleString() }} matching log{{ total === 1 ? "" : "s" }}</span>
          <Tooltip tip="Reload the log list from the server now">
            <button class="text-indigo-400 hover:text-indigo-300" @click="reload">Refresh</button>
          </Tooltip>
          <Tooltip tip="Automatically reload logs every 5 seconds — useful for monitoring live activity">
            <label class="flex items-center gap-1.5 cursor-pointer">
              <input v-model="autoRefresh" type="checkbox" class="accent-indigo-500" /> Auto-refresh (5s)
            </label>
          </Tooltip>
        </div>

        <!-- Table -->
        <div class="rounded-xl border border-border overflow-hidden">
          <table class="w-full text-sm">
            <thead class="bg-black/40 text-xs text-muted uppercase tracking-wider">
              <tr>
                <th class="text-left px-3 py-2 w-44">Timestamp</th>
                <th class="text-left px-3 py-2 w-20">Level</th>
                <th class="text-left px-3 py-2 w-28">Source</th>
                <th class="text-left px-3 py-2 w-40">Event</th>
                <Tooltip tip="Click any row to expand its full metadata JSON">
                  <th class="text-left px-3 py-2 cursor-default">Message ↕</th>
                </Tooltip>
              </tr>
            </thead>
            <tbody>
              <template v-for="row in rows" :key="row.id">
                <tr class="border-t border-border hover:bg-white/5 cursor-pointer"
                    @click="toggle(row.id)">
                  <td class="px-3 py-1.5 text-xs text-muted font-mono">{{ formatTs(row.timestamp) }}</td>
                  <td class="px-3 py-1.5">
                    <span :class="levelClass(row.level)" class="text-xs font-medium px-2 py-0.5 rounded">
                      {{ row.level }}
                    </span>
                  </td>
                  <td class="px-3 py-1.5 text-xs text-slate-300">{{ row.source }}</td>
                  <td class="px-3 py-1.5 text-xs text-indigo-300 font-mono">{{ row.event }}</td>
                  <td class="px-3 py-1.5 text-slate-200 truncate">{{ row.message }}</td>
                </tr>
                <tr v-if="expanded[row.id] && row.metadata_json" class="border-t border-border bg-black/30">
                  <td colspan="5" class="px-3 py-2 text-xs">
                    <pre class="text-slate-300 whitespace-pre-wrap font-mono">{{ prettyJson(row.metadata_json) }}</pre>
                  </td>
                </tr>
              </template>
              <tr v-if="!rows.length">
                <td colspan="5" class="text-center text-muted py-6 text-sm">No logs match.</td>
              </tr>
            </tbody>
          </table>
        </div>

        <!-- Pagination -->
        <div class="flex justify-between items-center mt-3 text-sm">
          <Tooltip tip="Go to the previous page of log entries">
            <button class="px-3 py-1.5 rounded-lg border border-border hover:bg-border disabled:opacity-40"
                    :disabled="offset === 0" @click="prevPage">← Prev</button>
          </Tooltip>
          <span class="text-muted text-xs">{{ offset + 1 }}–{{ Math.min(offset + limit, total) }} of {{ total }}</span>
          <Tooltip tip="Go to the next page of log entries">
            <button class="px-3 py-1.5 rounded-lg border border-border hover:bg-border disabled:opacity-40"
                    :disabled="offset + limit >= total" @click="nextPage">Next →</button>
          </Tooltip>
        </div>
      </div>
    </template>

  </div>
</template>

<script setup>
import { ref, reactive, onMounted, onBeforeUnmount, watch } from "vue";
import Tooltip from "../components/Tooltip.vue";

const API = import.meta.env.VITE_API_URL || "/api";
const TOKEN_KEY = "fai_logs_token";

const password   = ref("");
const token      = ref(localStorage.getItem(TOKEN_KEY) || "");
const busy       = ref(false);
const loginError = ref("");

const rows     = ref([]);
const total    = ref(0);
const offset   = ref(0);
const limit    = ref(100);
const expanded = reactive({});
const filters  = reactive({ level: "", source: "", event: "", q: "" });
const autoRefresh = ref(false);
let   refreshTimer;

async function login() {
  busy.value       = true;
  loginError.value = "";
  try {
    const resp = await fetch(`${API}/logs/auth`, {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ password: password.value }),
    });
    if (!resp.ok) throw new Error((await resp.json().catch(() => ({}))).error || `HTTP ${resp.status}`);
    const data = await resp.json();
    token.value = data.token;
    localStorage.setItem(TOKEN_KEY, data.token);
    password.value = "";
    await reload();
  } catch (e) {
    loginError.value = e.message;
  } finally {
    busy.value = false;
  }
}

function logout() {
  token.value = "";
  localStorage.removeItem(TOKEN_KEY);
  rows.value = [];
  total.value = 0;
  offset.value = 0;
}

async function reload() {
  if (!token.value) return;
  const params = new URLSearchParams({ offset: offset.value, limit: limit.value });
  for (const [k, v] of Object.entries(filters)) if (v) params.set(k, v);
  try {
    const resp = await fetch(`${API}/logs?${params}`, {
      headers: { Authorization: `Bearer ${token.value}` },
    });
    if (resp.status === 401) { logout(); return; }
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const data = await resp.json();
    rows.value  = data.rows;
    total.value = data.total;
  } catch (e) {
    console.error("[logs] fetch failed:", e);
  }
}

function nextPage() { offset.value += limit.value; reload(); }
function prevPage() { offset.value = Math.max(0, offset.value - limit.value); reload(); }
function toggle(id) { expanded[id] = !expanded[id]; }

function levelClass(level) {
  return {
    debug: "bg-slate-700/40 text-slate-300",
    info:  "bg-indigo-500/20 text-indigo-300",
    warn:  "bg-amber-500/20 text-amber-300",
    error: "bg-red-500/20 text-red-300",
  }[level] || "bg-slate-700/40 text-slate-300";
}

function formatTs(iso) {
  const d = new Date(iso);
  return d.toLocaleString(undefined, { hour12: false }) + "." + String(d.getMilliseconds()).padStart(3, "0");
}

function prettyJson(s) {
  try { return JSON.stringify(JSON.parse(s), null, 2); } catch { return s; }
}

watch(autoRefresh, (on) => {
  clearInterval(refreshTimer);
  if (on) refreshTimer = setInterval(reload, 5000);
});

onMounted(() => { if (token.value) reload(); });
onBeforeUnmount(() => clearInterval(refreshTimer));
</script>

<style scoped>
.field-input {
  @apply w-full bg-black/30 border border-border rounded-lg px-3 py-2 text-sm text-slate-100 placeholder-slate-600 focus:outline-none focus:border-indigo-500 transition-colors;
}
.card {
  @apply bg-slate-900/60 border border-border rounded-2xl p-6 shadow-xl;
}
</style>
