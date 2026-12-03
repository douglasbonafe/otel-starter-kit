import { describe, expect, it } from 'vitest'
import { formatMetricValue, parseLokiStreams, serviceName, spanTree, traceSummary } from '../src/lib/telemetry.js'

// Shape of GET /api/traces/{id} from Jaeger for one declined-card checkout.
// Listed out of order on purpose: Jaeger does not guarantee span order.
const declinedCheckout = {
  traceID: 'a1b2',
  processes: { p1: { serviceName: 'otel-starter-demo' } },
  spans: [
    { spanID: 's3', operationName: 'inventory.reserve', startTime: 1_000_100, duration: 200, processID: 'p1',
      references: [{ refType: 'CHILD_OF', spanID: 's2' }], tags: [] },
    { spanID: 's1', operationName: 'POST /orders', startTime: 1_000_000, duration: 3_500, processID: 'p1',
      references: [], tags: [{ key: 'http.status_code', value: 402 }] },
    { spanID: 's4', operationName: 'payment.authorize', startTime: 1_000_400, duration: 900, processID: 'p1',
      references: [{ refType: 'CHILD_OF', spanID: 's2' }], tags: [{ key: 'otel.status_code', value: 'ERROR' }] },
    { spanID: 's2', operationName: 'checkout.place_order', startTime: 1_000_050, duration: 3_000, processID: 'p1',
      references: [{ refType: 'CHILD_OF', spanID: 's1' }], tags: [{ key: 'error', value: true }] },
  ],
}

describe('spanTree', () => {
  it('nests spans by parent reference, children in start order', () => {
    expect(spanTree(declinedCheckout).map(({ span, depth }) => [span.operationName, depth])).toEqual([
      ['POST /orders', 0],
      ['checkout.place_order', 1],
      ['inventory.reserve', 2],
      ['payment.authorize', 2],
    ])
  })

  it('keeps a span whose parent is missing as a root', () => {
    const partial = { spans: declinedCheckout.spans.filter((s) => s.spanID !== 's1') }
    expect(spanTree(partial).map(({ span, depth }) => [span.spanID, depth])).toEqual([
      ['s2', 0],
      ['s3', 1],
      ['s4', 1],
    ])
  })
})

describe('traceSummary', () => {
  it('uses the root span name, wall-clock duration and error count', () => {
    expect(traceSummary(declinedCheckout)).toEqual({
      rootName: 'POST /orders',
      durationMs: 3.5, // 1_000_000 .. 1_003_500 microseconds
      spanCount: 4,
      startUs: 1_000_000,
      errorCount: 2,
    })
  })

  it('handles an empty trace', () => {
    expect(traceSummary({ spans: [] })).toMatchObject({ rootName: '--', spanCount: 0 })
  })

  it('resolves the service of a span', () => {
    expect(serviceName(declinedCheckout, declinedCheckout.spans[0])).toBe('otel-starter-demo')
    expect(serviceName({ processes: {} }, { processID: 'x' })).toBe('--')
  })
})

describe('parseLokiStreams', () => {
  it('reads the level from OTLP structured metadata and sorts by nanosecond time', () => {
    const data = {
      data: {
        result: [
          { stream: { service_name: 'otel-starter-demo', severity_text: 'WARN', trace_id: 'feed' },
            values: [['1700000000000000002', 'order rejected (out_of_stock): BB-SCL-06']] },
          { stream: { service_name: 'otel-starter-demo', severity_text: 'INFO', trace_id: 'beef' },
            values: [['1700000000000000001', 'order ORD-000001 confirmed']] },
        ],
      },
    }
    expect(parseLokiStreams(data).map((l) => [l.level, l.traceId, l.msg])).toEqual([
      ['info', 'beef', 'order ORD-000001 confirmed'],
      ['warn', 'feed', 'order rejected (out_of_stock): BB-SCL-06'],
    ])
  })

  it('falls back to a level word in plain-text lines', () => {
    const data = { data: { result: [{ stream: {}, values: [['1', 'ERROR db timeout'], ['2', 'all good']] }] } }
    expect(parseLokiStreams(data).map((l) => l.level)).toEqual(['error', 'info'])
  })

  it('returns nothing for an empty or failed response', () => {
    expect(parseLokiStreams({})).toEqual([])
  })
})

describe('formatMetricValue', () => {
  it.each([
    ['3', '3'],
    ['442.45', '442.4500'],
    ['1234', '1.23K'],
    ['2500000', '2.50M'],
    ['-1500', '-1.50K'],
    ['NaN', 'NaN'],
    [undefined, '--'],
  ])('%s -> %s', (input, expected) => {
    expect(formatMetricValue(input)).toBe(expected)
  })
})
