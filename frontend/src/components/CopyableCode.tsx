import ContentCopyIcon from '@mui/icons-material/ContentCopy'
import Box from '@mui/material/Box'
import IconButton from '@mui/material/IconButton'
import Tooltip from '@mui/material/Tooltip'
import { useState, type ComponentPropsWithoutRef } from 'react'

function textOf(node: unknown): string {
  if (typeof node === 'string') return node
  if (Array.isArray(node)) return node.map(textOf).join('')
  if (node && typeof node === 'object' && 'props' in node) {
    return textOf((node as { props: { children?: unknown } }).props.children)
  }
  return ''
}

/** A markdown code block with a copy-to-clipboard button. */
export default function CopyableCode({ children, ...rest }: ComponentPropsWithoutRef<'pre'>) {
  const [copied, setCopied] = useState(false)

  const copy = async () => {
    await navigator.clipboard.writeText(textOf(children).replace(/\n$/, ''))
    setCopied(true)
    setTimeout(() => setCopied(false), 1500)
  }

  return (
    <Box sx={{ position: 'relative' }}>
      <Tooltip title={copied ? 'Copied' : 'Copy code'}>
        <IconButton
          size="small"
          aria-label="Copy code"
          onClick={() => void copy()}
          sx={{ position: 'absolute', top: 6, right: 6, color: 'grey.400' }}
        >
          <ContentCopyIcon fontSize="inherit" />
        </IconButton>
      </Tooltip>
      <Box
        component="pre"
        {...rest}
        sx={{ m: 0, p: 2, pr: 5, overflow: 'auto', fontSize: 13, bgcolor: 'grey.900', color: 'grey.100', borderRadius: 1 }}
      >
        {children}
      </Box>
    </Box>
  )
}
