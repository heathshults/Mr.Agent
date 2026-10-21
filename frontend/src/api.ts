import { createSseParser } from './sse'
import type { ChatRequest, ChatResult, Health, Step, StreamHandlers } from './types'

export async function getHealth(signal?: AbortSignal): Promise<Health> {
  const response = await fetch('/api/health', { signal })
  if (!response.ok) throw new Error(`Health check failed (${response.status})`)
  return (await response.json()) as Health
}

/** POST a chat message and dispatch server-sent events to the handlers as they arrive. */
export async function streamChat(
  request: ChatRequest,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch('/api/chat/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
    signal,
  })
  if (!response.ok || !response.body) {
    throw new Error(`Request failed (${response.status})`)
  }

  const parse = createSseParser()
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  for (;;) {
    const { done, value } = await reader.read()
    if (done) break
    for (const { event, data } of parse(decoder.decode(value, { stream: true }))) {
      if (event === 'start') handlers.onStart?.((data as { thread_id: string }).thread_id)
      else if (event === 'step') handlers.onStep?.(data as Step)
      else if (event === 'final') handlers.onFinal?.(data as ChatResult)
      else if (event === 'error') {
        const { message, code } = data as { message: string; code?: string }
        handlers.onError?.(message, code)
      }
    }
  }
}
