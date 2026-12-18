export type Route = 'advisor' | 'design' | 'code' | 'clarify' | 'out_of_scope'
export type WebFramework = 'html' | 'react' | 'next'

export interface UINode {
  component: string
  props: Record<string, string | number | boolean>
  text?: string | null
  children: UINode[]
}

export interface Wireframe {
  title: string
  description: string
  root: UINode
}

export interface BuildResult {
  passed: boolean
  output: string
  attempts: number
  command: string
}

export interface ChatResult {
  thread_id: string
  reply: string
  route: Route | ''
  route_reason: string
  insights: string[]
  wireframe: Wireframe | null
  files: Record<string, string>
  build: BuildResult | null
}

export interface Step {
  node: string
  detail?: string
  passed?: boolean
}

export interface Health {
  status: string
  llm_configured: boolean
  demo_mode: boolean
  model: string
  llm_local: boolean
  memory_backend: string
  docker_available: boolean
}

export interface ChatRequest {
  message: string
  thread_id?: string
  user_id?: string
  project_id?: string
  verify?: boolean
}

export interface StreamHandlers {
  onStart?: (threadId: string) => void
  onStep?: (step: Step) => void
  onFinal?: (result: ChatResult) => void
  onError?: (message: string, code?: string) => void
}
