import http from "k6/http";
import { check, fail, sleep } from "k6";
import { Counter } from "k6/metrics";

/**
 * Tir de charge opt-in contre le backend souverain local (B6 -> B1 -> B5 -> B4 -> B2 vLLM).
 * Exige explicitement ALLOW_SOVEREIGN=1 et une URL loopback.
 * Ne jamais confondre le nombre de VUs k6 avec le batch GPU vLLM.
 */
const BASE = (__ENV.B6_BASE_URL || "http://127.0.0.1:8000").replace(/\/$/, "");
const IS_LOOPBACK = /^https?:\/\/(127\.0\.0\.1|localhost)(:\d+)?$/.test(BASE);
const VUS = Math.min(Math.max(parseInt(__ENV.B6_VUS || "3", 10) || 3, 1), 30);
const DURATION = __ENV.B6_DURATION || "20s";

const okReplies = new Counter("b6_sovereign_ok");
const rateLimited429 = new Counter("b6_sovereign_429_admission");
const circuitOpen503 = new Counter("b6_sovereign_503_circuit");
const otherErrors = new Counter("b6_sovereign_errors");

export const options = {
  vus: VUS,
  duration: DURATION,
  thresholds: {
    http_req_duration: ["p(95)<60000"],
  },
};

export function setup() {
  if (__ENV.ALLOW_SOVEREIGN !== "1") {
    fail("Refusé : ajoutez -e ALLOW_SOVEREIGN=1 pour tester le mode souverain.");
  }
  if (!IS_LOOPBACK) {
    fail(`Refusé : B6_BASE_URL (${BASE}) doit pointer vers loopback (127.0.0.1 ou localhost).`);
  }
  const status = http.get(`${BASE}/api/status`);
  if (status.status !== 200 || status.json("mode") !== "sovereign") {
    fail(`Refusé : le backend (${BASE}) n'est pas en mode sovereign.`);
  }
}

let vuSessionId = null;

export default function () {
  const jar = http.cookieJar();
  if (!vuSessionId) {
    const idRes = http.post(`${BASE}/api/identity`, null, { jar });
    if (idRes.status !== 200) {
      otherErrors.add(1);
      return;
    }
    const sRes = http.post(`${BASE}/api/sessions?role=dev`, null, { jar });
    if (sRes.status !== 200) {
      otherErrors.add(1);
      return;
    }
    vuSessionId = sRes.json("id");
  }

  const res = http.post(
    `${BASE}/api/chat`,
    JSON.stringify({
      role: "dev",
      session_id: vuSessionId,
      question: "Explique la règle de validation du montant zéro.",
    }),
    { headers: { "Content-Type": "application/json" }, jar, timeout: "60s" },
  );

  if (res.status === 200) {
    okReplies.add(1);
    check(res, { "has X-Request-ID": (r) => Boolean(r.headers["X-Request-Id"] || r.headers["x-request-id"]) });
  } else if (res.status === 429) {
    rateLimited429.add(1);
  } else if (res.status === 503) {
    circuitOpen503.add(1);
  } else {
    otherErrors.add(1);
  }
  sleep(0.3);
}

export function handleSummary(data) {
  return {
    "summary-sovereign.json": JSON.stringify(data, null, 2),
  };
}

