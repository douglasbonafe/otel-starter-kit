<template>
  <div>
    <h1 class="page-title">Logs</h1>
    <p class="page-sub">Stream and search structured logs via Loki.</p>

    <div class="toolbar">
      <input
        v-model="logQuery"
        class="query-input"
        placeholder='{job="otel-starter"}'
        @keyup.enter="fetchLogs"
      />
      <select v-model="limit" class="select">
        <option :value="20">20 lines</option>
        <option :value="50">50 lines</option>
        <option :value="100">100 lines</option>
        <option :value="200">200 lines</option>
      </select>
      <button class="btn" @click="fetchLogs" :disabled="loading">
        {{ loading ? 'Fetching...' : 'Fetch Logs' }}
      </button>
    </div>

    <div class="log-filters">
      <span class="filter-label">Filter level:</span>
      <button
        v-for="lvl in ['all', 'error', 'warn', 'info', 'debug']"
        :key="lvl"
        class="filter-btn"
        :class="{ active: levelFilter === lvl }"
        @click="levelFilter = lvl"
      >{{ lvl }}</button>
    </div>

    <div v-if="error" class="error-box">{{ error }}</div>

    <div class="log-viewer" ref="logContainer">
      <div v-if="filteredLines.length === 0 && !loading" class="empty">
        No logs found. Run <code>otel-starter demo</code> first to generate log data.
      </div>
      <div
        v-for="(line, i) in filteredLines"
        :key="i"
        class="log-line"
        :class="'level-' + line.level"
      >
        <span class="log-ts">{{ line.ts }}</span>
        <span class="log-level" :class="line.level">{{ line.level.toUpperCase().padEnd(5) }}</span>
        <span class="log-msg">{{ line.msg }}</span>
      </div>
    </div>

    <div class="log-footer">
      <span class="log-count">{{ filteredLines.length }} / {{ logLines.length }} lines</span>
      <button class="btn-sm" @click="scrollToBottom">Scroll to bottom</button>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick } from 'vue'
import axios from 'axios'
import dayjs from 'dayjs'

const logQuery = ref('{job="otel-starter"}')
const limit = ref(50)
const logLines = ref([])
const loading = ref(false)
const error = ref(null)
const levelFilter = ref('all')
const logContainer = ref(null)

const filteredLines = computed(() => {
  if (levelFilter.value === 'all') return logLines.value
  return logLines.value.filter(l => l.level === levelFilter.value)
})

function parseLevel(msg) {
  const m = msg.match(/\b(ERROR|CRITICAL|WARN(?:ING)?|INFO|DEBUG)\b/i)
  if (!m) return 'info'
  const raw = m[1].toLowerCase()
  if (raw === 'warning') return 'warn'
  if (raw === 'critical') return 'error'
  return raw
}

async function fetchLogs() {
  loading.value = true
  error.value = null
  try {
    const { data } = await axios.get('/api/telemetry/logs', {
      params: { query: logQuery.value, limit: limit.value }
    })
    const streams = data.data?.result || []
    const lines = []
    for (const stream of streams) {
      for (const [tsNs, msg] of stream.values || []) {
        lines.push({
          ts: dayjs(Number(tsNs) / 1e6).format('HH:mm:ss.SSS'),
          tsRaw: Number(tsNs),
          level: parseLevel(msg),
          msg,
        })
      }
    }
    logLines.value = lines.sort((a, b) => a.tsRaw - b.tsRaw)
  } catch {
    error.value = 'Could not fetch logs. Is Loki running? Start with: otel-starter up'
  } finally {
    loading.value = false
  }
}

async function scrollToBottom() {
  await nextTick()
  if (logContainer.value) {
    logContainer.value.scrollTop = logContainer.value.scrollHeight
  }
}

onMounted(fetchLogs)
</script>

<style scoped>
.page-title { font-size: 1.8rem; font-weight: 700; margin: 0 0 4px; }
.page-sub { color: var(--text-dim); margin: 0 0 24px; }
.toolbar { display: flex; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
.query-input {
  flex: 1; min-width: 200px; background: var(--bg2); border: 1px solid var(--border);
  color: var(--text); padding: 8px 12px; border-radius: 6px; font-size: 0.85rem; font-family: monospace;
}
.query-input:focus { outline: none; border-color: var(--accent); }
.select {
  background: var(--bg2); border: 1px solid var(--border);
  color: var(--text); padding: 8px 12px; border-radius: 6px; font-size: 0.875rem;
}
.btn {
  padding: 8px 16px; border-radius: 6px; border: none; cursor: pointer;
  font-size: 0.875rem; background: var(--accent); color: white; white-space: nowrap;
}
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.log-filters { display: flex; align-items: center; gap: 8px; margin-bottom: 16px; }
.filter-label { font-size: 0.8rem; color: var(--text-dim); }
.filter-btn {
  background: transparent; border: 1px solid var(--border); color: var(--text-dim);
  padding: 3px 10px; border-radius: 4px; font-size: 0.78rem; cursor: pointer;
  transition: all 0.15s; text-transform: uppercase;
}
.filter-btn.active, .filter-btn:hover { border-color: var(--accent); color: var(--accent); }
.error-box {
  background: rgba(239,68,68,0.1); border: 1px solid var(--red);
  border-radius: 6px; padding: 12px; color: var(--red); margin-bottom: 16px; font-size: 0.875rem;
}
.log-viewer {
  background: var(--bg2); border: 1px solid var(--border); border-radius: 10px 10px 0 0;
  padding: 16px; font-family: 'Fira Code', 'Cascadia Code', monospace; font-size: 0.82rem;
  max-height: 65vh; overflow-y: auto;
}
.empty { color: var(--text-dim); text-align: center; padding: 40px; }
.empty code { background: var(--bg); padding: 2px 6px; border-radius: 4px; }
.log-line {
  display: flex; gap: 12px; padding: 2px 0;
  border-bottom: 1px solid rgba(255,255,255,0.025); line-height: 1.6;
}
.log-line:last-child { border-bottom: none; }
.log-line.level-error { background: rgba(239,68,68,0.04); }
.log-line.level-warn { background: rgba(245,158,11,0.04); }
.log-ts { color: var(--text-dim); flex-shrink: 0; width: 105px; font-size: 0.78rem; }
.log-level {
  flex-shrink: 0; width: 50px; font-weight: 700; font-size: 0.7rem;
  padding-top: 3px; letter-spacing: 0.03em;
}
.log-level.error, .log-level.critical { color: var(--red); }
.log-level.warn { color: var(--yellow); }
.log-level.info { color: var(--blue); }
.log-level.debug { color: var(--text-dim); }
.log-msg { flex: 1; word-break: break-word; color: var(--text); }
.log-footer {
  background: var(--bg2); border: 1px solid var(--border); border-top: none;
  border-radius: 0 0 10px 10px; padding: 8px 16px; display: flex;
  align-items: center; justify-content: space-between;
}
.log-count { font-size: 0.78rem; color: var(--text-dim); }
.btn-sm {
  background: transparent; border: 1px solid var(--border); color: var(--text-dim);
  padding: 4px 10px; border-radius: 4px; font-size: 0.78rem; cursor: pointer;
}
.btn-sm:hover { border-color: var(--accent); color: var(--accent); }
</style>
