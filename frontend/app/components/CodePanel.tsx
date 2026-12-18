import CheckCircleIcon from '@mui/icons-material/CheckCircle'
import DownloadIcon from '@mui/icons-material/Download'
import ErrorIcon from '@mui/icons-material/Error'
import Alert from '@mui/material/Alert'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Stack from '@mui/material/Stack'
import Tab from '@mui/material/Tab'
import Tabs from '@mui/material/Tabs'
import Typography from '@mui/material/Typography'
import { useState } from 'react'
import { downloadPackage } from '../lib/api'
import type { BuildResult } from '../types'

interface Props {
  files: Record<string, string>
  build: BuildResult | null
  threadId?: string
}

export default function CodePanel({ files, build, threadId }: Props) {
  const names = Object.keys(files)
  const [selected, setSelected] = useState(0)
  const index = Math.min(selected, names.length - 1)
  const [packaging, setPackaging] = useState(false)
  const [packageError, setPackageError] = useState('')

  const handlePackage = async () => {
    if (!threadId) return
    setPackaging(true)
    setPackageError('')
    try {
      await downloadPackage(threadId)
    } catch (error) {
      setPackageError(error instanceof Error ? error.message : 'Packaging failed')
    } finally {
      setPackaging(false)
    }
  }

  return (
    <Stack spacing={1.5} data-testid="code-panel">
      {build && (
        <Alert
          severity={build.passed ? 'success' : 'error'}
          icon={build.passed ? <CheckCircleIcon /> : <ErrorIcon />}
        >
          {build.passed ? 'Tests passed' : 'Tests failing'} after {build.attempts} sandbox run(s)
          {build.command && <code style={{ marginLeft: 8 }}>{build.command}</code>}
        </Alert>
      )}
      {names.length > 0 && (
        <Box sx={{ border: 1, borderColor: 'divider', borderRadius: 1, overflow: 'hidden' }}>
          <Tabs value={index} onChange={(_, value: number) => setSelected(value)} variant="scrollable">
            {names.map((name) => (
              <Tab key={name} label={name} />
            ))}
          </Tabs>
          <Box
            component="pre"
            sx={{ m: 0, p: 2, overflow: 'auto', fontSize: 13, bgcolor: 'grey.900', color: 'grey.100' }}
          >
            <code>{files[names[index]]}</code>
          </Box>
        </Box>
      )}
      {names.length > 0 && threadId && (
        <Box>
          <Button
            variant="outlined"
            startIcon={<DownloadIcon />}
            onClick={handlePackage}
            disabled={packaging}
          >
            Package this code
          </Button>
          {packageError && (
            <Alert severity="error" sx={{ mt: 1 }}>
              {packageError}
            </Alert>
          )}
        </Box>
      )}
      {build?.output && (
        <Box>
          <Typography variant="caption" color="text.secondary">
            Sandbox output
          </Typography>
          <Box
            component="pre"
            sx={{ m: 0, p: 1.5, overflow: 'auto', fontSize: 12, bgcolor: 'grey.100', borderRadius: 1, maxHeight: 220 }}
          >
            {build.output}
          </Box>
        </Box>
      )}
    </Stack>
  )
}
