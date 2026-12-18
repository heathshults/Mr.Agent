import { createSseParser } from "../sse";
import type {
  ChatRequest,
  ChatResult,
  Health,
  Step,
  StreamHandlers,
  WebFramework,
} from "../types";

async function loggedFetch(
  operation: string,
  url: string,
  init?: RequestInit,
): Promise<Response> {
  const started = performance.now();
  console.info(`[api] ${operation} started`);
  try {
    const response = await fetch(url, init);
    const elapsed = Math.round(performance.now() - started);
    if (response.ok) {
      console.info(`[api] ${operation} responded`, {
        status: response.status,
        elapsedMs: elapsed,
      });
    } else {
      console.error(`[api] ${operation} failed`, {
        status: response.status,
        elapsedMs: elapsed,
      });
    }
    return response;
  } catch (error) {
    const elapsed = Math.round(performance.now() - started);
    if (init?.signal?.aborted) {
      console.info(`[api] ${operation} cancelled`, { elapsedMs: elapsed });
    } else {
      console.error(`[api] ${operation} network error`, {
        elapsedMs: elapsed,
        errorType: error instanceof Error ? error.name : "unknown",
      });
    }
    throw error;
  }
}

/** Best available message from a failed response; FastAPI sends `detail` as a string or a list. */
async function failureMessage(response: Response, fallback: string): Promise<string> {
  const body: unknown = await response.json().catch(() => null);
  const detail =
    body && typeof body === "object" && "detail" in body ? body.detail : null;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail[0]?.msg) return `Invalid request: ${detail[0].msg}`;
  return fallback;
}

export async function getHealth(signal?: AbortSignal): Promise<Health> {
  const response = await loggedFetch("health", "/api/health", { signal });
  if (!response.ok) throw new Error(`Health check failed (${response.status})`);
  return (await response.json()) as Health;
}

/** POST a chat message and dispatch server-sent events to the handlers as they arrive. */
export async function streamChat(
  request: ChatRequest,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await loggedFetch("chat stream", "/api/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
    signal,
  });
  if (!response.ok || !response.body) {
    throw new Error(
      await failureMessage(response, `Request failed (${response.status})`),
    );
  }

  const parse = createSseParser();
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      for (const { event, data } of parse(
        decoder.decode(value, { stream: true }),
      )) {
        if (event === "start")
          handlers.onStart?.((data as { thread_id: string }).thread_id);
        else if (event === "step") {
          const step = data as Step;
          console.info("[api] agent step", { node: step.node });
          handlers.onStep?.(step);
        } else if (event === "final") {
          console.info("[api] chat stream completed");
          handlers.onFinal?.(data as ChatResult);
        } else if (event === "error") {
          const { message, code } = data as { message: string; code?: string };
          console.error("[api] chat stream reported an error", { code });
          handlers.onError?.(message, code);
        }
      }
    }
  } catch (error) {
    if (signal?.aborted) {
      console.info("[api] chat stream cancelled");
    } else {
      console.error("[api] chat stream interrupted", {
        errorType: error instanceof Error ? error.name : "unknown",
      });
    }
    throw error;
  }
}

async function savePackage(response: Response): Promise<void> {
  if (!response.ok) {
    throw new Error(
      await failureMessage(response, `Packaging failed (${response.status})`),
    );
  }
  const disposition = response.headers.get("Content-Disposition") ?? "";
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? "project.zip";
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

/** Download the verified project for a thread as a zip file. */
export async function downloadPackage(threadId: string): Promise<void> {
  const response = await loggedFetch(
    "package download",
    `/api/threads/${encodeURIComponent(threadId)}/package`,
  );
  await savePackage(response);
}

/** Package the specific displayed response, independently of later thread messages. */
export async function downloadWebPackage(
  reply: string,
  framework: WebFramework,
): Promise<void> {
  const response = await loggedFetch(
    "web package download",
    "/api/package/web",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ reply, framework }),
    },
  );
  await savePackage(response);
}
