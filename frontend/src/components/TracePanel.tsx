/** Explains one answer: the verdict, the working, the exact Excel cells, and the room's history. */
import { useEffect, useState } from 'react'
import { loadDetail } from '../api'
import { num, STATUS_WORD, tidyUnits } from '../format'
import type { Detail, Override, Row, Settings } from '../types'
import OverrideForm from './OverrideForm'

interface Props { row: Row; settings: Settings; onSelect: (id: number) => void; onClose: () => void; onOverride: (o: Override) => void }

const INPUTS = [['area', 'Area'], ['people', 'People'], ['design', 'Design airflow'], ['ez', 'Ez']] as const

function verdict(row: Row): string {
  if (row.status === 'cant_tell') return "Can't tell if this room gets enough air"
  const spare = row.design_cfm! - row.required_cfm!
  return row.status === 'fail' ? `Short by ${num(-spare, 1)} cfm` : `Enough air, with ${num(Math.max(spare, 0), 1)} cfm to spare`
}

export default function TracePanel({ row, settings, onSelect, onClose, onOverride }: Props) {
  const [detail, setDetail] = useState<{ id: number; data: Detail } | null>(null)
  const [error, setError] = useState('')
  useEffect(() => {
    const stop = new AbortController()
    setError('')
    loadDetail(row.id, stop.signal).then((data) => setDetail({ id: row.id, data })).catch((e: Error) => { if (!stop.signal.aborted) setError(e.message) })
    return () => stop.abort()
  }, [row.id])
  const data = detail?.id === row.id ? detail.data : null
  const most = Math.max(row.design_cfm ?? 0, row.required_cfm ?? 0) || 1

  return (
    <aside className="panel" aria-label={`Room ${row.room_number}`}>
      <div className="panel-head">
        <h2>Room {row.room_number}</h2><p>{row.room_type ?? 'No type'}, floor {row.floor}, {row.revision}</p>
        <button onClick={onClose} aria-label="Close panel">Close</button>
      </div>

      <div className={`verdict ${row.status}`}>
        <strong>{verdict(row)}</strong>
        {row.overrideState === 'active' && <p>Set to <b>{STATUS_WORD[row.effective]}</b> by an engineer. This is what the checker said on its own.</p>}
        {data?.reasons.map((r) => <p key={r.code + r.message}>{tidyUnits(r.message)}</p>)}
      </div>

      {row.required_cfm !== null && row.design_cfm !== null && (
        <div className="balance">
          {([['Design', row.design_cfm, 'design'], ['Required', row.required_cfm, 'required']] as const).map(([word, value, name]) => (
            <div key={name}><span>{word}</span><i className={name} style={{ width: `${(value / most) * 100}%` }} /><b>{num(value, 1)} cfm</b></div>
          ))}
        </div>
      )}
      {error && <p className="error" role="alert">{error}</p>}

      {data && data.steps.length > 0 && <>
        <h3>How it was worked out</h3>
        <table className="working"><tbody>
          {data.steps.map((s) => <tr key={s.label}><th>{s.label}</th><td>{tidyUnits(s.working)}</td><td>{num(s.value, 2)}</td></tr>)}
        </tbody></table>
      </>}

      {data && <>
        <h3>Where the numbers came from</h3>
        <p className="hint">{data.filename}, row {row.source_row}</p>
        <table className="cells"><tbody>
          {INPUTS.map(([name, word]) => [word, data.sources[name]] as const).filter(([, s]) => s).map(([word, s]) => (
            <tr key={word}><th>{word}</th><td className={s.raw === null ? 'empty' : ''}>{s.raw ?? 'blank'} {s.raw !== null && tidyUnits(s.unit ?? '')}</td><td>cell {s.cell}</td></tr>
          ))}
        </tbody></table>
        {data.assumptions.length > 0 && <ul className="hint">{data.assumptions.map((a) => <li key={a}>{a}</li>)}</ul>}
      </>}

      <h3>This room in every revision</h3>
      <table className="history">
        <thead><tr><th>Revision</th><th>Area</th><th>People</th><th>Design</th><th>Required</th><th>Status</th></tr></thead>
        <tbody>
          {row.history.map((r) => r && (
            <tr key={r.id} className={r.revision_id === row.revision_id ? 'here' : ''}>
              <th><button onClick={() => onSelect(r.id)}>{r.revision}</button></th>
              <td className={r.changed.includes('area') ? 'changed' : ''}>{num(r.area_ft2) || 'blank'}</td>
              <td className={r.changed.includes('people') ? 'changed' : ''}>{num(r.people) || 'blank'}</td>
              <td className={r.changed.includes('design') ? 'changed' : ''}>{num(r.design_cfm) || 'blank'}</td>
              <td>{num(r.required_cfm)}</td>
              <td><i className={`mark ${r.effective}`} title={STATUS_WORD[r.effective]} /><span className="sr">{STATUS_WORD[r.effective]}</span></td>
            </tr>
          ))}
        </tbody>
      </table>

      <OverrideForm key={row.id} row={row} settings={settings} onOverride={onOverride} />
    </aside>
  )
}
