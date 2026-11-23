import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import * as api from './api'
import type { ChatResult } from './types'

vi.mock('./api')

const result: ChatResult = {
  thread_id: 't1',
  reply: 'Tests passed in the sandbox.',
  route: 'code',
  route_reason: 'code',
  insights: [],
  wireframe: null,
  files: { 'slugger.py': 'def slugify(): ...' },
  build: { passed: true, output: 'OK', attempts: 2, command: 'python -m unittest' },
}

beforeEach(() => {
  vi.mocked(api.getHealth).mockResolvedValue({
    status: 'ok',
    llm_configured: true,
    demo_mode: false,
    model: 'grok-4',
    llm_local: false,
    memory_backend: 'memory',
    docker_available: true,
  })
})

describe('App', () => {
  it('sends the prompt, shows agent steps, and renders the final answer with code', async () => {
    vi.mocked(api.streamChat).mockImplementation(async (_request, handlers) => {
      handlers.onStart?.('t1')
      handlers.onStep?.({ node: 'supervisor', detail: 'Routed to code' })
      handlers.onFinal?.(result)
    })

    render(<App />)
    await userEvent.type(screen.getByLabelText('Message'), 'Write a slugify function')
    await userEvent.click(screen.getByRole('button', { name: /send/i }))

    expect(await screen.findByText('Tests passed in the sandbox.')).toBeInTheDocument()
    expect(screen.getByText(/Supervisor: Routed to code/)).toBeInTheDocument()
    expect(screen.getByText(/Tests passed after 2 sandbox run/)).toBeInTheDocument()
    expect(screen.getByRole('tab', { name: 'slugger.py' })).toBeInTheDocument()
    expect(api.streamChat).toHaveBeenCalledWith(
      expect.objectContaining({ message: 'Write a slugify function' }),
      expect.any(Object),
      expect.any(AbortSignal),
    )
  })

  it('sends verify=false by default and verify=true when the sandbox switch is on', async () => {
    vi.mocked(api.streamChat).mockImplementation(async (_request, handlers) => {
      handlers.onFinal?.({ ...result, route: 'advisor', build: null, files: {} })
    })
    render(<App />)
    await userEvent.type(screen.getByLabelText('Message'), 'one{Enter}')
    await waitFor(() => expect(api.streamChat).toHaveBeenCalledTimes(1))
    expect(vi.mocked(api.streamChat).mock.calls[0][0]).toMatchObject({ verify: false })

    await userEvent.click(screen.getByRole('switch'))
    await userEvent.type(screen.getByLabelText('Message'), 'two{Enter}')
    await waitFor(() => expect(api.streamChat).toHaveBeenCalledTimes(2))
    expect(vi.mocked(api.streamChat).mock.calls[1][0]).toMatchObject({ verify: true })
  })

  it('reuses the thread id on the next message', async () => {
    vi.mocked(api.streamChat).mockImplementation(async (_request, handlers) => {
      handlers.onStart?.('t1')
      handlers.onFinal?.({ ...result, route: 'advisor', build: null, files: {} })
    })
    render(<App />)
    const input = screen.getByLabelText('Message')
    await userEvent.type(input, 'first{Enter}')
    await screen.findByText('Tests passed in the sandbox.')
    await userEvent.type(input, 'second{Enter}')

    await waitFor(() => expect(api.streamChat).toHaveBeenCalledTimes(2))
    expect(vi.mocked(api.streamChat).mock.calls[1][0]).toMatchObject({
      message: 'second',
      thread_id: 't1',
    })
  })

  it('shows a clear error when the backend reports a missing API key', async () => {
    vi.mocked(api.streamChat).mockImplementation(async (_request, handlers) => {
      handlers.onError?.('No LLM API key is set.', 'missing_api_key')
    })
    render(<App />)
    await userEvent.type(screen.getByLabelText('Message'), 'hello{Enter}')
    expect(await screen.findByText('No LLM API key is set.')).toBeInTheDocument()
  })

  it('shows a connection error when the API is unreachable', async () => {
    vi.mocked(api.streamChat).mockRejectedValue(new TypeError('Failed to fetch'))
    render(<App />)
    await userEvent.type(screen.getByLabelText('Message'), 'hello{Enter}')
    expect(await screen.findByText(/Could not reach the Mr.Agent API/)).toBeInTheDocument()
  })
})
