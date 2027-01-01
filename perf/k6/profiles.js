import http from "k6/http";
import { check, fail, sleep } from "k6";
import { Counter } from "k6/metrics";

const BASE = (__ENV.B6_BASE_URL || "http://127.0.0.1:8107").replace(/\/$/, "");
const IS_LOOPBACK = /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(BASE);
const PROFILE = __ENV.B6_PROFILE || "1vu";

const appErrors = new Counter("b6_k6_app_errors");
const httpErrors = new Counter("b6_k6_http_errors");

const STAGES = {
  "1vu": [{ duration: "10s", target: 1 }],
  "5vu": [
    { duration: "5s", target: 2 },
    { duration: "15s", target: 5 },
    { duration: "5s", target: 0 },
  ],
  "10vu": [
    { duration: "5s", target: 3 },
    { duration: "20s", target: 10 },
    { duration: "5s", target: 0 },
  ],
  recovery: [{duration:"5s",target:5},{duration:"15s",target:30},{duration:"10s",target:1}],
  "30vu": [
    { duration: "5s", target: 5 },
    { duration: "20s", target: 30 },
    { duration: "10s", target: 0 },
  ],
};

export const options = {
  noCookiesReset: true,
  maxRedirects: 0,
  stages: STAGES[PROFILE] || STAGES["1vu"],
  thresholds: {
    http_req_duration: ["p(95)<10000"],
  },
};

export function setup() {
  if (!IS_LOOPBACK) {
    fail(`Refusé : B6_BASE_URL (${BASE}) doit être en loopback.`);
  }
  const status = http.get(`${BASE}/api/status`);
  if (status.status !== 200 || status.json("mode") !== "mock") {
    fail("Refusé : mode mock obligatoire avant tout tir de charge.");
  }
}

let vuSessionId = null;

export default function () {
  const jar = http.cookieJar();
  if (!vuSessionId) {
    const idRes = http.post(`${BASE}/api/identity`, null, { jar });
    if (idRes.status !== 200) {
      httpErrors.add(1);
      return;
    }
    const sRes = http.post(`${BASE}/api/sessions?role=dev`, null, { jar });
    if (sRes.status !== 200) {
      httpErrors.add(1);
      return;
    }
    vuSessionId = sRes.json("id");
  }

  const res = http.post(
    `${BASE}/api/chat/stream`,
    JSON.stringify({
      role: "dev",
      session_id: vuSessionId,
      question: "Fix the zero-amount validation bug.",
    }),
    { headers: { "Content-Type": "application/json" }, jar },
  );

  const okHttp = check(res, { "SSE HTTP 200": (r) => r.status === 200 });
  if (!okHttp) {
    httpErrors.add(1);
    sleep(0.5);
    return;
  }

  // Buffered HTTP inspection: never infer TTFC/TTFT from buffered k6 responses.
  const hasDone = res.body.includes("event: done");
  const hasError = res.body.includes("event: error");
  if (!hasDone || hasError) {
    appErrors.add(1);
  }
  sleep(0.15);
}

export function handleSummary(data) {
  return {
    [`summary-${PROFILE}.json`]: JSON.stringify(data, null, 2),
  };
}

