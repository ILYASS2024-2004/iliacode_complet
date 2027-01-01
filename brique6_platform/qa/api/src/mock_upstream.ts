import http from "node:http";

export type MockUpstreamMode =
  | "ok"
  | "barrier"
  | "split_utf8"
  | "partial_eof"
  | "reasoning"
  | "status_401"
  | "status_429"
  | "status_502"
  | "slow_timeout"
  | "probe_transient_then_ok";

/**
 * Double HTTP loopback local contrôlé pour les tests 22, 24, 25, 28-36, 44, 46, 49-51.
 * Aucun appel réseau externe, aucune clé réelle.
 */
export async function startMockUpstream() {
  let mode: MockUpstreamMode = "ok";
  let callCount = 0;
  let generationCount = 0;
  let probeCount = 0;
  let lastRequestId: string | undefined;
  let lastPayload: Record<string, unknown> | undefined;
  let barrierRelease: (() => void) | null = null;
  let firstChunkSent: (() => void) | null = null;

  const waitFirstChunk = () =>
    new Promise<void>((resolve) => {
      firstChunkSent = resolve;
    });

  const releaseBarrier = () => {
    barrierRelease?.();
    barrierRelease = null;
  };

  const server = http.createServer(async (req, res) => {
    const url = req.url ?? "";
    lastRequestId = req.headers["x-request-id"] as string | undefined;

    if (url.endsWith("/models")) {
      probeCount += 1;
      if (mode === "probe_transient_then_ok" && probeCount < 3) {
        res.writeHead(503, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ error: "transient" }));
        return;
      }
      res.writeHead(200, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ data: [{ id: "deepseek-flash" }] }));
      return;
    }

    const bodyChunks: Buffer[] = [];
    for await (const chunk of req) bodyChunks.push(chunk as Buffer);
    if (bodyChunks.length > 0) {
      lastPayload = JSON.parse(Buffer.concat(bodyChunks).toString("utf-8"));
    }
    callCount += 1;
    const sysMsg = String(
      (lastPayload?.messages as Array<{ content?: string }> | undefined)?.[0]?.content ?? "",
    );
    if (!sysMsg.includes("Summarize the following")) {
      generationCount += 1;
    }

    if (mode === "status_401" || mode === "status_429" || mode === "status_502") {
      const code = Number(mode.split("_")[1]);
      res.writeHead(code, { "Content-Type": "application/json" });
      res.end(JSON.stringify({ error: mode }));
      return;
    }

    if (mode === "slow_timeout") {
      await new Promise((r) => setTimeout(r, 8000));
      res.writeHead(200);
      res.end();
      return;
    }

    res.writeHead(200, { "Content-Type": "text/event-stream" });

    if (mode === "barrier") {
      res.write('data: {"choices":[{"delta":{"content":"First "}}]}\n\n');
      firstChunkSent?.();
      await new Promise<void>((resolve) => {
        barrierRelease = resolve;
      });
      res.write('data: {"choices":[{"delta":{"content":"Second"}}]}\n\n');
      res.write("data: [DONE]\n\n");
      res.end();
      return;
    }

    if (mode === "split_utf8") {
      const arabic = Buffer.from("مرحبا بالعالم", "utf-8");
      res.write(Buffer.concat([Buffer.from('data: {"choices":[{"delta":{"content":"'), arabic.subarray(0, 5)]));
      await new Promise((r) => setTimeout(r, 15));
      res.write(Buffer.concat([arabic.subarray(5), Buffer.from('"}}]}\n\n')]));
      res.write("data: [DONE]\n\n");
      res.end();
      return;
    }

    if (mode === "partial_eof") {
      res.write('data: {"choices":[{"delta":{"content":"Partial"}}]}\n\n');
      res.end();
      return;
    }

    if (mode === "reasoning") {
      res.write('data: {"choices":[{"delta":{"reasoning_content":"hidden thought"}}]}\n\n');
      res.write('data: {"choices":[{"delta":{"content":"Public output"}}]}\n\n');
      res.write("data: [DONE]\n\n");
      res.end();
      return;
    }

    res.write('data: {"choices":[{"delta":{"content":"Synthetic mock reply"}}]}\n\n');
    res.write("data: [DONE]\n\n");
    res.end();
  });

  await new Promise<void>((resolve) => server.listen(0, "127.0.0.1", resolve));
  const address = server.address();
  if (!address || typeof address === "string") throw new Error("Failed to bind mock upstream");

  return {
    url: `http://127.0.0.1:${address.port}`,
    setMode: (next: MockUpstreamMode) => {
      mode = next;
    },
    resetCounters: () => {
      callCount = 0;
      generationCount = 0;
      probeCount = 0;
      lastRequestId = undefined;
      lastPayload = undefined;
    },
    getStats: () => ({ callCount, generationCount, probeCount, lastRequestId, lastPayload }),
    waitFirstChunk,
    releaseBarrier,
    close: () => new Promise<void>((resolve) => server.close(() => resolve())),
  };
}

