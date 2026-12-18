import { relayFromBackend } from "@/app/lib/backend";

export async function POST(request: Request) {
  const response = await relayFromBackend("/api/chat/stream", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
    signal: request.signal,
  });
  // Keep proxies from buffering or transforming the event stream.
  if (response.ok) response.headers.set("Cache-Control", "no-cache, no-transform");
  return response;
}
