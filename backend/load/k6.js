import http from 'k6/http';
import { check } from 'k6';
import { Rate, Trend } from 'k6/metrics';

const rate = Number(__ENV.RATE || '30');
const duration = __ENV.DURATION || '30s';
const url = (__ENV.BASE_URL || 'http://127.0.0.1:8000') + '/simple_predict';
const unavailable = new Rate('server_errors');
const slow = new Rate('over_400_ms');
const successful = new Trend('successful_duration', true);

export const options = {
  scenarios: {
    moderation: {
      executor: 'constant-arrival-rate',
      rate,
      timeUnit: '1s',
      duration,
      preAllocatedVUs: Math.max(12, Math.ceil(rate * 0.5)),
      maxVUs: Math.max(40, rate),
      gracefulStop: '10s',
    },
  },
  thresholds: {
    server_errors: ['rate<=0.005'],
    over_400_ms: ['rate<=0.01'],
    dropped_iterations: ['count==0'],
    checks: ['rate>=0.995'],
  },
  summaryTrendStats: ['avg', 'med', 'p(95)', 'p(99)', 'max'],
};

export default function () {
  const itemId = 1000001 + Math.floor(Math.random() * 1000);
  const res = http.post(url, JSON.stringify({ item_id: itemId }), {
    headers: { 'Content-Type': 'application/json' },
    timeout: '6s',
  });
  unavailable.add(res.status === 0 || res.status >= 500);
  slow.add(res.status === 0 || res.timings.duration > 400);
  const ok = check(res, {
    '200 and expected moderation result': (r) =>
      r.status === 200 && r.body === String(itemId % 3 === 0),
  });
  if (ok) successful.add(res.timings.duration);
}

export function handleSummary(data) {
  const lines = ['Metric (time in ms)     | Values'];
  for (const key of ['http_reqs', 'http_req_duration', 'successful_duration',
    'http_req_failed', 'server_errors', 'over_400_ms', 'dropped_iterations', 'checks']) {
    if (data.metrics[key]) {
      lines.push(key.padEnd(23) + ' | ' + JSON.stringify(data.metrics[key].values));
    }
  }
  return { stdout: lines.join('\n') + '\n' };
}
