import { afterEach, describe, expect, it, vi } from 'vitest'
import { downloadWebPackage, getHealth, streamChat } from './api'

afterEach(() => {
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

describe('API diagnostics', () => {
  it('logs HTTP failures without logging response contents', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {})
    vi.spyOn(console, 'info').mockImplementation(() => {})
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('private response', { status: 503 })))

    await expect(getHealth()).rejects.toThrow('Health check failed (503)')
    expect(error).toHaveBeenCalledWith('[api] health failed', expect.objectContaining({ status: 503 }))
    expect(JSON.stringify(error.mock.calls)).not.toContain('private response')
  })

  it('logs streamed agent errors without logging the prompt or error message', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {})
    const info = vi.spyOn(console, 'info').mockImplementation(() => {})
    const onError = vi.fn()
    const body = 'event: error\ndata: {"code":"agent_failed","message":"private detail"}\n\n'
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(body)))

    await streamChat({ message: 'private prompt' }, { onError })

    expect(onError).toHaveBeenCalledWith('private detail', 'agent_failed')
    expect(error).toHaveBeenCalledWith('[api] chat stream reported an error', { code: 'agent_failed' })
    expect(JSON.stringify([...info.mock.calls, ...error.mock.calls])).not.toMatch(/private/)
  })

  it('logs network errors and preserves the original error', async () => {
    const error = vi.spyOn(console, 'error').mockImplementation(() => {})
    vi.spyOn(console, 'info').mockImplementation(() => {})
    const failure = new TypeError('private network detail')
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(failure))

    await expect(getHealth()).rejects.toBe(failure)
    expect(error).toHaveBeenCalledWith(
      '[api] health network error',
      expect.objectContaining({ errorType: 'TypeError' }),
    )
    expect(JSON.stringify(error.mock.calls)).not.toContain('private network detail')
  })

  it('sends the selected response and surfaces packaging validation errors', async () => {
    vi.spyOn(console, 'info').mockImplementation(() => {})
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const fetch = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ detail: 'Missing local import' }), { status: 422 }),
    )
    vi.stubGlobal('fetch', fetch)
    await expect(downloadWebPackage('**src/App.jsx**', 'react')).rejects.toThrow('Missing local import')
    expect(fetch).toHaveBeenCalledWith(
      '/api/package/web',
      expect.objectContaining({
        method: 'POST',
        body: JSON.stringify({ reply: '**src/App.jsx**', framework: 'react' }),
      }),
    )
  })
})
