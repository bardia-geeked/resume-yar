import { getToken } from "@/lib/api";

export type SseHandlers = {
  onProgress?: (data: { message: string; run_id?: number }) => void;
  onDone?: (data: Record<string, unknown>) => void;
  onError?: (detail: string) => void;
};

export async function postSse(path: string, init: RequestInit, handlers: SseHandlers) {
  const token = getToken();
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const res = await fetch(path, { ...init, headers });
  if (!res.ok || !res.body) {
    let detail = "درخواست ناموفق بود";
    try {
      const data = await res.json();
      detail = data.detail || detail;
    } catch {
      /* ignore */
    }
    handlers.onError?.(typeof detail === "string" ? detail : "درخواست ناموفق بود");
    return;
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buf = "";

  async function processBlock(block: string) {
    let event = "message";
    let dataLine = "";
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      if (line.startsWith("data:")) dataLine += line.slice(5).trim();
    }
    if (!dataLine) return;
    const data = JSON.parse(dataLine);
    if (event === "progress") await handlers.onProgress?.(data);
    else if (event === "done") await handlers.onDone?.(data);
    else if (event === "error") await handlers.onError?.(data.detail || "خطای عامل");
  }

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += decoder.decode(value, { stream: true }).replace(/\r\n/g, "\n");
    const parts = buf.split("\n\n");
    buf = parts.pop() || "";
    for (const block of parts) {
      await processBlock(block);
    }
  }
  buf += decoder.decode().replace(/\r\n/g, "\n");
  if (buf.trim()) {
    for (const block of buf.split("\n\n")) {
      if (block.trim()) await processBlock(block);
    }
  }
}
