import { useCallback, useEffect, useState } from 'react'
import { api } from '../api'
import { useAuth } from '../auth'
import { Alert } from '../components/common'
import { ROLES, formatDate, statusLabel } from '../labels'

function Stats() {
  const [s, setS] = useState(null)
  useEffect(() => {
    api('/admin/stats').then(setS).catch(() => {})
  }, [])
  if (!s) return null
  const docs = Object.values(s.documents_by_status).reduce((a, b) => a + b, 0)
  const tiles = [
    ['Applicants', s.users_by_role.applicant ?? 0],
    ['Reviewers', s.users_by_role.reviewer ?? 0],
    ['Documents', docs],
    ['Decisions', s.reviews_total],
  ]
  return (
    <div className="tiles">
      {tiles.map(([label, n]) => (
        <div className="tile" key={label}>
          <span>{label}</span>
          <b>{n}</b>
        </div>
      ))}
      <div className="tile wide">
        <span>Documents by status</span>
        <p className="small">
          {Object.entries(s.documents_by_status)
            .map(([k, v]) => `${statusLabel(k)}: ${v}`)
            .join(' · ') || 'none yet'}
        </p>
      </div>
    </div>
  )
}

function CreateUser({ onCreated }) {
  const empty = { full_name: '', email: '', password: '', role: 'reviewer' }
  const [form, setForm] = useState(empty)
  const [error, setError] = useState('')
  const [ok, setOk] = useState('')
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value })
  const submit = async (e) => {
    e.preventDefault()
    setError('')
    setOk('')
    try {
      const u = await api('/admin/users', { method: 'POST', body: form })
      setOk(`${u.full_name} can now log in as ${ROLES[u.role]}.`)
      setForm(empty)
      onCreated()
    } catch (err) {
      setError(err.message)
    }
  }
  return (
    <form className="card" onSubmit={submit}>
      <h2>Create staff account</h2>
      <div className="grid-form">
        <label>
          Full name
          <input value={form.full_name} onChange={set('full_name')} required />
        </label>
        <label>
          Email
          <input type="email" value={form.email} onChange={set('email')} required />
        </label>
        <label>
          Initial password
          <input type="password" value={form.password} onChange={set('password')} required minLength={10} />
        </label>
        <label>
          Role
          <select value={form.role} onChange={set('role')}>
            <option value="reviewer">Reviewer</option>
            <option value="admin">Admin</option>
          </select>
        </label>
      </div>
      <Alert>{error}</Alert>
      <Alert kind="ok">{ok}</Alert>
      <button className="btn btn-primary">Create account</button>
    </form>
  )
}

