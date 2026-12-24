import type { Status } from './types'

export const STATUS_WORD: Record<Status, string> = { pass: 'Pass', fail: 'Fail', cant_tell: "Can't tell" }

export const REASON_WORD: Record<string, string> = {
  missing_area: 'No area', missing_people: 'No people count', missing_design: 'No design airflow', missing_type: 'No room type',
  unknown_type: 'Unknown room type', bad_area: 'Area not above zero', bad_people: 'People not above zero', bad_design: 'Negative airflow',
  bad_ez: 'Ez out of range', too_dense: 'Too crowded', too_sparse: 'Too empty', design_too_high: 'Airflow oddly high',
  duplicate_number: 'Number used twice', area_unit_slip: 'Area unit looks wrong', design_unit_slip: 'Airflow unit looks wrong',
  unit_assumed: 'Unit assumed', unit_differs: 'Mixed units', row_skipped: 'Row skipped',
  empty_area: 'Area empty', empty_people: 'People empty', empty_design: 'Airflow empty',
  unknown_unit_area: 'Area unit unknown', unknown_unit_design: 'Airflow unit unknown', unreadable_ez: 'Ez unreadable',
  unreadable_area: 'Area unreadable', unreadable_people: 'People unreadable', unreadable_design: 'Airflow unreadable',
}
export const reasonWord = (code: string) => REASON_WORD[code] ?? code.replaceAll('_', ' ')

const formats = [0, 1, 2].map((d) => new Intl.NumberFormat('en-CA', { maximumFractionDigits: d, minimumFractionDigits: d }))
export const num = (value: number | null | undefined, digits: 0 | 1 | 2 = 0) =>
  value === null || value === undefined ? '' : formats[digits].format(value)
export const signed = (value: number | null | undefined, digits: 0 | 1 = 0) => {
  if (value === null || value === undefined) return ''
  const text = num(Math.abs(value), digits)
  return Number(text.replaceAll(',', '')) === 0 ? '0' : (value > 0 ? '+' : '\u2212') + text
}
export const tidyUnits = (text: string) => text.replaceAll(' x ', ' × ').replaceAll('ft2', 'ft²').replaceAll('m2', 'm²')
