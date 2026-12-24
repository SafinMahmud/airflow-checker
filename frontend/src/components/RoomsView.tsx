/** The big table and its filters. All rows stay loaded in the grid; filters only hide them. */
import type { GridApi, IRowNode } from 'ag-grid-community'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { STATUS_WORD } from '../format'
import type { Revision, Row, Status } from '../types'
import { roomColumns } from './columns'
import DataGrid from './DataGrid'
import RevisionBand from './RevisionBand'

interface Props { rows: Row[]; revisions: Revision[]; selectedId: number | null; onSelect: (id: number) => void }
interface Filter { revision: number | null; status: Status | null; text: string; changed: boolean; review: boolean }

const matches = (row: Row, f: Filter) =>
  (f.revision === null || row.revision_id === f.revision)
  && (!f.changed || row.changed.length > 0)
  && (!f.review || row.overrideState === 'review')
  && (f.text === '' || row.room_number.toLowerCase().startsWith(f.text) || (row.room_type ?? '').toLowerCase().includes(f.text))

const defaultColDef = { sortable: true, resizable: true, suppressHeaderMenuButton: true }

export default function RoomsView({ rows, revisions, selectedId, onSelect }: Props) {
  const [filter, setFilter] = useState<Filter>({ revision: revisions.at(-1)?.id ?? null, status: null, text: '', changed: false, review: false })
  const update = (part: Partial<Filter>) => setFilter((f) => ({ ...f, ...part }))
  const api = useRef<GridApi<Row> | null>(null)
  const current = useRef(filter)
  current.current = filter

  // Counts on the status buttons describe what pressing them would show.
  const counts = useMemo(() => {
    const c = { pass: 0, fail: 0, cant_tell: 0 }
    for (const row of rows) if (matches(row, filter)) c[row.effective]++
    return c
  }, [rows, filter])
  const reviews = useMemo(() => rows.filter((r) => r.overrideState === 'review').length, [rows])

  useEffect(() => { api.current?.onFilterChanged() }, [filter])
  useEffect(() => {      // keep the highlighted row in step when the panel jumps to another revision
    const node = selectedId === null ? null : api.current?.getRowNode(String(selectedId))
    if (node) node.setSelected(true, true)
    else api.current?.deselectAll()
  }, [selectedId])

  const passes = useCallback((node: IRowNode<Row>) => {
    const f = current.current
    return matches(node.data!, f) && (f.status === null || node.data!.effective === f.status)
  }, [])

  const total = counts.pass + counts.fail + counts.cant_tell
  return (
    <section className="view">
      <RevisionBand rows={rows} revisions={revisions} value={filter.revision} onChange={(revision) => update({ revision })} />
      <div className="filters">
        <div className="segments" role="group" aria-label="Status">
          <button aria-pressed={filter.status === null} onClick={() => update({ status: null })}>All <b>{total.toLocaleString('en-CA')}</b></button>
          {(['fail', 'cant_tell', 'pass'] as Status[]).map((status) => (
            <button key={status} aria-pressed={filter.status === status} onClick={() => update({ status })}>
              <i className={`mark ${status}`} />{STATUS_WORD[status]} <b>{counts[status].toLocaleString('en-CA')}</b>
            </button>
          ))}
        </div>
        <input type="search" placeholder="Room number or type" aria-label="Find by room number or type"
          onChange={(e) => update({ text: e.target.value.trim().toLowerCase() })} />
        <label><input type="checkbox" checked={filter.changed} onChange={(e) => update({ changed: e.target.checked })} />Changed since previous</label>
        {reviews > 0 && <label><input type="checkbox" checked={filter.review} onChange={(e) => update({ review: e.target.checked })} />Overrides to review <b>{reviews}</b></label>}
      </div>
      <DataGrid<Row>
        rowData={rows} columnDefs={roomColumns} defaultColDef={defaultColDef}
        getRowId={(p) => String(p.data.id)} tooltipShowDelay={200}
        isExternalFilterPresent={() => true} doesExternalFilterPass={passes}
        onGridReady={(e) => { api.current = e.api }}
        onFirstDataRendered={(e) => { if (selectedId !== null) e.api.getRowNode(String(selectedId))?.setSelected(true, true) }}
        onPick={(row) => onSelect(row.id)}
        overlayNoRowsTemplate="No rooms match these filters. Clear the search or choose another status."
      />
    </section>
  )
}
