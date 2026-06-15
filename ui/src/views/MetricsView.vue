<template>
  <div>
    <h1 class="page-title">Metrics</h1>
    <p class="page-sub">Query Prometheus metrics in real-time.</p>

    <div class="query-bar">
      <input
        v-model="query"
        class="query-input"
        placeholder="e.g. otel_demo_requests_total"
        @keyup.enter="runQuery"
      />
      <button class="btn" @click="runQuery" :disabled="loading">
        {{ loading ? 'Running...' : 'Run Query' }}
      </button>
    </div>

    <div class="preset-pills">
      <span class="preset-label">Presets:</span>
      <button v-for="p in presets" :key="p.q" class="pill" @click="query = p.q; runQuery()">
        {{ p.label }}
      </button>
    </div>

    <div v-if="error" class="error-box">{{ error }}</div>

    <div v-if="results.length" class="results-table">
      <table>
        <thead>
          <tr>
            <th>Metric</th>
            <th>Labels</th>
            <th>Value</th>
            <th>Time</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(r, i) in results" :key="i">
            <td class="metric-name">{{ r.metric.__name__ || query }}</td>
            <td class="metric-labels">
              <span
                v-for="(v, k) in filteredLabels(r.metric)"
                :key="k"
                class="label-badge"
              >{{ k }}="{{ v }}"</span>
            </td>
            <td class="metric-val">{{ formatValue(r.value?.[1]) }}</td>
            <td class="metric-time">{{ formatTime(r.value?.[0]) }}</td>
          </tr>
        </tbody>
      </table>
    </div>

    <div v-else-if="!loading && queried && !error" class="empty">
      No results found. Make sure Prometheus is running and the API is generating metrics.
      <br /><br />
      <code>otel-starter demo --runs 10</code>
    </div>
  </div>
</template>

<script setup>
import { ref } from 'vue'
import axios from 'axios'
import dayjs from 'dayjs'

const query = ref('otel_demo_requests_total')
const results = ref([])
const loading = ref(false)
const error = ref(null)
const queried = ref(false)

const presets = [
  { label: 'Request Total', q: 'otel_demo_requests_total' },
  { label: 'Duration P99', q: 'histogram_quantile(0.99, rate(otel_demo_request_duration_bucket[5m]))' },
  { label: 'Active Ops', q: 'otel_demo_active_operations' },
  { label: 'All OTEL', q: '{__name__=~"otel.*"}' },
  { label: 'Up targets', q: 'up' },
]

async function runQuery() {
  if (!query.value.trim()) return
  loading.value = true
  error.value = null
  queried.value = true
  try {
    const { data } = await axios.get('/api/telemetry/metrics/query', {
      params: { q: query.value }
    })
    results.value = data.data?.result || []
  } catch (e) {
    error.value = 'Query failed. Is Prometheus running? Start with: otel-starter up'
    results.value = []
  } finally {
    loading.value = false
  }
}

function filteredLabels(metric) {
  const { __name__, ...rest } = metric
  return rest
}

function formatValue(v) {
  if (v === undefined || v === null) return '--'
  const n = parseFloat(v)
  if (isNaN(n)) return v
  if (n >= 1e9) return (n / 1e9).toFixed(2) + 'B'
  if (n >= 1e6) return (n / 1e6).toFixed(2) + 'M'
  if (n >= 1e3) return (n / 1e3).toFixed(2) + 'K'
  return n % 1 === 0 ? n.toString() : n.toFixed(4)
}

function formatTime(ts) {
  return ts ? dayjs(ts * 1000).format('HH:mm:ss') : '--'
}
</script>

<style scoped>
.page-title { font-size: 1.8rem; font-weight: 700; margin: 0 0 4px; }
.page-sub { color: var(--text-dim); margin: 0 0 24px; }
.query-bar { display: flex; gap: 10px; margin-bottom: 12px; }
.query-input {
  flex: 1; background: var(--bg2); border: 1px solid var(--border);
  color: var(--text); padding: 10px 14px; border-radius: 6px;
  font-size: 0.9rem; font-family: monospace;
}
.query-input:focus { outline: none; border-color: var(--accent); }
.btn {
  padding: 10px 20px; border-radius: 6px; border: none; cursor: pointer;
  font-size: 0.875rem; background: var(--accent); color: white; white-space: nowrap;
}
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.preset-pills { display: flex; gap: 8px; align-items: center; margin-bottom: 24px; flex-wrap: wrap; }
.preset-label { font-size: 0.8rem; color: var(--text-dim); }
.pill {
  background: transparent; border: 1px solid var(--border); color: var(--text-dim);
  padding: 4px 10px; border-radius: 20px; font-size: 0.78rem; cursor: pointer; transition: all 0.15s;
}
.pill:hover { border-color: var(--accent); color: var(--accent); }
.error-box {
  background: rgba(239,68,68,0.1); border: 1px solid var(--red);
  border-radius: 6px; padding: 12px; color: var(--red); margin-bottom: 16px; font-size: 0.875rem;
}
.empty { color: var(--text-dim); text-align: center; padding: 60px; line-height: 1.8; }
.empty code { background: var(--bg2); padding: 4px 10px; border-radius: 4px; font-family: monospace; }
.results-table { background: var(--bg2); border: 1px solid var(--border); border-radius: 10px; overflow: auto; }
table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
th {
  padding: 10px 16px; text-align: left; color: var(--text-dim);
  font-size: 0.75rem; text-transform: uppercase; border-bottom: 1px solid var(--border);
  font-weight: 600; letter-spacing: 0.05em;
}
td { padding: 10px 16px; border-bottom: 1px solid var(--border); vertical-align: top; }
tr:last-child td { border-bottom: none; }
tr:hover td { background: rgba(255,255,255,0.02); }
.metric-name { font-family: monospace; color: var(--accent); white-space: nowrap; }
.metric-labels { display: flex; gap: 4px; flex-wrap: wrap; max-width: 350px; }
.label-badge {
  background: rgba(99,102,241,0.1); color: var(--text-dim);
  padding: 2px 6px; border-radius: 4px; font-size: 0.72rem; font-family: monospace;
  white-space: nowrap;
}
.metric-val { font-weight: 600; color: var(--green); white-space: nowrap; }
.metric-time { color: var(--text-dim); font-size: 0.78rem; white-space: nowrap; }
</style>
