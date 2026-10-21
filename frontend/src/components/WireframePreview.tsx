import AppBar from '@mui/material/AppBar'
import Alert from '@mui/material/Alert'
import Avatar from '@mui/material/Avatar'
import Box from '@mui/material/Box'
import Button from '@mui/material/Button'
import Card from '@mui/material/Card'
import CardContent from '@mui/material/CardContent'
import Checkbox from '@mui/material/Checkbox'
import Chip from '@mui/material/Chip'
import Container from '@mui/material/Container'
import Divider from '@mui/material/Divider'
import Paper from '@mui/material/Paper'
import Stack from '@mui/material/Stack'
import Switch from '@mui/material/Switch'
import TextField from '@mui/material/TextField'
import Toolbar from '@mui/material/Toolbar'
import Typography from '@mui/material/Typography'
import type { ElementType, ReactNode } from 'react'
import type { UINode } from '../types'

// The spec comes from an LLM, so only known components and plain presentational props render.
const COMPONENTS: Record<string, ElementType> = {
  Alert, Avatar, AppBar, Box, Button, Card, CardContent, Checkbox, Chip, Container, Divider,
  Paper, Stack, Switch, TextField, Toolbar, Typography,
}
const LAYOUT_ALIASES = new Set(['Grid', 'Row', 'Column'])
const ALLOWED_PROPS = new Set([
  'variant', 'color', 'size', 'spacing', 'direction', 'fullWidth', 'type', 'maxWidth',
  'severity', 'elevation', 'gutterBottom', 'align', 'placeholder', 'position', 'multiline',
  'rows', 'label',
])
const MAX_DEPTH = 12

type Props = Record<string, string | number | boolean>

function safeProps(props: UINode['props']): Props {
  return Object.fromEntries(
    Object.entries(props ?? {}).filter(
      ([key, value]) =>
        ALLOWED_PROPS.has(key) && ['string', 'number', 'boolean'].includes(typeof value),
    ),
  )
}

function renderChildren(node: UINode, depth: number): ReactNode[] {
  return (node.children ?? []).map((child, index) => renderNode(child, depth + 1, index))
}

function renderNode(node: UINode, depth = 0, key: number = 0): ReactNode {
  if (depth > MAX_DEPTH) return null
  const name = node.component
  const props = safeProps(node.props)

  if (name === 'TextField') {
    return <TextField key={key} size="small" {...props} label={node.text ?? props.label} />
  }
  if (name === 'Divider') return <Divider key={key} />
  if (name === 'FormControlLabel') {
    const [control] = node.children ?? []
    return (
      <Box key={key}>
        <Stack direction="row" sx={{ alignItems: 'center' }}>
          {control ? renderNode(control, depth + 1) : null}
          <Typography variant="body2">{node.text ?? props.label}</Typography>
        </Stack>
      </Box>
    )
  }
  if (name === 'Checkbox' || name === 'Switch') {
    const Control = COMPONENTS[name]
    return (
      <Stack key={key} direction="row" sx={{ alignItems: 'center' }}>
        <Control />
        <Typography variant="body2">{node.text}</Typography>
      </Stack>
    )
  }
  if (LAYOUT_ALIASES.has(name)) {
    return (
      <Stack key={key} direction="row" useFlexGap spacing={Number(props.spacing ?? 2)} sx={{ flexWrap: 'wrap' }}>
        {node.text}
        {renderChildren(node, depth)}
      </Stack>
    )
  }

  if (name === 'Card') {
    return (
      <Card key={key} {...props} sx={{ p: 2 }}>
        {node.text}
        {renderChildren(node, depth)}
      </Card>
    )
  }

  const Component = COMPONENTS[name]
  if (!Component) {
    return (
      <Box key={key} sx={{ border: '1px dashed', borderColor: 'divider', p: 1, borderRadius: 1 }}>
        <Typography variant="caption" color="text.secondary">{`<${name}>`}</Typography>
        {node.text}
        {renderChildren(node, depth)}
      </Box>
    )
  }
  return (
    <Component key={key} {...props}>
      {node.text}
      {renderChildren(node, depth)}
    </Component>
  )
}

export default function WireframePreview({ root }: { root: UINode }) {
  return (
    <Paper variant="outlined" sx={{ p: 2, bgcolor: 'background.default' }} data-testid="wireframe-preview">
      <Box sx={{ pointerEvents: 'none' }}>{renderNode(root)}</Box>
    </Paper>
  )
}
