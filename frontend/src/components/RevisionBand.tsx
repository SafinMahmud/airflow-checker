/** The revision block: one column per file, with bars for rooms that fail or can't be judged. */
import { useMemo } from 'react'
import { prettyLabel } from '../derive'
import type { Revision, Row } from '../types'

interface Props { rows: Row[]; revisions: Revision[]; value: number | null; onChange: (id: number | null) => void }

export default function RevisionBand({ rows, revisions, value, onChange }: Props) {
  const counts = useMemo(() => {
    const table = new Map(revisions.map((r) => [r.id, { fail: 0, cant_tell: 0, pass: 0 }]))
    for (const row of rows) table.get(row.revision_id)![row.effective]++
    return table
  }, [rows, revisions])
  const tallest = Math.max(1, ...[...counts.values()].map((c) => c.fail + c.cant_tell))
  const size = (n: number) => ({ height: `${(n / tallest) * 44}px` })
  return (
    <div className="band" role="group" aria-label="Choose a revision">
      {revisions.map((revision) => {
        const c = counts.get(revision.id)!
        return (
          <button key={revision.id} aria-pressed={value === revision.id} onClick={() => onChange(revision.id)}>
            <span className="bars" aria-hidden="true"><i className="cant_tell" style={size(c.cant_tell)} /><i className="fail" style={size(c.fail)} /></span>
            <b>{prettyLabel(revision.label)}</b>
            <small>{c.fail} fail</small><small>{c.cant_tell} can't tell</small>
          </button>
        )
      })}
      <button className="all" aria-pressed={value === null} onClick={() => onChange(null)}>
        <b>All revisions</b><small>{rows.length.toLocaleString('en-CA')} records</small>
      </button>
    </div>
  )
}
