import { act, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import MrAgentUI from './MrAgentUI'
import * as api from '../lib/api'
import type { ChatResult, StreamHandlers } from '../types'

vi.mock('../lib/api')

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
  it('updates the progress indicator as steps complete and removes it when finished', async () => {
    let handlers: StreamHandlers = {}
    let finish = () => {}
    vi.mocked(api.streamChat).mockImplementation((_request, callbacks) => {
      handlers = callbacks
      return new Promise<void>((resolve) => { finish = resolve })
    })

    render(<MrAgentUI />)
    await userEvent.type(screen.getByLabelText('Message'), 'hello{Enter}')
    expect(screen.getByRole('progressbar', { name: 'Agent working' })).toBeInTheDocument()
    expect(screen.getByText('Starting agent...')).toBeInTheDocument()

    act(() => handlers.onStep?.({ node: 'intake' }))
    expect(screen.getByText('Memory completed. Working on the next step...')).toBeInTheDocument()
    act(() => handlers.onStep?.({ node: 'supervisor', detail: 'Routed to code' }))
    expect(screen.getByText('Supervisor completed. Working on the next step...')).toBeInTheDocument()
    expect(screen.getByText(/Supervisor: Routed to code/)).toBeInTheDocument()

    await act(async () => {
      handlers.onFinal?.(result)
      finish()
    })
    expect(screen.queryByRole('progressbar', { name: 'Agent working' })).not.toBeInTheDocument()
  })

  it('sends the prompt, shows agent steps, and renders the final answer with code', async () => {
    vi.mocked(api.streamChat).mockImplementation(async (_request, handlers) => {
      handlers.onStart?.('t1')
      handlers.onStep?.({ node: 'supervisor', detail: 'Routed to code' })
      handlers.onFinal?.(result)
    })

    render(<MrAgentUI />)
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
    render(<MrAgentUI />)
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
    render(<MrAgentUI />)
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
    render(<MrAgentUI />)
    await userEvent.type(screen.getByLabelText('Message'), 'hello{Enter}')
    expect(await screen.findByText('No LLM API key is set.')).toBeInTheDocument()
    expect(screen.queryByRole('progressbar', { name: 'Agent working' })).not.toBeInTheDocument()
  })

  it('lets the user choose a framework and package the displayed response', async () => {
    const reply = '**src/App.jsx**\n```jsx\nexport default function App() { return <div>Hi</div> }\n```'
    vi.mocked(api.streamChat).mockImplementation(async (_request, handlers) => {
      handlers.onFinal?.({ ...result, reply, build: null, files: {} })
    })
    vi.mocked(api.downloadWebPackage).mockResolvedValue()
    render(<MrAgentUI />)
    await userEvent.type(screen.getByLabelText('Message'), 'Build an app{Enter}')
    const select = await screen.findByLabelText('Package as Standard HTML, React or Next.js')
    const button = screen.getByRole('button', { name: 'Package this code' })
    expect(button).toBeDisabled()
    await userEvent.selectOptions(select, 'react')
    await userEvent.click(button)
    await waitFor(() => expect(api.downloadWebPackage).toHaveBeenCalledWith(reply, 'react'))
  })

  it('preselects Next.js from the request and displays packaging errors', async () => {
    vi.mocked(api.streamChat).mockImplementation(async (_request, handlers) => {
      handlers.onFinal?.({ ...result, reply: 'Generated code', build: null, files: {} })
    })
    vi.mocked(api.downloadWebPackage).mockRejectedValue(new Error('No named files'))
    render(<MrAgentUI />)
    await userEvent.type(screen.getByLabelText('Message'), 'Build a Next.js app{Enter}')
    const select = await screen.findByLabelText('Package as Standard HTML, React or Next.js')
    expect(select).toHaveValue('next')
    await userEvent.click(screen.getByRole('button', { name: 'Package this code' }))
    expect(await screen.findByText('No named files')).toBeInTheDocument()
  })

  it('shows a connection error when the API is unreachable', async () => {
    vi.mocked(api.streamChat).mockRejectedValue(new TypeError('Failed to fetch'))
    render(<MrAgentUI />)
    await userEvent.type(screen.getByLabelText('Message'), 'hello{Enter}')
    expect(await screen.findByText(/Could not reach the Mr.Agent API/)).toBeInTheDocument()
  })
})
