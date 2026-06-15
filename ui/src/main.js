import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import App from './App.vue'
import Dashboard from './views/Dashboard.vue'
import Traces from './views/Traces.vue'
import MetricsView from './views/MetricsView.vue'
import LogsView from './views/LogsView.vue'

const routes = [
  { path: '/', component: Dashboard, meta: { title: 'Dashboard' } },
  { path: '/traces', component: Traces, meta: { title: 'Traces' } },
  { path: '/metrics', component: MetricsView, meta: { title: 'Metrics' } },
  { path: '/logs', component: LogsView, meta: { title: 'Logs' } },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

const pinia = createPinia()
const app = createApp(App)
app.use(pinia)
app.use(router)
app.mount('#app')
