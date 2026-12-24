export type Status = 'pass' | 'fail' | 'cant_tell'
export type Field = 'area' | 'people' | 'design' | 'ez' | 'type'

export interface Rate { per_person: number; per_area: number; typical_density: number; aliases: string[] }

export interface Settings {
  calc_version: string
  saving_allowed: boolean
  rates: { standard: string; edition: string; verified: boolean; room_types: Record<string, Rate> }
  limits: { change_tolerance: number }
}

export interface Revision { id: number; label: string; filename: string; rooms: number }

/** One room in one revision, as the API sends it. */
export interface ApiRecord {
  id: number; revision_id: number; room_number: string; floor: string; room_type: string | null
  area_ft2: number | null; people: number | null; design_cfm: number | null; ez: number | null
  source_row: number; status: Status; required_cfm: number | null; reason_codes: string[]
}

export type Inputs = Pick<ApiRecord, 'room_type' | 'area_ft2' | 'people' | 'design_cfm' | 'ez'>

export interface Override {
  revision_id: number; room_number: string; decision: 'pass' | 'fail' | 'withdrawn'
  reason: string; author: string; inputs: Inputs; tool_status: Status; calc_version: string; created_at: string
}

/** active: the engineer's decision applies. review: something changed since, so look again. */
export type OverrideState = 'none' | 'active' | 'review'

/** An ApiRecord plus everything the table shows that can be worked out from it. */
export interface Row extends ApiRecord {
  revision: string
  prev: Row | null
  changed: Field[]
  duplicated: boolean
  history: (Row | undefined)[]      // the same room in every revision, shared between its rows
  trail: string                     // the history as letters, e.g. "ppf?-p"
  override: Override | null
  overrideState: OverrideState
  effective: Status                 // the tool's status, unless an active override replaces it
  rate: Rate | null
}

export interface Detail {
  sources: Record<string, { cell: string; raw: string | number | null; unit: string | null }>
  reasons: { code: string; message: string }[]
  steps: { label: string; working: string; value: number; unit: string }[]
  assumptions: string[]
  filename: string
}

export interface CompareRow {
  kind: 'added' | 'removed' | 'changed' | 'same' | 'ambiguous'
  newly_failing: boolean; newly_unclear: boolean; changed_fields: Field[]
  room_number: string; floor: string; old_id: number | null; new_id: number | null
  old_type: string | null; new_type: string | null; old_area: number | null; new_area: number | null
  old_people: number | null; new_people: number | null; old_design: number | null; new_design: number | null
  old_ez: number | null; new_ez: number | null; old_required: number | null; new_required: number | null
  old_status: Status | null; new_status: Status | null
}

export interface Issue { row: number | null; room: string; code: string; message: string }
export interface FileCheck {
  rooms: number; statuses: Partial<Record<Status, number>>
  columns: Record<string, string>; units: Record<string, string>; issues: Issue[]
}
