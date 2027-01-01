import { expect, test } from "@playwright/test";
import { createIdentitySession } from "../src/client";
import { readSseStream } from "../src/sse";

const LIVE = process.env.ILIACODE_LIVE_TESTS === "1";
const BASE = process.env.B6_SOVEREIGN_URL || "http://127.0.0.1:8000";
const UUID_V4 =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

test.describe("B6 Sovereign Live QA (opt-in ILIACODE_LIVE_TESTS=1)", () => {
  test.skip(!LIVE, "Définir ILIACODE_LIVE_TESTS=1 pour tester le backend souverain réel.");

  test("sovereign status, readiness and metrics", async () => {
    const status = await fetch(`${BASE}/api/status`);
    expect(status.status).toBe(200);
    const s = (await status.json()) as { mode: string };
    expect(s.mode).toBe("sovereign");

    const ready = await fetch(`${BASE}/api/ready`);
    const r = (await ready.json()) as {
      mode: string;
      capabilities: Record<string, string>;
      breakers: Record<string, string>;
    };
    expect(r.mode).toBe("sovereign");
    expect(r.breakers.sovereign).toBeDefined();

    const metrics = await fetch(`${BASE}/metrics`);
    expect(metrics.status).toBe(200);
    expect(await metrics.text()).toContain('b6_circuit_state{provider="sovereign"}');
  });

  test("sovereign JSON and SSE chat contract with X-Request-ID", async () => {
    test.setTimeout(90000);
    const ctx = await createIdentitySession(BASE, "dev");

    const jsonResp = await fetch(`${BASE}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
      body: JSON.stringify({
        role: "dev",
        session_id: ctx.sessionId,
        question: "Explique la règle de validation du montant zéro.",
      }),
    });
    expect(jsonResp.status).toBe(200);
    expect(jsonResp.headers.get("x-request-id") ?? "").toMatch(UUID_V4);
    const body = (await jsonResp.json()) as {
      reponse: string;
      verdict_securite: string;
      mode: string;
    };
    expect(body.mode).toBe("sovereign");
    expect(typeof body.reponse).toBe("string");

    const sse = await readSseStream(`${BASE}/api/chat/stream`, {
      headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
      body: JSON.stringify({
        role: "dev",
        session_id: ctx.sessionId,
        question: "Explique la règle de validation du montant zéro.",
      }),
    });
    expect(sse.status).toBe(200);
    const rid = sse.headers.get("x-request-id") ?? "";
    expect(rid).toMatch(UUID_V4);
    expect(sse.frames[0]?.event).toBe("meta");
    expect((sse.frames[0]?.data as { request_id: string }).request_id).toBe(rid);
    expect(sse.frames.filter((f) => f.event === "done")).toHaveLength(1);
  });
});

