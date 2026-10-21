export interface SseEvent {
  event: string
  data: unknown
}

/** Parse one SSE block ("event: x\ndata: {...}") into an event, or null if malformed. */
export function parseSseBlock(block: string): SseEvent | null {
  let event = 'message'
  const dataLines: string[] = []
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim()
    else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
  }
  if (dataLines.length === 0) return null
  try {
    return { event, data: JSON.parse(dataLines.join('\n')) }
  } catch {
    return null
  }
}

/** Incrementally split a text stream into complete SSE events. */
export function createSseParser(): (chunk: string) => SseEvent[] {
  let buffer = ''
  return (chunk) => {
    buffer += chunk
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() ?? ''
    return blocks.flatMap((block) => {
      const parsed = parseSseBlock(block)
      return parsed ? [parsed] : []
    })
  }
}
