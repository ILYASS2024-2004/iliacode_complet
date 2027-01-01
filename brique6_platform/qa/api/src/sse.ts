export type SseFrame = { event: string; data: unknown };

/**
 * Parseur SSE robuste basé sur fetch + ReadableStream + TextDecoder streaming.
 * Supporte CRLF, fragments arbitraires, multi-lignes `data:` et UTF-8 multioctet coupé.
 */
export async function readSseStream(
  url: string,
  options: {
    method?: string;
    headers?: Record<string, string>;
    body?: string;
    signal?: AbortSignal;
    onFrame?: (frame: SseFrame) => void;
  },
): Promise<{
  status: number;
  headers: Headers;
  frames: SseFrame[];
  rawChunks: string[];
}> {
  const response = await fetch(url, {
    method: options.method ?? "POST",
    headers: options.headers,
    body: options.body,
    signal: options.signal,
  });

  if (!response.body || response.status !== 200) {
    return { status: response.status, headers: response.headers, frames: [], rawChunks: [] };
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8", { fatal: false });
  const frames: SseFrame[] = [];
  const rawChunks: string[] = [];
  let buffer = "";

  const flushBlock = (block: string) => {
    const lines = block.split(/\r?\n/);
    let eventName = "message";
    const dataLines: string[] = [];
    for (const line of lines) {
      if (!line || line.startsWith(":")) continue;
      if (line.startsWith("event:")) eventName = line.slice(6).trim();
      else if (line.startsWith("data:")) dataLines.push(line.slice(5).trimStart());
    }
    if (dataLines.length === 0) return;
    const joined = dataLines.join("\n");
    let parsed: unknown = joined;
    try {
      parsed = JSON.parse(joined);
    } catch {
      // Keep raw string when not JSON
    }
    const frame = { event: eventName, data: parsed };
    frames.push(frame);
    options.onFrame?.(frame);
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      const chunk = decoder.decode(value, { stream: true });
      rawChunks.push(chunk);
      buffer += chunk;
      let match: RegExpExecArray | null;
      while ((match = /\r?\n\r?\n/.exec(buffer)) !== null) {
        const block = buffer.slice(0, match.index);
        buffer = buffer.slice(match.index + match[0].length);
        flushBlock(block);
      }
    }
    buffer += decoder.decode();
    if (buffer.trim()) flushBlock(buffer);
  } finally {
    reader.releaseLock();
  }

  return { status: response.status, headers: response.headers, frames, rawChunks };
}

