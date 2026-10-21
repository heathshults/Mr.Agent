import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import WireframePreview from './WireframePreview'

describe('WireframePreview', () => {
  it('renders known MUI components from the spec', () => {
    render(
      <WireframePreview
        root={{
          component: 'Card',
          props: {},
          children: [
            { component: 'Typography', props: { variant: 'h5' }, text: 'Sign in', children: [] },
            { component: 'Button', props: { variant: 'contained' }, text: 'Continue', children: [] },
          ],
        }}
      />,
    )
    expect(screen.getByText('Sign in')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Continue' })).toBeInTheDocument()
  })

  it('renders FormControlLabel as a labelled control', () => {
    render(
      <WireframePreview
        root={{
          component: 'FormControlLabel',
          props: {},
          text: 'Dark mode',
          children: [{ component: 'Switch', props: {}, children: [] }],
        }}
      />,
    )
    expect(screen.getByText('Dark mode')).toBeInTheDocument()
    expect(screen.getByRole('switch')).toBeInTheDocument()
    expect(screen.queryByText('<FormControlLabel>')).not.toBeInTheDocument()
  })

  it('renders unknown components as inert placeholders', () => {
    render(
      <WireframePreview
        root={{ component: 'EvilWidget', props: {}, text: 'hello', children: [] }}
      />,
    )
    expect(screen.getByText('<EvilWidget>')).toBeInTheDocument()
  })

  it('drops non-allow-listed props such as handlers and raw HTML', () => {
    render(
      <WireframePreview
        root={{
          component: 'Button',
          props: { onClick: 'alert(1)', dangerouslySetInnerHTML: 'x', variant: 'outlined' },
          text: 'Safe',
          children: [],
        }}
      />,
    )
    const button = screen.getByRole('button', { name: 'Safe' })
    expect(button).not.toHaveAttribute('onclick')
    expect(button.innerHTML).toContain('Safe')
  })
})
