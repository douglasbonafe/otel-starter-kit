<template>
  <div class="layout">
    <nav class="sidebar">
      <div class="logo">
        <span class="logo-icon">&#x2B21;</span>
        <span class="logo-text">OTel Starter</span>
      </div>
      <ul class="nav-links">
        <li v-for="link in navLinks" :key="link.to">
          <router-link :to="link.to" class="nav-link" active-class="active">
            <span class="nav-icon">{{ link.icon }}</span>
            <span>{{ link.label }}</span>
          </router-link>
        </li>
      </ul>
      <div class="stack-status">
        <div class="status-title">Stack Status</div>
        <div v-for="(state, svc) in stackStatus" :key="svc" class="status-row">
          <span class="status-dot" :class="state"></span>
          <span class="status-svc">{{ svc }}</span>
          <span class="status-val" :class="state">{{ state }}</span>
        </div>
      </div>
    </nav>
    <main class="content">
      <router-view />
    </main>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

const navLinks = [
  { to: '/', icon: '#', label: 'Dashboard' },
  { to: '/traces', icon: '~', label: 'Traces' },
  { to: '/metrics', icon: '%', label: 'Metrics' },
  { to: '/logs', icon: '=', label: 'Logs' },
]

const stackStatus = ref({})

async function fetchStatus() {
  try {
    const { data } = await axios.get('/api/telemetry/status')
    stackStatus.value = data
  } catch {
    stackStatus.value = { api: 'down' }
  }
}

let interval
onMounted(() => {
  fetchStatus()
  interval = setInterval(fetchStatus, 15000)
})
onUnmounted(() => clearInterval(interval))
</script>

<style>
.layout { display: flex; min-height: 100vh; }
.sidebar {
  width: 220px; min-width: 220px; background: var(--bg2);
  border-right: 1px solid var(--border); padding: 24px 0;
  display: flex; flex-direction: column; gap: 0;
}
.logo { display: flex; align-items: center; gap: 10px; padding: 0 20px 24px; font-weight: 700; font-size: 1.1rem; }
.logo-icon { font-size: 1.5rem; color: var(--accent); }
.nav-links { list-style: none; margin: 0; padding: 0; flex: 1; }
.nav-link {
  display: flex; align-items: center; gap: 10px;
  padding: 10px 20px; color: var(--text-dim); text-decoration: none;
  transition: all 0.15s; font-size: 0.9rem;
}
.nav-link:hover { background: rgba(99,102,241,0.1); color: var(--text); }
.nav-link.active { background: rgba(99,102,241,0.15); color: var(--accent); border-right: 2px solid var(--accent); }
.nav-icon { font-size: 1rem; width: 20px; text-align: center; }
.content { flex: 1; overflow: auto; padding: 32px; }
.stack-status { padding: 16px 20px; border-top: 1px solid var(--border); margin-top: auto; }
.status-title { font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.1em; color: var(--text-dim); margin-bottom: 8px; }
.status-row { display: flex; align-items: center; gap: 8px; margin: 4px 0; font-size: 0.8rem; }
.status-dot { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.status-dot.up { background: var(--green); }
.status-dot.down { background: var(--red); }
.status-dot.degraded { background: var(--yellow); }
.status-svc { color: var(--text-dim); flex: 1; text-transform: capitalize; }
.status-val { font-size: 0.75rem; }
.status-val.up { color: var(--green); }
.status-val.down { color: var(--red); }
.status-val.degraded { color: var(--yellow); }
</style>
