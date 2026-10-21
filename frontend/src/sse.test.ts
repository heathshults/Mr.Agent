import { describe, expect, it } from 'vitest'
import { createSseParser, parseSseBlock } from './sse'

describe('parseSseBlock', () => {
  it('parses event name and JSON data', () => {
    expect(parseSseBlock('event: step\ndata: {"node":"intake"}')).toEqual({
      event: 'step',
      data: { node: 'intake' },
    })
  })

  it('returns null for malformed or empty blocks', () => {
    expect(parseSseBlock('event: step')).toBeNull()
    expect(parseSseBlock('event: step\ndata: not-json')).toBeNull()
  })
})

describe('createSseParser', () => {
  it('reassembles events split across chunks', () => {
    const parse = createSseParser()
    expect(parse('event: step\ndata: {"a":')).toEqual([])
    const events = parse('1}\n\nevent: final\ndata: {"b":2}\n\n')
    expect(events).toEqual([
      { event: 'step', data: { a: 1 } },
      { event: 'final', data: { b: 2 } },
    ])
  })
})
