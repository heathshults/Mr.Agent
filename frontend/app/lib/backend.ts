export const BACKEND_URL = process.env.BACKEND_API_URL || "http://localhost:8000";

const FORWARDED_HEADERS = ["content-type", "content-disposition", "cache-control"];

/** Call the FastAPI backend and relay status, body and download headers unchanged. */
export async function relayFromBackend(
  path: string,
  init: RequestInit,
): Promise<Response> {
  try {
    const upstream = await fetch(`${BACKEND_URL}${path}`, {
      ...init,
      cache: "no-store",
    });
    const headers = new Headers();
    for (const name of FORWARDED_HEADERS) {
      const value = upstream.headers.get(name);
      if (value) headers.set(name, value);
    }
    return new Response(upstream.body, { status: upstream.status, headers });
  } catch {
    return Response.json(
      { detail: "The backend is unreachable." },
      { status: 502 },
    );
  }
}
