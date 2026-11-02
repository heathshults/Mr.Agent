import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Chip from '@mui/material/Chip'
import CircularProgress from '@mui/material/CircularProgress'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import Markdown from 'react-markdown'
import type { ChatResult, Step } from '../types'
import CodePanel from './CodePanel'
import CopyableCode from './CopyableCode'
import WireframePreview from './WireframePreview'

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  steps?: Step[]
  result?: ChatResult
  pending?: boolean
  error?: string
}

const STEP_LABELS: Record<string, string> = {
  intake: 'Memory',
  supervisor: 'Supervisor',
  analytics_engine: 'Analytics',
  advisor_expert: 'Advisor',
  wireframe_designer: 'Designer',
  full_stack_coder: 'Coder',
  code_writer: 'Coder',
  code_runner: 'Sandbox',
  finalize: 'Finalize',
}

function StepChips({ steps, pending }: { steps: Step[]; pending?: boolean }) {
  return (
    <Stack direction="row" useFlexGap spacing={0.75} sx={{ flexWrap: 'wrap' }} aria-label="Agent steps">
      {steps.map((step, index) => (
        <Chip
          key={`${step.node}-${index}`}
          size="small"
          variant="outlined"
          color={step.passed === undefined ? 'default' : step.passed ? 'success' : 'error'}
          label={step.detail ? `${STEP_LABELS[step.node] ?? step.node}: ${step.detail}` : (STEP_LABELS[step.node] ?? step.node)}
        />
      ))}
      {pending && <CircularProgress size={18} aria-label="Working" />}
    </Stack>
  )
}

export default function ChatMessageView({ message }: { message: ChatMessage }) {
  const isUser = message.role === 'user'
  const { result } = message

  return (
    <Box sx={{ display: 'flex', justifyContent: isUser ? 'flex-end' : 'flex-start' }}>
      <Paper
        elevation={0}
        sx={{
          p: 2,
          maxWidth: isUser ? '80%' : '100%',
          width: isUser ? 'auto' : '100%',
          bgcolor: isUser ? 'primary.main' : 'background.paper',
          color: isUser ? 'primary.contrastText' : 'text.primary',
          border: isUser ? 0 : 1,
          borderColor: 'divider',
        }}
      >
        <Stack spacing={1.5}>
          {isUser ? (
            <Typography sx={{ whiteSpace: 'pre-wrap' }}>{message.content}</Typography>
          ) : (
            <>
              {message.steps && message.steps.length > 0 && (
                <StepChips steps={message.steps} pending={message.pending} />
              )}
              {message.pending && !message.steps?.length && <CircularProgress size={18} aria-label="Working" />}
              {message.content && (
                <Box sx={{ '& p': { m: 0 }, '& p + p': { mt: 1 }, '& pre': { my: 1 } }}>
                  <Markdown components={{ pre: CopyableCode }}>{message.content}</Markdown>
                </Box>
              )}
              {result && result.insights.length > 0 && (
                <Alert severity="info" icon={false}>
                  <Typography variant="subtitle2">Insights</Typography>
                  <ul style={{ margin: 0, paddingLeft: 18 }}>
                    {result.insights.map((insight) => (
                      <li key={insight}>{insight}</li>
                    ))}
                  </ul>
                </Alert>
              )}
              {result?.wireframe && (
                <Stack spacing={1}>
                  <Typography variant="subtitle2">Wireframe preview</Typography>
                  <WireframePreview root={result.wireframe.root} />
                </Stack>
              )}
              {result && result.route === 'code' && result.build && (
                <CodePanel files={result.files} build={result.build} threadId={result.thread_id} />
              )}
              {message.error && <Alert severity="error">{message.error}</Alert>}
            </>
          )}
        </Stack>
      </Paper>
    </Box>
  )
}
