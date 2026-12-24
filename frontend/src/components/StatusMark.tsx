import { STATUS_WORD } from '../format'
import type { Row, Status } from '../types'

export function StatusMark({ status }: { status: Status }) {
  return <span className="status"><i className={`mark ${status}`} />{STATUS_WORD[status]}</span>
}

/** The room's answer in every revision, oldest first. Reads as a sentence to a screen reader. */
export function HistoryStrip({ row }: { row: Row }) {
  const label = row.history.map((r, i) => `revision ${i + 1} ${r ? STATUS_WORD[r.effective] : 'not in file'}`).join(', ')
  return (
    <span className="strip" role="img" aria-label={label}>
      {row.history.map((r, i) => (
        <i key={i} className={`mark ${r ? r.effective : 'absent'}${r && r.revision_id === row.revision_id ? ' here' : ''}`} />
      ))}
    </span>
  )
}
