import http from "k6/http";
import { check, fail, sleep } from "k6";

const BASE = (__ENV.B6_BASE_URL || "http://127.0.0.1:8107").replace(/\/$/, "");
const IS_LOOPBACK = /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(BASE);

export const options = {
  maxRedirects: 0,
  vus: 1,
  duration: "10s",
  thresholds: {
    http_req_failed: ["rate<0.05"],
    http_req_duration: ["p(95)<5000"],
  },
};

export function setup() {
  if (!IS_LOOPBACK) {
    fail(`Refusé : B6_BASE_URL (${BASE}) doit pointer vers loopback (127.0.0.1 ou localhost).`);
  }
  const status = http.get(`${BASE}/api/status`);
  if (status.status !== 200 || status.json("mode") !== "mock") {
    fail(`Refusé : k6 ne s'exécute qu'en mode mock (actuel: ${status.body}).`);
  }
}

export default function () {
  const idRes = http.post(`${BASE}/api/identity`);
  check(idRes, { "identity 200": (r) => r.status === 200 });
  const jar = http.cookieJar();
  const sessRes = http.post(`${BASE}/api/sessions?role=dev`, null, { jar });
  if (sessRes.status !== 200) {
    fail(`session failed: ${sessRes.status}`);
  }
  const sid = sessRes.json("id");
  const chatRes = http.post(
    `${BASE}/api/chat`,
    JSON.stringify({
      role: "dev",
      session_id: sid,
      question: "Fix the zero-amount validation bug.",
    }),
    { headers: { "Content-Type": "application/json" }, jar },
  );
  check(chatRes, {
    "chat HTTP 200": (r) => r.status === 200,
    "chat SAFE verdict": (r) => r.json("verdict_securite") === "SAFE",
  });
  sleep(0.2);
}

export function handleSummary(data) {
  return {
    "summary-smoke.json": JSON.stringify(data, null, 2),
  };
}

