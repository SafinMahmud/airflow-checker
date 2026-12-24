/** Decides whether an engineer's override still applies. This is the only place that decides it. */
import type { ApiRecord, Inputs, Override, OverrideState } from './types'

const same = (a: number | null, b: number | null, tolerance: number) =>
  a === null || b === null ? a === b : Math.abs(a - b) <= tolerance

export function sameInputs(a: Inputs, b: Inputs, tolerance: number): boolean {
  return (a.room_type ?? '').toLowerCase() === (b.room_type ?? '').toLowerCase()
    && same(a.area_ft2, b.area_ft2, tolerance) && same(a.design_cfm, b.design_cfm, tolerance)
    && (a.people ?? 0) === (b.people ?? 0) && a.ez === b.ez
}

export function overrideState(record: ApiRecord, override: Override | undefined, calcVersion: string, tolerance: number): OverrideState {
  if (!override || override.decision === 'withdrawn') return 'none'
  if (record.revision_id < override.revision_id) return 'none'        // a decision never rewrites the past
  const stillTrue = sameInputs(record, override.inputs, tolerance)
    && record.status === override.tool_status && calcVersion === override.calc_version
  return stillTrue ? 'active' : 'review'
}
