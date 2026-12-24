/** Two revisions side by side. The matching is done by the database (compare.sql). */
import type { ColDef, ICellRendererParams } from 'ag-grid-community'
import { useEffect, useMemo, useState } from 'react'
import { compare } from '../api'
import { prettyLabel } from '../derive'
import { num } from '../format'
import type { CompareRow, Field, Revision, Status } from '../types'
import { compareRoomNumbers } from './columns'
import DataGrid from './DataGrid'
import { StatusMark } from './StatusMark'

type Show = 'failing' | 'unclear' | 'changed' | 'added' | 'removed' | 'ambiguous'
const TESTS: Record<Show, (r: CompareRow) => boolean> = {
  failing: (r) => r.newly_failing, unclear: (r) => r.newly_unclear, changed: (r) => r.kind === 'changed',
  added: (r) => r.kind === 'added', removed: (r) => r.kind === 'removed', ambiguous: (r) => r.kind === 'ambiguous',
}
const WORDS: Record<Show, string> = {
  failing: 'Newly failing', unclear: "Newly can't tell", changed: 'Changed', added: 'Added', removed: 'Removed', ambiguous: 'Number used twice',
}
const KIND = { added: 'Added', removed: 'Removed', changed: 'Changed', same: 'Same inputs', ambiguous: 'Used twice' }

function pair(headerName: string, name: 'area' | 'people' | 'design' | 'ez' | 'required', field?: Field, digits: 0 | 1 = 0): ColDef<CompareRow> {
  return {
    headerName, width: 132, type: 'rightAligned', valueGetter: (p) => p.data?.[`new_${name}`],
    cellClassRules: field && { changed: (p) => p.data!.changed_fields.includes(field) },
    cellRenderer: (p: ICellRendererParams<CompareRow>) => {
      const row = p.data!, before = num(row[`old_${name}`], digits), after = num(row[`new_${name}`], digits)
      const show = field ? row.changed_fields.includes(field) : before !== after
      return show && row.kind === 'changed' ? <><s>{before || 'blank'}</s> {after || 'blank'}</> : after || before
    },
  }
}
const status = (which: 'old_status' | 'new_status', headerName: string): ColDef<CompareRow> => ({
  headerName, field: which, width: 108, cellRenderer: (p: { value: Status | null }) => p.value && <StatusMark status={p.value} />,
})
const columns: ColDef<CompareRow>[] = [
  { headerName: 'Room', field: 'room_number', width: 88, pinned: 'left', comparator: compareRoomNumbers, cellClass: 'room', sort: 'asc' },
  { headerName: 'What happened', field: 'kind', width: 120, valueFormatter: (p) => KIND[p.value as CompareRow['kind']] },
  status('old_status', 'Before'), status('new_status', 'After'),
  pair('People', 'people', 'people'), pair('Area ft²', 'area', 'area'), pair('Design cfm', 'design', 'design'), pair('Ez', 'ez', 'ez', 1),
  pair('Required cfm', 'required'),
  { headerName: 'Room type', width: 130, valueGetter: (p) => p.data?.new_type ?? p.data?.old_type, cellClassRules: { changed: (p) => p.data!.changed_fields.includes('type') } },
  { headerName: 'Floor', field: 'floor', width: 72, comparator: compareRoomNumbers },
]
const defaultColDef = { sortable: true, resizable: true, suppressHeaderMenuButton: true }

interface Props { revisions: Revision[]; selectedId: number | null; onSelect: (id: number) => void }

export default function CompareView({ revisions, onSelect }: Props) {
  const [from, setFrom] = useState(revisions.at(-2)?.id ?? 0)
  const [to, setTo] = useState(revisions.at(-1)?.id ?? 0)
  const [show, setShow] = useState<Show>('failing')
  const [rows, setRows] = useState<CompareRow[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (!from || !to || from === to) return
    const stop = new AbortController()       // a slow old answer must not replace a newer one
    setError('')
    compare(from, to, stop.signal).then((r) => setRows(r.rows)).catch((e: Error) => { if (!stop.signal.aborted) setError(e.message) })
    return () => stop.abort()
  }, [from, to])

  const visible = useMemo(() => rows?.filter(TESTS[show]) ?? [], [rows, show])
  if (revisions.length < 2) return <section className="view"><div className="notice"><h2>One revision so far</h2><p>Add a second file to compare.</p></div></section>

  const choose = (label: string, value: number, set: (id: number) => void, other: number) => (
    <label>{label} <select value={value} onChange={(e) => set(Number(e.target.value))}>
      {revisions.map((r) => <option key={r.id} value={r.id} disabled={r.id === other}>{prettyLabel(r.label)}</option>)}
    </select></label>
  )
  return (
    <section className="view">
      <div className="filters">
        {choose('From', from, setFrom, to)}{choose('to', to, setTo, from)}
        <div className="segments" role="group" aria-label="What to show">
          {(Object.keys(TESTS) as Show[]).map((key) => (
            <button key={key} aria-pressed={show === key} onClick={() => setShow(key)}>{WORDS[key]} <b>{rows?.filter(TESTS[key]).length ?? '…'}</b></button>
          ))}
        </div>
      </div>
      {show === 'ambiguous' && <p className="hint">These numbers appear twice in one of the files, so the rooms can't be matched. Fix the file to compare them.</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <DataGrid<CompareRow> rowData={visible} columnDefs={columns} defaultColDef={defaultColDef} loading={!rows && !error}
        getRowId={(p) => p.data.room_number} onPick={(r) => { const id = r.new_id ?? r.old_id; if (id) onSelect(id) }}
        overlayNoRowsTemplate="Nothing in this group between these two revisions." />
    </section>
  )
}
