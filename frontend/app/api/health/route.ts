import { relayFromBackend } from "@/app/lib/backend";

export async function GET(request: Request) {
  return relayFromBackend("/api/health", { signal: request.signal });
}
