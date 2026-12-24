/** Turns the API's flat list into table rows: links each room to its other revisions once, up front,
 *  so that scrolling and filtering never have to calculate anything. */
import { overrideState } from './overrides'
import type { ApiRecord, Field, Override, Rate, Revision, Row, Settings, Status } from './types'

const LETTER: Record<Status, string> = { pass: 'p', fail: 'f', cant_tell: '?' }

export const keyOf = (roomNumber: string) => roomNumber.toLowerCase()

function rateFinder(settings: Settings) {
  const table = new Map<string, Rate>()
  for (const [name, rate] of Object.entries(settings.rates.room_types))
    for (const alias of [name, ...rate.aliases]) table.set(alias, rate)
  return (type: string | null) => table.get((type ?? '').toLowerCase()) ?? null
}

/** Same rules as compare.sql: ignore rounding, and treat blank and 0 people as equal. */
export function changedFields(a: ApiRecord, b: ApiRecord, tolerance: number): Field[] {
  const moved = (x: number | null, y: number | null) =>
    x === null || y === null ? x !== y : Math.abs(x - y) > tolerance
  const fields: Field[] = []
  if ((a.room_type ?? '').toLowerCase() !== (b.room_type ?? '').toLowerCase()) fields.push('type')
  if (moved(a.area_ft2, b.area_ft2)) fields.push('area')
  if ((a.people ?? 0) !== (b.people ?? 0)) fields.push('people')
  if (moved(a.design_cfm, b.design_cfm)) fields.push('design')
  if (a.ez !== b.ez) fields.push('ez')
  return fields
}

export function buildRows(records: ApiRecord[], revisions: Revision[], settings: Settings, overrides: Override[]): Row[] {
  const position = new Map(revisions.map((r, i) => [r.id, i]))
  const labels = revisions.map((r) => prettyLabel(r.label))
  const saved = new Map(overrides.map((o) => [keyOf(o.room_number), o]))
  const findRate = rateFinder(settings)
  const tolerance = settings.limits.change_tolerance
  const rooms = new Map<string, (Row | undefined)[]>()

  const rows = records.map((record): Row => {
    const key = keyOf(record.room_number)
    const at = position.get(record.revision_id)!
    let history = rooms.get(key)
    if (!history) rooms.set(key, (history = new Array(revisions.length).fill(undefined)))
    const override = saved.get(key)
    const state = overrideState(record, override, settings.calc_version, tolerance)
    const row: Row = {
      ...record, revision: labels[at], prev: null, changed: [], duplicated: false, history, trail: '',
      override: state === 'none' ? null : override!, overrideState: state,
      effective: state === 'active' ? (override!.decision as Status) : record.status, rate: findRate(record.room_type),
    }
    const twin = history[at]
    if (twin) twin.duplicated = row.duplicated = true
    else history[at] = row
    return row
  })

  for (const history of rooms.values()) {
    const trail = history.map((r) => (r ? LETTER[r.effective] : '-')).join('')
    history.forEach((row, i) => {
      if (!row) return
      row.trail = trail
      const prev = history[i - 1]
      if (prev && !prev.duplicated && !row.duplicated) {
        row.prev = prev
        row.changed = changedFields(prev, row, tolerance)
      }
    })
  }
  for (const row of rows) if (!row.trail) row.trail = row.history.map((r) => (r ? LETTER[r.effective] : '-')).join('')
  return rows
}

/** "rev_03" -> "Rev 3". Any other name is shown as it is. */
export function prettyLabel(label: string): string {
  const match = /^rev[_ -]?0*(\d+)$/i.exec(label)
  return match ? `Rev ${match[1]}` : label
}
