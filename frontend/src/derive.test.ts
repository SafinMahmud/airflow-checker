import { describe, expect, it } from 'vitest'
import { buildRows, prettyLabel } from './derive'
import type { ApiRecord, Override, Revision, Settings } from './types'

const settings = {
  calc_version: 'v1', saving_allowed: true, limits: { change_tolerance: 0.5 },
  rates: { standard: '', edition: '', verified: false, room_types: { office: { per_person: 5, per_area: 0.06, typical_density: 5, aliases: ['open office'] } } },
} as Settings
const revisions = [1, 2, 3].map((id) => ({ id, label: `rev_0${id}`, filename: '', rooms: 1 })) as Revision[]
let nextId = 1
const record = (revision_id: number, changes: Partial<ApiRecord> = {}): ApiRecord => ({
  id: nextId++, revision_id, room_number: '101', floor: '1', room_type: 'Office', area_ft2: 500, people: 3,
  design_cfm: 40, ez: 1, source_row: 5, status: 'fail', required_cfm: 45, reason_codes: [], ...changes,
})
const override = (changes: Partial<Override> = {}): Override => ({
  revision_id: 2, room_number: '101', decision: 'pass', reason: 'Measured on site', author: 'SM', tool_status: 'fail',
  calc_version: 'v1', created_at: '', inputs: { room_type: 'Office', area_ft2: 500, people: 3, design_cfm: 40, ez: 1 }, ...changes,
})
const build = (records: ApiRecord[], overrides: Override[] = []) => buildRows(records, revisions, settings, overrides)

describe('history', () => {
  it('shows every revision, with a gap where the room is missing', () => {
    expect(build([record(1, { status: 'pass' }), record(3)]).map((r) => r.trail)).toEqual(['p-f', 'p-f'])
  })
  it('ignores rounding and blank versus 0 people', () => {
    const rows = build([record(1, { people: null }), record(2, { people: 0, area_ft2: 500.3 })])
    expect(rows[1].changed).toEqual([])
  })
  it('reports a real change', () => {
    expect(build([record(1), record(2, { people: 5, area_ft2: null })])[1].changed).toEqual(['area', 'people'])
  })
  it('never compares a room number that is used twice', () => {
    const rows = build([record(1), record(2), record(2, { area_ft2: 900 }), record(3)])
    expect(rows.map((r) => [r.duplicated, r.prev])).toEqual([[false, null], [true, null], [true, null], [false, null]])
  })
})

describe('overrides', () => {
  const states = (rows: ReturnType<typeof build>) => rows.map((r) => [r.overrideState, r.effective])
  it('applies from its own revision onwards, never to the past', () => {
    expect(states(build([record(1), record(2), record(3)], [override()]))).toEqual([['none', 'fail'], ['active', 'pass'], ['active', 'pass']])
  })
  it('comes back for review when an input changes, and stops applying', () => {
    expect(states(build([record(2), record(3, { people: 4 })], [override()]))).toEqual([['active', 'pass'], ['review', 'fail']])
  })
  it('comes back for review when the rates or limits change', () => {
    expect(build([record(2)], [override({ calc_version: 'v0' })])[0].overrideState).toBe('review')
  })
  it('does nothing once withdrawn', () => {
    expect(states(build([record(2)], [override({ decision: 'withdrawn' })]))).toEqual([['none', 'fail']])
  })
})

it('finds rates by alias', () => expect(build([record(1, { room_type: 'Open Office' })])[0].rate?.per_person).toBe(5))
it('tidies only names it recognises', () => expect(['rev_03', 'Tender issue'].map(prettyLabel)).toEqual(['Rev 3', 'Tender issue']))
