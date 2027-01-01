import { spawn, type ChildProcess } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { createIdentitySession } from "../src/client";
import { startMockUpstream } from "../src/mock_upstream";
import { readSseStream } from "../src/sse";

const REPO_ROOT = path.resolve(process.cwd(), "../../..");
const VENV_PYTHON = process.env.B6_QA_PYTHON || path.join(REPO_ROOT, "brique6_platform/backend/.venv/bin/python");

async function waitForHealth(url: string, timeoutMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeoutMs) {
    try {
      const r = await fetch(`${url}/api/health`);
      if (r.ok) return;
    } catch {
      // Wait for boot
    }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`Backend at ${url} did not become healthy`);
}

test.describe("B6 Controlled Upstream Matrix (IDs 22, 24-25, 28-36, 44, 46, 49-51)", () => {
  let upstream: Awaited<ReturnType<typeof startMockUpstream>>;
  let backendProc: ChildProcess;
  const backendUrl = "http://127.0.0.1:8108";

  test.beforeAll(async () => {
    upstream = await startMockUpstream();
    backendProc = spawn(
      VENV_PYTHON,
      [
        "-m",
        "uvicorn",
        "brique6_platform.backend.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8108",
      ],
      {
        cwd: REPO_ROOT,
        env: {
          ...process.env,
          AI_MODE: "api_demo",
          B6_EXTERNAL_AUTHORIZED: "1",
          B6_API_URL: upstream.url,
          B6_API_MODEL: "deepseek-flash",
          B6_API_KEY: "sk-FAKE_QA_KEY",
          B6_API_TIMEOUT: "5",
          B6_API_MAX_TOKENS: "256",
          B6_CIRCUIT_THRESHOLD: "3",
          B6_CIRCUIT_COOLDOWN: "2",
          B6_DATA_DIR: mkdtempSync(path.join(tmpdir(), "b6-upstream-")),
        },
        stdio: "ignore",
      },
    );
    await waitForHealth(backendUrl);
  });

  test.afterAll(async () => {
    backendProc?.kill("SIGTERM");
    await upstream?.close();
  });

  test.beforeEach(() => {
    upstream.resetCounters();
    upstream.setMode("ok");
  });

  test("22: barrier proves no answer text is released before the output review", async () => {
    upstream.setMode("barrier");
    const ctx = await createIdentitySession(backendUrl, "dev");
    const events: string[] = [];
    const firstChunk = upstream.waitFirstChunk();
    const streamPromise = readSseStream(`${backendUrl}/api/chat/stream`, {
      headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
      body: JSON.stringify({
        role: "dev",
        session_id: ctx.sessionId,
        question: "Fix the zero-amount validation bug.",
      }),
      onFrame: (f) => events.push(f.event),
    });
    await firstChunk;
    // Leave time for an unreviewed fragment to leak while the answer is incomplete.
    await new Promise((r) => setTimeout(r, 500));
    expect(events).toContain("meta");
    expect(events).not.toContain("delta");
    upstream.releaseBarrier();
    const sse = await streamPromise;
    const deltas = sse.frames.filter((f) => f.event === "delta");
    expect(deltas.map((f) => f.data)).toEqual(["First Second"]);
    expect(sse.frames.some((f) => f.event === "done")).toBe(true);
  });

  test("25, 32, 36, 44: split UTF-8, private reasoning stripped, partial EOF without done", async () => {
    const ctx = await createIdentitySession(backendUrl, "dev");

    upstream.setMode("split_utf8");
    const arabic = await readSseStream(`${backendUrl}/api/chat/stream`, {
      headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
      body: JSON.stringify({
        role: "dev",
        session_id: ctx.sessionId,
        question: "Fix the zero-amount validation bug.",
      }),
    });
    const text = arabic.frames
      .filter((f) => f.event === "delta")
      .map((f) => String(f.data))
      .join("");
    expect(text).toBe("مرحبا بالعالم");
    expect(upstream.getStats().lastRequestId).toBe(arabic.headers.get("x-request-id"));

    upstream.setMode("reasoning");
    const hidden = await readSseStream(`${backendUrl}/api/chat/stream`, {
      headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
      body: JSON.stringify({
        role: "dev",
        session_id: ctx.sessionId,
        question: "Fix the zero-amount validation bug.",
      }),
    });
    const hiddenText = JSON.stringify(hidden.frames);
    expect(hiddenText).toContain("Public output");
    expect(hiddenText).not.toContain("hidden thought");

    upstream.setMode("partial_eof");
    const genBeforeEof = upstream.getStats().generationCount;
    const eof = await readSseStream(`${backendUrl}/api/chat/stream`, {
      headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
      body: JSON.stringify({
        role: "dev",
        session_id: ctx.sessionId,
        question: "Fix the zero-amount validation bug.",
      }),
    });
    expect(eof.frames.at(-1)?.event).toBe("error");
    expect(eof.frames.some((f) => f.event === "done")).toBe(false);
    // Exactly 1 downstream generation call (background summarize excluded, no replay)
    expect(upstream.getStats().generationCount - genBeforeEof).toBe(1);
  });

  test("28-34, 49: opt-in free-text, model validation, error mapping, retry probe", async () => {
    const ctx = await createIdentitySession(backendUrl, "dev");
    const post = (payload: Record<string, unknown>) =>
      fetch(`${backendUrl}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
        body: JSON.stringify(payload),
      });

    expect((await post({ role: "dev", session_id: ctx.sessionId, question: "custom" })).status).toBe(400);
    expect(
      (await post({ role: "dev", session_id: ctx.sessionId, question: "Fix the zero-amount validation bug.", model: "invalid" })).status,
    ).toBe(400);
    expect(upstream.getStats().callCount).toBe(0);

    upstream.setMode("status_401");
    expect((await post({ role: "dev", session_id: ctx.sessionId, question: "Fix the zero-amount validation bug." })).status).toBe(502);

    upstream.setMode("status_429");
    expect((await post({ role: "dev", session_id: ctx.sessionId, question: "Fix the zero-amount validation bug." })).status).toBe(429);

    upstream.setMode("probe_transient_then_ok");
    const probe = await fetch(`${backendUrl}/api/provider/check`);
    expect(probe.status).toBe(200);
    const probeJson = (await probe.json()) as { reachable: boolean; attempts: number };
    expect(probeJson.reachable).toBe(true);
    expect(probeJson.attempts).toBe(3);
  });

  test("50-51: circuit breaker opens fast and closes after recovery", async () => {
    const breakerUpstream = await startMockUpstream();
    const breakerUrl = "http://127.0.0.1:8109";
    const breakerProc = spawn(
      VENV_PYTHON,
      [
        "-m",
        "uvicorn",
        "brique6_platform.backend.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8109",
      ],
      {
        cwd: REPO_ROOT,
        env: {
          ...process.env,
          AI_MODE: "api_demo",
          B6_EXTERNAL_AUTHORIZED: "1",
          B6_API_URL: breakerUpstream.url,
          B6_API_MODEL: "deepseek-flash",
          B6_API_KEY: "sk-FAKE_QA_KEY",
          B6_API_TIMEOUT: "5",
          B6_API_MAX_TOKENS: "256",
          B6_CIRCUIT_THRESHOLD: "3",
          B6_CIRCUIT_COOLDOWN: "2",
          B6_DATA_DIR: "/tmp/ilia-qa-api-breaker",
        },
        stdio: "ignore",
      },
    );
    try {
      await waitForHealth(breakerUrl);
      const ctx = await createIdentitySession(breakerUrl, "dev");
      breakerUpstream.setMode("status_502");
      for (let i = 0; i < 3; i++) {
        const r = await fetch(`${breakerUrl}/api/chat`, {
          method: "POST",
          headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
          body: JSON.stringify({
            role: "dev",
            session_id: ctx.sessionId,
            question: "Fix the zero-amount validation bug.",
          }),
        });
        expect(r.status).toBe(502);
      }
      const callsAtOpen = breakerUpstream.getStats().callCount;
      const fastFail = await fetch(`${breakerUrl}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
        body: JSON.stringify({
          role: "dev",
          session_id: ctx.sessionId,
          question: "Fix the zero-amount validation bug.",
        }),
      });
      expect(fastFail.status).toBe(503);
      expect(breakerUpstream.getStats().callCount).toBe(callsAtOpen);

      // Wait for cooldown (2s) then recover via half-open probe
      await new Promise((r) => setTimeout(r, 2200));
      breakerUpstream.setMode("ok");
      const recovered = await fetch(`${breakerUrl}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
        body: JSON.stringify({
          role: "dev",
          session_id: ctx.sessionId,
          question: "Fix the zero-amount validation bug.",
        }),
      });
      expect(recovered.status).toBe(200);
    } finally {
      breakerProc.kill("SIGTERM");
      await breakerUpstream.close();
    }
  });
});

