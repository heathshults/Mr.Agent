import Alert from '@mui/material/Alert'
import Button from '@mui/material/Button'
import FormControl from '@mui/material/FormControl'
import InputLabel from '@mui/material/InputLabel'
import NativeSelect from '@mui/material/NativeSelect'
import Stack from '@mui/material/Stack'
import Typography from '@mui/material/Typography'
import { useId, useState } from 'react'
import { downloadWebPackage } from '../lib/api'
import type { WebFramework } from '../types'

function requestedFramework(request: string): WebFramework | '' {
  const next = /\bnext(?:\.js|js)\b/i.test(request)
  const react = /\breact\b/i.test(request)
  if (next) return 'next'
  if (react && !next) return 'react'
  if (!next && !react && /\bhtml\b/i.test(request)) return 'html'
  return ''
}

export default function WebPackage({ reply, request }: { reply: string; request: string }) {
  const selectId = useId()
  const [framework, setFramework] = useState<WebFramework | ''>(() => requestedFramework(request))
  const [packaging, setPackaging] = useState(false)
  const [error, setError] = useState('')

  const download = async () => {
    if (!framework) return
    setPackaging(true)
    setError('')
    try {
      await downloadWebPackage(reply, framework)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'Packaging failed')
    } finally {
      setPackaging(false)
    }
  }

  return (
    <Stack spacing={1} sx={{ alignItems: 'flex-start' }}>
      <FormControl>
        <InputLabel htmlFor={selectId} shrink>Package as Standard HTML, React or Next.js</InputLabel>
        <NativeSelect
          value={framework}
          onChange={(event) => {
            const value = event.target.value
            if (value === '' || value === 'html' || value === 'react' || value === 'next') {
              setFramework(value)
            }
          }}
          inputProps={{ id: selectId }}
        >
          <option value="">Choose a project type</option>
          <option value="html">Standard HTML</option>
          <option value="react">React / Vite</option>
          <option value="next">Next.js</option>
        </NativeSelect>
      </FormControl>
      <Typography variant="caption" color="text.secondary">
        Missing dependency versions generally use npm’s latest release; compatibility is not verified.
        Check PACKAGING-NOTES.md for imports needing manual review.
      </Typography>
      <Button variant="outlined" disabled={!framework || packaging} onClick={() => void download()}>
        Package this code
      </Button>
      {error && <Alert severity="error">{error}</Alert>}
    </Stack>
  )
}
