/** Lets an engineer overrule the checker. The reason is required, because it is the valuable part. */
import { useState, type FormEvent } from 'react'
import { saveOverride } from '../api'
import { STATUS_WORD } from '../format'
import type { Override, Row, Settings } from '../types'

export default function OverrideForm({ row, settings, onOverride }: { row: Row; settings: Settings; onOverride: (o: Override) => void }) {
  const [open, setOpen] = useState(false)
  const [reason, setReason] = useState('')
  const [author, setAuthor] = useState('')
  const [decision, setDecision] = useState<'pass' | 'fail'>(row.status === 'pass' ? 'fail' : 'pass')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const saved = row.override

  async function send(choice: Override['decision'], why: string, who: string) {
    setBusy(true); setError('')
    try {
      const { room_type, area_ft2, people, design_cfm, ez } = row
      onOverride(settings.saving_allowed
        ? await saveOverride({ record_id: row.id, decision: choice, reason: why, author: who })
        : { revision_id: row.revision_id, room_number: row.room_number, decision: choice, reason: why, author: who, tool_status: row.status,
            calc_version: settings.calc_version, created_at: new Date().toISOString(), inputs: { room_type, area_ft2, people, design_cfm, ez } })
      setOpen(false); setReason('')
    } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }
  const submit = (e: FormEvent) => { e.preventDefault(); send(decision, reason.trim(), author.trim()) }

  if (row.duplicated) return <section className="override"><h3>Engineer's decision</h3><p className="hint">This room number is used twice in the file. Fix that before overriding.</p></section>
  return (
    <section className="override">
      <h3>Engineer's decision</h3>
      {saved && <div className={`note ${row.overrideState}`}>
        <p><b>{row.overrideState === 'active' ? `Set to ${STATUS_WORD[saved.decision as 'pass']}` : `Was set to ${STATUS_WORD[saved.decision as 'pass']}. Something changed since, so review it.`}</b></p>
        <p>{saved.reason}</p><p className="hint">{saved.author}, {new Date(saved.created_at).toLocaleDateString('en-CA')}</p>
        <button disabled={busy} onClick={() => send('withdrawn', `Withdrawn. Earlier reason: ${saved.reason}`.slice(0, 500), saved.author)}>Withdraw override</button>
      </div>}
      {!open && <button onClick={() => setOpen(true)}>{saved ? 'Replace override' : 'Override this result'}</button>}
      {open && <form onSubmit={submit}>
        <fieldset><legend>Set this room to</legend>
          {(['pass', 'fail'] as const).map((d) => <label key={d}><input type="radio" name="decision" checked={decision === d} onChange={() => setDecision(d)} />{STATUS_WORD[d]}</label>)}
        </fieldset>
        <label>Reason<textarea required minLength={10} maxLength={500} rows={3} value={reason} onChange={(e) => setReason(e.target.value)} placeholder="What do you know that the checker doesn't?" /></label>
        <label>Your name<input required minLength={2} maxLength={80} value={author} onChange={(e) => setAuthor(e.target.value)} /></label>
        <p className="hint">If this room's inputs change in a later revision, the override comes back for review.{!settings.saving_allowed && ' This demo keeps it only until you reload the page.'}</p>
        <div className="buttons"><button className="primary" disabled={busy || reason.trim().length < 10 || author.trim().length < 2}>Save override</button><button type="button" onClick={() => setOpen(false)}>Cancel</button></div>
      </form>}
      {error && <p className="error" role="alert">{error}</p>}
    </section>
  )
}
