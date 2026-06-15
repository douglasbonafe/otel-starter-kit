<template>
  <div>
    <h1 class="page-title">Traces</h1>
    <p class="page-sub">Search and inspect distributed traces via Jaeger.</p>

    <div class="toolbar">
      <select v-model="selectedService" class="select" @change="fetchTraces">
        <option value="">All services</option>
        <option v-for="svc in services" :key="svc" :value="svc">{{ svc }}</option>
      </select>
      <select v-model="lookback" class="select" @change="fetchTraces">
        <option value="1h">Last 1h</option>
        <option value="3h">Last 3h</option>
        <option value="24h">Last 24h</option>
      </select>
      <button class="btn" @click="fetchTraces" :disabled="loading">
        {{ loading ? 'Loading...' : 'Refresh' }}
      </button>
    </div>

    <div v-if="error" class="error-box">{{ error }}</div>

    <div v-if="!loading && traces.length === 0 && !error" class="empty">
      No traces found. Run <code>otel-starter demo</code> or use the Dashboard to generate some.
    </div>

    <div class="traces-list">
      <div
        v-for="t in traces"
        :key="t.traceID"
        class="trace-row"
        @click="selectedTrace = selectedTrace?.traceID === t.traceID ? null : t"
      >
        <div class="trace-header">
          <span class="trace-id">{{ t.traceID.substring(0, 12) }}...</span>
          <span class="trace-root">{{ rootSpanName(t) }}</span>
          <span class="trace-spans">{{ t.spans ? t.spans.length : 0 }} spans</span>
          <span class="trace-duration">{{ traceDuration(t) }}ms</span>
          <span class="trace-time">{{ traceTime(t) }}</span>
        </div>
        <div v-if="selectedTrace?.traceID === t.traceID" class="trace-detail">
          <div
            v-for="span in t.spans"
            :key="span.spanID"
            class="span-row"
            :style="{ paddingLeft: (spanDepth(span, t) * 16) + 'px' }"
          >
            <span class="span-op">{{ span.operationName }}</span>
            <span class="span-svc">{{ getServiceName(span, t) }}</span>
            <span class="span-dur">{{ (span.duration / 1000).toFixed(1) }}ms</span>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import axios from 'axios'
import dayjs from 'dayjs'

const services = ref([])
const traces = ref([])
const selectedService = ref('otel-starter-demo')
const lookback = ref('1h')
const loading = ref(false)
const error = ref(null)
const selectedTrace = ref(null)

async function fetchServices() {
  try {
    const { data } = await axios.get('/api/telemetry/traces/services')
    services.value = data.data || []
  } catch {}
}

async function fetchTraces() {
  if (!selectedService.value) return
  loading.value = true
  error.value = null
  try {
    const { data } = await axios.get('/api/telemetry/traces', {
      params: { service: selectedService.value, limit: 20, lookback: lookback.value }
    })
    traces.value = data.data || []
  } catch (e) {
    error.value = 'Could not load traces. Is Jaeger running? Start with: otel-starter up'
  } finally {
    loading.value = false
  }
}

function rootSpanName(t) {
  if (!t.spans || !t.spans.length) return '--'
  const root = t.spans.find(s => !s.references || s.references.length === 0)
  return root ? root.operationName : t.spans[0].operationName
}

function traceDuration(t) {
  if (!t.spans || !t.spans.length) return 0
  const start = Math.min(...t.spans.map(s => s.startTime))
  const end = Math.max(...t.spans.map(s => s.startTime + s.duration))
  return ((end - start) / 1000).toFixed(1)
}

function traceTime(t) {
  if (!t.spans || !t.spans.length) return '--'
  const ts = Math.min(...t.spans.map(s => s.startTime))
  return dayjs(ts / 1000).format('HH:mm:ss')
}

function spanDepth(span, t) {
  if (!span.references || span.references.length === 0) return 0
  return 1
}

function getServiceName(span, t) {
  if (!t.processes) return '--'
  const proc = t.processes[span.processID]
  return proc ? proc.serviceName : '--'
}

onMounted(async () => {
  await fetchServices()
  await fetchTraces()
})
</script>

<style scoped>
.page-title { font-size: 1.8rem; font-weight: 700; margin: 0 0 4px; }
.page-sub { color: var(--text-dim); margin: 0 0 24px; }
.toolbar { display: flex; gap: 10px; margin-bottom: 24px; flex-wrap: wrap; }
.select { background: var(--bg2); border: 1px solid var(--border); color: var(--text); padding: 8px 12px; border-radius: 6px; font-size: 0.875rem; }
.btn { padding: 8px 16px; border-radius: 6px; border: none; cursor: pointer; font-size: 0.875rem; font-weight: 500; background: var(--accent); color: white; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.error-box { background: rgba(239,68,68,0.1); border: 1px solid var(--red); border-radius: 6px; padding: 12px; color: var(--red); margin-bottom: 16px; font-size: 0.875rem; }
.empty { color: var(--text-dim); text-align: center; padding: 60px; font-size: 0.95rem; }
.empty code { background: var(--bg2); padding: 2px 6px; border-radius: 4px; font-family: monospace; }
.traces-list { display: flex; flex-direction: column; gap: 8px; }
.trace-row { background: var(--bg2); border: 1px solid var(--border); border-radius: 8px; overflow: hidden; cursor: pointer; transition: border-color 0.15s; }
.trace-row:hover { border-color: var(--accent); }
.trace-header { display: flex; align-items: center; gap: 16px; padding: 12px 16px; font-size: 0.85rem; flex-wrap: wrap; }
.trace-id { font-family: monospace; color: var(--accent); font-size: 0.8rem; flex-shrink: 0; }
.trace-root { flex: 1; font-weight: 500; min-width: 120px; }
.trace-spans { color: var(--text-dim); flex-shrink: 0; }
.trace-duration { color: var(--yellow); font-weight: 600; flex-shrink: 0; }
.trace-time { color: var(--text-dim); font-size: 0.78rem; flex-shrink: 0; }
.trace-detail { border-top: 1px solid var(--border); padding: 12px 16px; background: var(--bg); display: flex; flex-direction: column; gap: 4px; }
.span-row { display: flex; gap: 16px; font-size: 0.8rem; padding: 3px 0; align-items: center; }
.span-op { font-weight: 500; flex: 1; font-family: monospace; }
.span-svc { color: var(--text-dim); font-size: 0.75rem; }
.span-dur { color: var(--yellow); flex-shrink: 0; }
</style>