export function AdminUsers() {
  const { user: me } = useAuth()
  const [users, setUsers] = useState([])
  const [error, setError] = useState('')
  const load = useCallback(() => {
    api('/admin/users').then(setUsers).catch((e) => setError(e.message))
  }, [])
  useEffect(load, [load])

  const update = async (id, body) => {
    setError('')
    try {
      await api(`/admin/users/${id}`, { method: 'PATCH', body })
      load()
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Users and roles</h1>
          <p className="muted">Only staff accounts can see applicants&apos; documents.</p>
        </div>
      </div>
      <Stats />
      <CreateUser onCreated={load} />
      <Alert>{error}</Alert>
      <div className="card table-card">
        <table>
          <thead>
            <tr>
              <th>Name</th>
              <th>Email</th>
              <th>Role</th>
              <th>Status</th>
              <th>Created</th>
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className={u.is_active ? '' : 'inactive'}>
                <td>{u.full_name}</td>
                <td>{u.email}</td>
                <td>
                  <select
                    value={u.role}
                    disabled={u.id === me.id}
                    onChange={(e) => update(u.id, { role: e.target.value })}
                    aria-label={`Role of ${u.full_name}`}
                  >
                    {Object.entries(ROLES).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                </td>
                <td>
                  <button
                    className="btn btn-small"
                    disabled={u.id === me.id}
                    onClick={() => update(u.id, { is_active: !u.is_active })}
                  >
                    {u.is_active ? 'Deactivate' : 'Activate'}
                  </button>
                </td>
                <td className="nowrap">{formatDate(u.created_at)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  )
}

const ACTIONS = [
  'login',
  'logout',
  'register',
  'document_upload',
  'document_new_version',
  'document_download',
  'review_decision',
  'user_created',
  'user_updated',
  'account_deleted',
]

export function AdminAudit() {
  const [filters, setFilters] = useState({ action: '', user_ref: '', date_from: '', date_to: '' })
  const [rows, setRows] = useState([])
  const [error, setError] = useState('')
  const set = (k) => (e) => setFilters({ ...filters, [k]: e.target.value })

  useEffect(() => {
    const params = new URLSearchParams()
    Object.entries(filters).forEach(([k, v]) => v && params.set(k, v))
    api(`/admin/audit?${params}`)
      .then(setRows)
      .catch((e) => setError(e.message))
  }, [filters])

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Audit log</h1>
          <p className="muted">Read-only record of logins, uploads, decisions and configuration changes.</p>
        </div>
      </div>
      <div className="toolbar">
        <select value={filters.action} onChange={set('action')} aria-label="Action">
          <option value="">All actions</option>
          {ACTIONS.map((a) => (
            <option key={a}>{a}</option>
          ))}
        </select>
        <input placeholder="User (e.g. user-3)" value={filters.user_ref} onChange={set('user_ref')} />
        <label className="inline">
          From <input type="date" value={filters.date_from} onChange={set('date_from')} />
        </label>
        <label className="inline">
          To <input type="date" value={filters.date_to} onChange={set('date_to')} />
        </label>
      </div>
      <Alert>{error}</Alert>
      <div className="card table-card">
        <table>
          <thead>
            <tr>
              <th>Time</th>
              <th>User</th>
              <th>Action</th>
              <th>Object</th>
              <th>Result</th>
              <th>Details</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td className="nowrap">{formatDate(r.timestamp)}</td>
                <td>{r.user_ref ?? '–'}</td>
                <td>
                  <code>{r.action}</code>
                </td>
                <td>{r.object_type ? `${r.object_type} #${r.object_id ?? ''}` : '–'}</td>
                <td>
                  <span className={`badge badge-${r.result === 'success' ? 'ok' : 'bad'}`}>{r.result}</span>
                </td>
                <td className="small">{r.details}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <p className="empty">No entries for these filters.</p>}
      </div>
    </>
  )
}

// ---------------------------------------------------------------- Phase 3 (US-17, US-18, US-20)

function AIConfig() {
  const [data, setData] = useState(null)
  const [error, setError] = useState('')
  useEffect(() => {
    api('/admin/ai/status')
      .then(setData)
      .catch((e) => setError(e.message))
  }, [])
  if (error) return <Alert>{`AI service: ${error}`}</Alert>
  if (!data) return null
  const c = data.config
  const rows = [
    ['LLM', `${c.llm_provider} / ${c.llm_model}`],
    ['Model status', data.status.model],
    ...(c.llm_provider === 'langflow' ? [['Langflow flow', `${c.langflow_flow} – ${data.status.langflow}`]] : []),
    ['Embeddings', `${c.embedding_provider} / ${c.embedding_model}`],
    ['Knowledge base', data.status.knowledge_base],
    ['Prompt version', `${c.prompt_version} (available: ${data.status.prompt_versions.join(', ')})`],
    ['Retrieval', `top-k ${c.top_k}, chunk size ${c.chunk_size}, overlap ${c.chunk_overlap}`],
    ['Confidence threshold', c.confidence_threshold],
  ]
  return (
    <div className="card">
      <h2>AI configuration</h2>
      <p className="muted small">
        Set with environment variables in <code>.env</code> (for example <code>LLM_PROVIDER</code>,{' '}
        <code>LLM_MODEL</code>, <code>TOP_K</code>, <code>CONFIDENCE_THRESHOLD</code>, <code>PROMPT_VERSION</code>) and
        restart the AI service. No code change is needed.
      </p>
      {c.llm_provider === 'langflow' && (
        <p className="small">
          Every LLM step runs through the Langflow flow <code>{c.langflow_flow}</code> (Chat Input → Ollama → Chat
          Output).{' '}
          <a href="http://localhost:7860" target="_blank" rel="noreferrer">
            Open the Langflow editor
          </a>
        </p>
      )}
      <table className="kv">
        <tbody>
          {rows.map(([k, v]) => (
            <tr key={k}>
              <th>{k}</th>
              <td>{String(v)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function AIStats() {
  const [s, setS] = useState(null)
  useEffect(() => {
    api('/admin/stats').then(setS).catch(() => {})
  }, [])
  if (!s) return null
  const tiles = [
    ['Checked by AI', s.ai_processed],
    ['Reviewer overrides', s.ai_override_rate == null ? '–' : `${Math.round(s.ai_override_rate * 100)} %`],
    ['Avg. processing', s.ai_avg_processing_ms == null ? '–' : `${(s.ai_avg_processing_ms / 1000).toFixed(1)} s`],
  ]
  return (
    <div className="tiles">
      {tiles.map(([label, n]) => (
        <div className="tile" key={label}>
          <span>{label}</span>
          <b>{n}</b>
        </div>
      ))}
      <div className="tile wide">
        <span>AI recommendations</span>
        <p className="small">
          {Object.entries(s.ai_recommendations)
            .map(([k, v]) => `${k.replace('_', ' ')}: ${v}`)
            .join(' · ') || 'none yet'}
        </p>
      </div>
    </div>
  )
}

function KBSearch() {
  const [q, setQ] = useState('')
  const [hits, setHits] = useState(null)
  const [error, setError] = useState('')
  const search = async (e) => {
    e.preventDefault()
    setError('')
    try {
      setHits(await api(`/admin/ai/kb/search?${new URLSearchParams({ q })}`))
    } catch (err) {
      setError(err.message)
    }
  }
  return (
    <form className="card" onSubmit={search}>
      <h2>Test the retrieval</h2>
      <p className="muted small">Shows which knowledge-base passages the AI would find for a question.</p>
      <div className="upload-row">
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. How long is an IELTS result valid?" minLength={2} required />
        <button className="btn">Search</button>
      </div>
      <Alert>{error}</Alert>
      {hits && (
        <ol className="sources">
          {hits.map((h) => (
            <li key={h.chunk_id}>
              <b>{h.citation}</b> <span className="muted small">score {h.score}</span>
              <p className="small">{h.text}</p>
            </li>
          ))}
        </ol>
      )}
    </form>
  )
}

export function AdminKnowledgeBase() {
  const [docs, setDocs] = useState([])
  const [file, setFile] = useState(null)
  const [error, setError] = useState('')
  const [ok, setOk] = useState('')
  const [busy, setBusy] = useState(false)
  const load = useCallback(
    () =>
      api('/admin/ai/kb')
        .then(setDocs)
        .catch((e) => setError(e.message)),
    [],
  )
  useEffect(() => void load(), [load])

  const run = async (fn, message) => {
    setError('')
    setOk('')
    setBusy(true)
    try {
      const result = await fn()
      setOk(message(result))
      await load()
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }
  const upload = (e) => {
    e.preventDefault()
    if (!file) return
    const form = new FormData()
    form.append('file', file)
    run(
      () => api('/admin/ai/kb', { method: 'POST', form }),
      (r) => `“${r.title ?? r.source_id}” indexed: ${r.chunks} chunks.`,
    )
    setFile(null)
    e.target.reset()
  }
  const remove = (d) => {
    if (!window.confirm(`Remove “${d.title}” from the knowledge base?`)) return
    run(
      () => api(`/admin/ai/kb/${d.source_id}`, { method: 'DELETE' }),
      () => `“${d.title}” was removed.`,
    )
  }
  const reindex = () =>
    run(
      () => api('/admin/ai/kb/reindex', { method: 'POST' }),
      (r) => `Re-indexed ${r.documents} documents into ${r.chunks} chunks.`,
    )

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Knowledge base &amp; AI</h1>
          <p className="muted">The rules, institutions, grade tables and templates the AI checks documents against.</p>
        </div>
        <button className="btn" onClick={reindex} disabled={busy}>
          Re-index all
        </button>
      </div>
      <AIStats />
      <Alert>{error}</Alert>
      <Alert kind="ok">{ok}</Alert>
      <div className="card table-card">
        <table>
          <thead>
            <tr>
              <th>Document</th>
              <th>Category</th>
              <th>Version</th>
              <th>Updated</th>
              <th>Chunks</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {docs.map((d) => (
              <tr key={d.source_id}>
                <td>
                  <b>{d.title}</b>
                  <div className="muted small">{d.filename}</div>
                </td>
                <td>{d.category}</td>
                <td>{d.version}</td>
                <td className="nowrap">{d.updated || '–'}</td>
                <td>{d.chunks}</td>
                <td>
                  <button className="btn btn-small btn-danger" onClick={() => remove(d)} disabled={busy}>
                    Remove
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {docs.length === 0 && <p className="empty">No documents yet.</p>}
      </div>
      <form className="card" onSubmit={upload}>
        <h2>Add or replace a document</h2>
        <p className="muted small">
          Markdown, text or PDF. A header with <code>id</code>, <code>title</code>, <code>version</code> and{' '}
          <code>category</code> is recommended; a file with the same id replaces the old version and its chunks.
        </p>
        <div className="upload-row">
          <input type="file" accept=".md,.txt,.pdf,.json" onChange={(e) => setFile(e.target.files[0])} required />
          <button className="btn btn-primary" disabled={busy || !file}>
            Upload and index
          </button>
        </div>
      </form>
      <div className="split">
        <KBSearch />
        <AIConfig />
      </div>
    </>
  )
}
