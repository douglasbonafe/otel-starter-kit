// Pure helpers that turn backend API responses (Jaeger, Loki, Prometheus)
// into what the views render. Kept free of Vue so they can be unit tested.

/** Parent span id of a Jaeger span, or null for a root span. */
export function parentSpanId(span) {
  const ref = (span.references || []).find((r) => r.refType === 'CHILD_OF')
  return ref ? ref.spanID : null
}

/**
 * Depth-first span list with nesting depth, children ordered by start time.
 * Spans whose parent is not in the trace (e.g. still in flight) are treated
 * as roots instead of being dropped.
 */
export function spanTree(trace) {
  const spans = trace.spans || []
  const ids = new Set(spans.map((s) => s.spanID))
  const children = new Map()
  const roots = []
  for (const span of [...spans].sort((a, b) => a.startTime - b.startTime)) {
    const parent = parentSpanId(span)
    if (parent && ids.has(parent)) {
      if (!children.has(parent)) children.set(parent, [])
      children.get(parent).push(span)
    } else {
      roots.push(span)
    }
  }
  const out = []
  const visit = (span, depth) => {
    out.push({ span, depth })
    for (const child of children.get(span.spanID) || []) visit(child, depth + 1)
  }
  roots.forEach((root) => visit(root, 0))
  return out
}

function isError(span) {
  return (span.tags || []).some(
    (t) => (t.key === 'error' && t.value === true) || (t.key === 'otel.status_code' && t.value === 'ERROR'),
  )
}

/** One-line summary of a Jaeger trace. Times in Jaeger are microseconds. */
export function traceSummary(trace) {
  const spans = trace.spans || []
  if (spans.length === 0) {
    return { rootName: '--', durationMs: 0, spanCount: 0, startUs: null, errorCount: 0 }
  }
  const tree = spanTree(trace)
  const start = Math.min(...spans.map((s) => s.startTime))
  const end = Math.max(...spans.map((s) => s.startTime + s.duration))
  return {
    rootName: tree[0].span.operationName,
    durationMs: (end - start) / 1000,
    spanCount: spans.length,
    startUs: start,
    errorCount: spans.filter(isError).length,
  }
}

export function serviceName(trace, span) {
  const proc = trace.processes && trace.processes[span.processID]
  return proc ? proc.serviceName : '--'
}

const LEVELS = { trace: 'debug', debug: 'debug', info: 'info', warn: 'warn', warning: 'warn', error: 'error', fatal: 'error', critical: 'error' }

/**
 * Flattens a Loki query_range response into log lines sorted by time.
 * OTLP logs carry their level as structured metadata (severity_text), which
 * Loki returns among the stream labels; plain-text logs fall back to a
 * level word inside the message.
 */
export function parseLokiStreams(data) {
  const lines = []
  for (const stream of data?.data?.result || []) {
    const labels = stream.stream || {}
    const labelLevel = (labels.severity_text || labels.detected_level || labels.level || '').toLowerCase()
    for (const [tsNs, msg] of stream.values || []) {
      let level = LEVELS[labelLevel]
      if (!level) {
        const m = msg.match(/\b(ERROR|CRITICAL|WARN(?:ING)?|INFO|DEBUG)\b/i)
        level = m ? LEVELS[m[1].toLowerCase()] : 'info'
      }
      lines.push({ tsNs: BigInt(tsNs), msg, level, traceId: labels.trace_id || null })
    }
  }
  return lines.sort((a, b) => (a.tsNs < b.tsNs ? -1 : a.tsNs > b.tsNs ? 1 : 0))
}

/** Compact number for the metrics table: 1234 -> "1.23K". */
export function formatMetricValue(v) {
  if (v === undefined || v === null) return '--'
  const n = Number.parseFloat(v)
  if (Number.isNaN(n)) return String(v)
  const abs = Math.abs(n)
  if (abs >= 1e9) return (n / 1e9).toFixed(2) + 'B'
  if (abs >= 1e6) return (n / 1e6).toFixed(2) + 'M'
  if (abs >= 1e3) return (n / 1e3).toFixed(2) + 'K'
  return Number.isInteger(n) ? n.toString() : n.toFixed(4)
}
