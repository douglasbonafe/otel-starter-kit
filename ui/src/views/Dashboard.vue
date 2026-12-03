<template>
  <div>
    <h1 class="page-title">Dashboard</h1>
    <p class="page-sub">Overview of your OpenTelemetry stack.</p>

    <div class="cards">
      <div class="card" v-for="card in cards" :key="card.label">
        <div class="card-icon">{{ card.icon }}</div>
        <div class="card-body">
          <div class="card-value">{{ card.value }}</div>
          <div class="card-label">{{ card.label }}</div>
        </div>
      </div>
    </div>

    <div class="section-grid">
      <div class="panel">
        <h2 class="panel-title">Quick Actions</h2>
        <div class="actions">
          <button v-for="a in actions" :key="a.label" class="btn" :class="a.style" :disabled="loading" @click="send(a)">
            {{ a.label }}
          </button>
        </div>
        <div v-if="lastResult" class="result-box">
          <pre>{{ JSON.stringify(lastResult, null, 2) }}</pre>
        </div>
      </div>

      <div class="panel">
        <h2 class="panel-title">External UIs</h2>
        <div class="ext-links">
          <a href="http://localhost:16686" target="_blank" class="ext-link">
            <span class="ext-icon">T</span>
            <div>
              <div class="ext-name">Jaeger</div>
              <div class="ext-desc">Distributed tracing UI</div>
            </div>
          </a>
          <a href="http://localhost:9090" target="_blank" class="ext-link">
            <span class="ext-icon">M</span>
            <div>
              <div class="ext-name">Prometheus</div>
              <div class="ext-desc">Metrics query UI</div>
            </div>
          </a>
          <a href="http://localhost:3000" target="_blank" class="ext-link">
            <span class="ext-icon">G</span>
            <div>
              <div class="ext-name">Grafana</div>
              <div class="ext-desc">Dashboards (admin/admin)</div>
            </div>
          </a>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed } from 'vue'
import axios from 'axios'

// Each button places one order against the checkout API; every outcome
// produces a trace, a shop.orders data point and a log record.
const actions = [
  { label: 'Order a grinder (confirmed)', style: '', body: { customer_id: 'cus_ui', payment_token: 'tok_visa', lines: [{ sku: 'BB-GRND-01', quantity: 1 }] } },
  { label: 'Order 5 scales (out of stock)', style: 'btn-outline', body: { customer_id: 'cus_ui', payment_token: 'tok_visa', lines: [{ sku: 'BB-SCL-06', quantity: 5 }] } },
  { label: 'Declined card', style: 'btn-danger', body: { customer_id: 'cus_ui', payment_token: 'tok_chargeDeclined', lines: [{ sku: 'BB-DRP-03', quantity: 1 }] } },
]

const loading = ref(false)
const lastResult = ref(null)
const requestCount = ref(0)
const errorCount = ref(0)

const cards = computed(() => [
  { icon: 'T', label: 'Orders sent', value: requestCount.value },
  { icon: '!', label: 'Rejected', value: errorCount.value },
])

async function send(action) {
  loading.value = true
  requestCount.value++
  try {
    const { data, status } = await axios.post('/orders', action.body)
    lastResult.value = { status, ...data }
  } catch (e) {
    errorCount.value++
    lastResult.value = { status: e.response?.status, detail: e.response?.data?.detail || e.message }
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.page-title { font-size: 1.8rem; font-weight: 700; margin: 0 0 4px; }
.page-sub { color: var(--text-dim); margin: 0 0 32px; }
.cards { display: grid; grid-template-columns: repeat(2, 1fr); gap: 16px; margin-bottom: 32px; }
.card { background: var(--bg2); border: 1px solid var(--border); border-radius: 10px; padding: 20px; display: flex; align-items: center; gap: 16px; }
.card-icon { font-size: 1.8rem; color: var(--accent); font-weight: 700; width: 36px; text-align: center; }
.card-value { font-size: 1.6rem; font-weight: 700; }
.card-label { font-size: 0.8rem; color: var(--text-dim); margin-top: 2px; }
.section-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 20px; }
.panel { background: var(--bg2); border: 1px solid var(--border); border-radius: 10px; padding: 24px; }
.panel-title { font-size: 1rem; font-weight: 600; margin: 0 0 16px; }
.actions { display: flex; flex-direction: column; gap: 10px; }
.btn { padding: 10px 16px; border-radius: 6px; border: none; cursor: pointer; font-size: 0.875rem; font-weight: 500; background: var(--accent); color: white; transition: opacity 0.15s; text-align: left; }
.btn:hover:not(:disabled) { opacity: 0.85; }
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn-outline { background: transparent; border: 1px solid var(--border); color: var(--text); }
.btn-outline:hover { border-color: var(--accent); color: var(--accent); }
.btn-danger { background: var(--red); }
.result-box { margin-top: 12px; background: var(--bg); border: 1px solid var(--border); border-radius: 6px; padding: 12px; font-size: 0.8rem; overflow: auto; max-height: 150px; }
.result-box pre { margin: 0; color: var(--text-dim); }
.ext-links { display: flex; flex-direction: column; gap: 12px; }
.ext-link { display: flex; align-items: center; gap: 14px; padding: 12px; background: var(--bg); border: 1px solid var(--border); border-radius: 8px; text-decoration: none; color: inherit; transition: border-color 0.15s; }
.ext-link:hover { border-color: var(--accent); }
.ext-icon { font-size: 1.4rem; color: var(--accent); font-weight: 700; width: 28px; text-align: center; }
.ext-name { font-weight: 600; font-size: 0.9rem; }
.ext-desc { font-size: 0.75rem; color: var(--text-dim); }
</style>
