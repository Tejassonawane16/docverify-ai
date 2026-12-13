import { fireEvent, render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { AIBadge, AIReport } from './AIReport'

const report = {
  status: 'completed',
  decision: 'rejected',
  confidence: 88,
  threshold: 70,
  summary: 'The IELTS certificate has expired [S1].',
  type_mismatch: false,
  checks: [
    { name: 'certificate_valid', label: 'Test taken within 2 years', status: 'fail', detail: 'EXPIRED', sources: ['S1'], origin: 'rule' },
    { name: 'test_accepted', label: 'Accepted language test', status: 'pass', detail: 'IELTS', sources: [], origin: 'rule' },
  ],
  sources: [{ id: 'S1', citation: 'English language requirements (v3.0), Validity', text: 'Results are valid for two years.', score: 0.8 }],
  fields: { test_date: { value: '2023-05-10', evidence: 'Test date: 10 May 2023' } },
  warnings: [],
  suspicious_signs: [],
  extraction: { method: 'pdf-text' },
  meta: { provider: 'ollama', model: 'llama3.2:3b', prompt_version: 'v1', top_k: 4, total_ms: 4200 },
}

describe('AIReport', () => {
  it('shows decision, confidence, checks and opens a cited source', () => {
    render(<AIReport report={report} />)
    expect(screen.getByText('Rejected')).toBeInTheDocument()
    expect(screen.getByText('88')).toBeInTheDocument()
    expect(screen.getByText('Test taken within 2 years')).toBeInTheDocument()
    expect(screen.getByText('no source')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'S1' }))
    expect(screen.getAllByText('Results are valid for two years.').length).toBeGreaterThan(0)
  })

  it('explains a failed AI run', () => {
    render(<AIReport report={{ status: 'failed', summary: 'Could not read the file.', warnings: ['timeout'] }} />)
    expect(screen.getByText(/AI check not available/)).toBeInTheDocument()
    expect(screen.getByText('timeout')).toBeInTheDocument()
  })

  it('labels AI decisions', () => {
    render(<AIBadge decision="needs_review" />)
    expect(screen.getByText('Needs review')).toBeInTheDocument()
  })
})
