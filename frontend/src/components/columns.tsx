/** Every column of the big table. To add or change one, this is the only file to touch. */
import type { ColDef, ColGroupDef, ICellRendererParams, ValueGetterParams } from 'ag-grid-community'
import { num, reasonWord, signed, STATUS_WORD } from '../format'
import type { Field, Row } from '../types'
import { HistoryStrip, StatusMark } from './StatusMark'

const FT2_PER_M2 = 10.76391, CFM_PER_LS = 2.11888
type Get = (row: Row) => number | null | undefined

export const compareRoomNumbers = (a: string, b: string) => a.localeCompare(b, undefined, { numeric: true })

function number(headerName: string, get: Get, digits: 0 | 1 | 2 = 0, extra: ColDef<Row> = {}): ColDef<Row> {
  return {
    headerName, width: 88, type: 'rightAligned', valueGetter: (p: ValueGetterParams<Row>) => (p.data ? get(p.data) ?? null : null),
    valueFormatter: (p) => num(p.value, digits), ...extra,
  }
}
/** An input: tinted when it differs from the previous revision, with the old value on hover. */
function input(headerName: string, field: Field, get: Get, digits: 0 | 1 | 2 = 0): ColDef<Row> {
  return number(headerName, get, digits, {
    cellClassRules: { changed: (p) => p.data!.changed.includes(field), empty: (p) => p.value === null },
    valueFormatter: (p) => (p.value === null ? 'blank' : num(p.value, digits)),
    tooltipValueGetter: (p) => {
      const row = p.data as Row
      return row.changed.includes(field) ? `Was ${num(get(row.prev!), digits) || 'blank'} in ${row.prev!.revision}` : null
    },
  })
}
const change = (headerName: string, get: Get, digits: 0 | 1 = 0) => number(headerName, (r) => {
  const now = get(r), before = r.prev ? get(r.prev) : null
  return now == null || before == null ? null : now - before
}, digits, { valueFormatter: (p) => signed(p.value, digits) })

const margin: Get = (r) => (r.required_cfm === null || r.design_cfm === null ? null : r.design_cfm - r.required_cfm)
const over = (a: number | null, b: number | null) => (a === null || !b ? null : a / b)

export const roomColumns: (ColDef<Row> | ColGroupDef<Row>)[] = [
  { headerName: 'Room', children: [
    { headerName: 'Number', field: 'room_number', width: 84, pinned: 'left', comparator: compareRoomNumbers, cellClass: 'room' },
    { headerName: 'Revision', field: 'revision', width: 80, pinned: 'left', comparator: compareRoomNumbers },
    { headerName: 'Status', field: 'effective', width: 104, pinned: 'left', valueFormatter: (p) => STATUS_WORD[p.value as Row['effective']],
      cellRenderer: (p: ICellRendererParams<Row>) => (
        <><StatusMark status={p.data!.effective} />{p.data!.overrideState !== 'none' &&
          <b className={`flag ${p.data!.overrideState}`} title={p.data!.overrideState === 'active' ? 'Set by an engineer' : 'Override needs review'}>
            {p.data!.overrideState === 'active' ? 'E' : '!'}</b>}</>
      ) },
    { headerName: 'All revisions', field: 'trail', width: 150, pinned: 'left', sortable: false,
      cellRenderer: (p: ICellRendererParams<Row>) => <HistoryStrip row={p.data!} /> },
  ] },
  { headerName: 'Result', children: [
    number('Spare cfm', margin, 0, { valueFormatter: (p) => signed(p.value), cellClassRules: { short: (p) => p.data!.effective === 'fail' } }),
    number('Spare %', (r) => { const m = margin(r); return m == null || !r.required_cfm ? null : (m / r.required_cfm) * 100 }, 0, { valueFormatter: (p) => signed(p.value), width: 78 }),
    { headerName: "Why it can't tell", width: 178, valueGetter: (p) => p.data?.reason_codes.map(reasonWord).join(', '), tooltipValueGetter: (p) => p.value },
  ] },
  { headerName: 'What the file says', children: [
    { headerName: 'Room type', field: 'room_type', width: 112, cellClassRules: { changed: (p) => p.data!.changed.includes('type') },
      tooltipValueGetter: (p) => { const r = p.data as Row; return r.changed.includes('type') ? `Was ${r.prev!.room_type ?? 'blank'} in ${r.prev!.revision}` : null } },
    input('Area ft²', 'area', (r) => r.area_ft2),
    input('People', 'people', (r) => r.people),
    input('Design cfm', 'design', (r) => r.design_cfm),
    input('Ez', 'ez', (r) => r.ez, 1),
    { headerName: 'Floor', field: 'floor', width: 68, comparator: compareRoomNumbers },
    number('Excel row', (r) => r.source_row, 0, { width: 82 }),
  ] },
  { headerName: 'Air needed', children: [
    number('Required cfm', (r) => r.required_cfm, 0, { width: 98 }),
    number('For people', (r) => (r.rate && r.required_cfm !== null ? r.rate.per_person * (r.people ?? 0) : null)),
    number('For area', (r) => (r.rate && r.required_cfm !== null ? r.rate.per_area * r.area_ft2! : null)),
    number('cfm/person', (r) => r.rate?.per_person, 1),
    number('cfm/ft²', (r) => r.rate?.per_area, 2, { width: 76 }),
  ] },
  { headerName: 'Change since previous revision', children: [
    { headerName: 'Was', width: 92, valueGetter: (p) => (p.data?.prev ? STATUS_WORD[p.data.prev.effective] : null) },
    change('Area ft²', (r) => r.area_ft2),
    change('People', (r) => r.people),
    change('Design cfm', (r) => r.design_cfm),
    change('Required cfm', (r) => r.required_cfm),
    change('Spare cfm', margin),
  ] },
  { headerName: 'Sense checks', children: [
    number('People per 1000 ft²', (r) => { const d = over(r.people, r.area_ft2); return d === null ? null : d * 1000 }, 0, { width: 132 }),
    number('Typical', (r) => r.rate?.typical_density, 0, { width: 76 }),
    number('Design cfm/person', (r) => over(r.design_cfm, r.people), 1, { width: 126 }),
    number('Design cfm/ft²', (r) => over(r.design_cfm, r.area_ft2), 2, { width: 108 }),
  ] },
  { headerName: 'Metric', children: [
    number('Area m²', (r) => (r.area_ft2 === null ? null : r.area_ft2 / FT2_PER_M2), 1),
    number('Design L/s', (r) => (r.design_cfm === null ? null : r.design_cfm / CFM_PER_LS), 1),
    number('Required L/s', (r) => (r.required_cfm === null ? null : r.required_cfm / CFM_PER_LS), 1, { width: 96 }),
  ] },
]
