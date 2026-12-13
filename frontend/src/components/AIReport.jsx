import { useState } from 'react'
import { AI_DECISIONS } from '../labels'

// Shows the AI verification report next to the original document (US-09, US-10, US-14).

export function AIBadge({ decision }) {
  if (!decision) return <span className="muted small">–</span>
  const d = AI_DECISIONS[decision] ?? { label: decision, tone: 'neutral' }
  return <span className={`badge badge-${d.tone}`}>{d.label}</span>
}

const CHECK_ICON = { pass: '✓', fail: '✗', unclear: '?' }

function SourceChips({ ids, onShow }) {
  if (!ids?.length) return <span className="muted small">no source</span>
  return ids.map((id) => (
    <button key={id} type="button" className="chip" onClick={() => onShow(id)} title="Show the source passage">
      {id}
    </button>
  ))
}

function FieldsTable({ fields }) {
  const rows = Object.entries(fields || {})
  if (!rows.length) return null
  return (
    <details className="ai-section">
      <summary>Extracted fields ({rows.filter(([, f]) => f.value).length} of {rows.length} found)</summary>
      <table className="kv">
        <tbody>
          {rows.map(([name, f]) => (
            <tr key={name}>
              <th>{name.replaceAll('_', ' ')}</th>
              <td>
                {f.value ?? <span className="muted">not found</span>}
                {f.evidence && <div className="muted small">“{f.evidence}”</div>}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  )
}

export function AIReport({ report, onReverify, busy }) {
  const [open, setOpen] = useState(null)
  if (report.status === 'failed') {
    return (
      <div className="placeholder">
        <p>
          <b>AI check not available.</b> {report.summary}
        </p>
        {report.warnings?.map((w) => (
          <p key={w} className="muted small">
            {w}
          </p>
        ))}
        {onReverify && (
          <button className="btn btn-small" onClick={onReverify} disabled={busy}>
            Run the AI check again
          </button>
        )}
      </div>
    )
  }
  const sources = report.sources || []
  const shown = sources.find((s) => s.id === open)
  const meta = report.meta || {}
  return (
    <div className="ai-report">
      <div className="ai-head">
        <AIBadge decision={report.decision} />
        <span className="ai-conf">
          Confidence <b>{Math.round(report.confidence)}</b>
          <span className="muted small"> / 100 (threshold {report.threshold})</span>
        </span>
      </div>
      <p className="ai-summary">{report.summary}</p>
      {report.type_mismatch && (
        <p className="note">
          The applicant selected <b>{report.declared_type?.replaceAll('_', ' ')}</b>, but the document looks like a{' '}
          <b>{report.predicted_type?.replaceAll('_', ' ')}</b>.
        </p>
      )}

      <ul className="checks">
        {report.checks?.map((c) => (
          <li key={c.name} className={`check check-${c.status}`}>
            <span className="check-icon" aria-label={c.status}>
              {CHECK_ICON[c.status] ?? '?'}
            </span>
            <div>
              <b>{c.label}</b>
              {c.origin === 'llm' && <span className="muted small"> · AI observation</span>}
              <div className="small">{c.detail}</div>
              <div className="chips">
                <SourceChips ids={c.sources} onShow={(id) => setOpen(open === id ? null : id)} />
              </div>
            </div>
          </li>
        ))}
      </ul>

      {shown && (
        <blockquote className="source-box">
          <div className="small">
            <b>[{shown.id}]</b> {shown.citation}
          </div>
          <p>{shown.text}</p>
        </blockquote>
      )}

      {(report.suspicious_signs?.length > 0 || report.warnings?.length > 0) && (
        <div className="ai-section">
          <b className="small">Warnings</b>
          <ul className="small warn-list">
            {[...(report.suspicious_signs || []), ...(report.warnings || [])].map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <FieldsTable fields={report.fields} />

      <details className="ai-section">
        <summary>All sources ({sources.length})</summary>
        <ol className="sources">
          {sources.map((s) => (
            <li key={s.id}>
              <b>{s.id}</b> {s.citation} <span className="muted small">score {s.score}</span>
              <p className="small">{s.text}</p>
            </li>
          ))}
        </ol>
      </details>

      <p className="muted small ai-meta">
        {meta.provider}/{meta.model} · prompts {meta.prompt_version} · top-k {meta.top_k} ·{' '}
        {report.extraction?.method} · {(meta.total_ms / 1000).toFixed(1)} s
        {onReverify && (
          <>
            {' · '}
            <button className="linkish" onClick={onReverify} disabled={busy}>
              run again
            </button>
          </>
        )}
      </p>
    </div>
  )
}
