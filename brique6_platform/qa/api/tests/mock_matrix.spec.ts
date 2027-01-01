import { spawn, type ChildProcess } from "node:child_process";
import { mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { expect, test } from "@playwright/test";
import { createIdentitySession } from "../src/client";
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
  throw new Error(`Mock backend at ${url} did not become healthy`);
}

const UUID_V4 =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

test.describe("B6 Mock Mode Matrix (IDs 01-23, 42-43, 45, 55)", () => {
  let backendProc: ChildProcess | undefined;

  test.beforeAll(async ({ baseURL }) => {
    const url = baseURL || "http://127.0.0.1:8107";
    try {
      const check = await fetch(`${url}/api/health`);
      if (check.ok) {
        const status = await (await fetch(`${url}/api/status`)).json();
        if (status.mode === "mock") return;
        throw new Error("The test port is occupied by a non-mock service");
      }
    } catch (err) {
      if (!(err instanceof TypeError)) throw err;
      // Start isolated local mock backend automatically
    }
    backendProc = spawn(
      VENV_PYTHON,
      [
        "-m",
        "uvicorn",
        "brique6_platform.backend.main:app",
        "--host",
        "127.0.0.1",
        "--port",
        "8107",
      ],
      {
        cwd: REPO_ROOT,
        env: {
          ...process.env,
          AI_MODE: "mock",
          B6_DATA_DIR: mkdtempSync(path.join(tmpdir(), "b6-mock-")),
        },
        stdio: "ignore",
      },
    );
    await waitForHealth(url);
  });

  test.afterAll(() => {
    backendProc?.kill("SIGTERM");
  });

  test("01-02, 42: health, status, distinct server X-Request-ID", async ({ baseURL }) => {
    const r1 = await fetch(`${baseURL}/api/health`, {
      headers: { "X-Request-ID": "spoofed-1" },
    });
    const r2 = await fetch(`${baseURL}/api/health`, {
      headers: { "X-Request-ID": "spoofed-2" },
    });
    expect(r1.status).toBe(200);
    expect(r2.status).toBe(200);
    const id1 = r1.headers.get("x-request-id") ?? "";
    const id2 = r2.headers.get("x-request-id") ?? "";
    expect(id1).toMatch(UUID_V4);
    expect(id2).toMatch(UUID_V4);
    expect(id1).not.toBe(id2);

    const status = await fetch(`${baseURL}/api/status`);
    expect(status.status).toBe(200);
    const statusJson = (await status.json()) as { mode: string; model: string };
    expect(statusJson.mode).toBe("mock");
    expect(statusJson.model).toBe("mock-simulator");
  });

  test("03-11, 43: auth, role, session and validation boundaries", async ({ baseURL }) => {
    const noCookie = await fetch(`${baseURL}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ role: "dev", session_id: "x", question: "hi" }),
    });
    expect(noCookie.status).toBe(401);

    const ctx = await createIdentitySession(baseURL!, "dev");
    const post = (payload: Record<string, unknown>) =>
      fetch(`${baseURL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
        body: JSON.stringify(payload),
      });

    expect((await post({ role: "ghost", session_id: ctx.sessionId, question: "hi" })).status).toBe(403);
    expect((await post({ role: "dev", session_id: "missing-id", question: "hi" })).status).toBe(404);

    const emptyQ = await post({ role: "dev", session_id: ctx.sessionId, question: "" });
    expect(emptyQ.status).toBe(422);
    expect(emptyQ.headers.get("x-request-id") ?? "").toMatch(UUID_V4);

    expect((await post({ role: "dev", session_id: ctx.sessionId, question: "a".repeat(8001) })).status).toBe(422);
    expect((await post({ role: "dev", session_id: ctx.sessionId, question: "a".repeat(8000) })).status).toBe(200);
    expect((await post({ role: "dev", session_id: ctx.sessionId, question: "ok", language: "xx" })).status).toBe(422);
    expect((await post({ role: "dev", session_id: ctx.sessionId, question: "ok", max_tokens: 63 })).status).toBe(422);
    expect((await post({ role: "dev", session_id: ctx.sessionId, question: "ok", max_tokens: 4097 })).status).toBe(422);
  });

  test("12-19: intent routing and JSON schema contract", async ({ baseURL }) => {
    const ctx = await createIdentitySession(baseURL!, "dev");
    const cases: Array<[string, string, string | null]> = [
      ["écris une fonction", "fonction", null],
      ["write a test", "tests", null],
      ["كتب دالة", "fonction", null],
      ["jereb", "tests", null],
      ["lance les tests", "agent_outil", null],
      ["question neutre", "tests", "tests"],
      ["bonjour", "explication", null],
    ];
    for (const [question, expected, explicit] of cases) {
      const resp = await fetch(`${baseURL}/api/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
        body: JSON.stringify({
          role: "dev",
          session_id: ctx.sessionId,
          question,
          type_demande: explicit,
        }),
      });
      expect(resp.status).toBe(200);
      const body = (await resp.json()) as {
        reponse: string;
        sources: string[];
        outils_utilises: unknown[];
        type_demande_detecte: string;
        verdict_securite: string;
      };
      expect(body.type_demande_detecte).toBe(expected);
      expect(typeof body.reponse).toBe("string");
      expect(Array.isArray(body.sources)).toBe(true);
      expect(Array.isArray(body.outils_utilises)).toBe(true);
      expect(body.verdict_securite).toBe("SAFE");
    }
  });

  test("20-21, 23, 45: SSE framing, order, assembly and request ID correlation", async ({ baseURL }) => {
    const ctx = await createIdentitySession(baseURL!, "dev");
    const sse = await readSseStream(`${baseURL}/api/chat/stream`, {
      headers: { "Content-Type": "application/json", Cookie: ctx.cookie },
      body: JSON.stringify({
        role: "dev",
        session_id: ctx.sessionId,
        question: "Fix the zero-amount validation bug.",
      }),
    });
    expect(sse.status).toBe(200);
    expect(sse.headers.get("content-type") ?? "").toContain("text/event-stream");
    const rid = sse.headers.get("x-request-id") ?? "";
    expect(rid).toMatch(UUID_V4);
    expect(sse.frames[0]?.event).toBe("meta");
    expect((sse.frames[0]?.data as { request_id: string }).request_id).toBe(rid);

    const doneFrames = sse.frames.filter((f) => f.event === "done");
    expect(doneFrames).toHaveLength(1);
    const assembled = sse.frames
      .filter((f) => f.event === "delta")
      .map((f) => String(f.data))
      .join("");
    expect(assembled).toBe((doneFrames[0].data as { reponse: string }).reponse);
  });

  test("55: Prometheus metrics stay bounded across multiple sessions", async ({ baseURL }) => {
    for (let i = 0; i < 4; i++) {
      await createIdentitySession(baseURL!, "dev");
    }
    const resp = await fetch(`${baseURL}/metrics`);
    expect(resp.status).toBe(200);
    const text = await resp.text();
    expect(text).toContain("b6_http_requests_total");
    expect(text).toContain("b6_circuit_state");
    expect(text).not.toContain('route="/metrics"');
  });
});

