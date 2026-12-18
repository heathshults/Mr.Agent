import { relayFromBackend } from "@/app/lib/backend";

export async function GET(
  request: Request,
  ctx: RouteContext<"/api/threads/[threadId]/package">,
) {
  const { threadId } = await ctx.params;
  return relayFromBackend(`/api/threads/${encodeURIComponent(threadId)}/package`, {
    signal: request.signal,
  });
}
