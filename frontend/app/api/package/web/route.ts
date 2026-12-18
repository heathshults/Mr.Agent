import { relayFromBackend } from "@/app/lib/backend";

export async function POST(request: Request) {
  return relayFromBackend("/api/package/web", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: await request.text(),
    signal: request.signal,
  });
}
