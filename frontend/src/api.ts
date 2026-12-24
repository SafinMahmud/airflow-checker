import type { ApiRecord, CompareRow, Detail, FileCheck, Override, Revision, Settings } from './types'

async function request(path: string, init?: RequestInit): Promise<Response> {
  const response = await fetch(`/api/${path}`, init)
  if (response.ok) return response
  const body = await response.json().catch(() => null)
  const detail = body?.detail
  throw new Error(typeof detail === 'string' ? detail : detail?.[0]?.msg ?? `The server answered ${response.status}.`)
}

const get = async <T>(path: string, signal?: AbortSignal): Promise<T> => (await request(path, { signal })).json()

function fileForm(file: File, label?: string) {
  const form = new FormData()
  form.append('file', file)
  if (label) form.append('label', label)
  return { method: 'POST', body: form }
}

export const loadAll = () => Promise.all([
  get<Settings>('settings'), get<Revision[]>('revisions'), get<ApiRecord[]>('records'), get<Override[]>('overrides'),
])
export const loadDetail = (id: number, signal: AbortSignal) => get<Detail>(`records/${id}`, signal)
export const compare = (from: number, to: number, signal: AbortSignal) =>
  get<{ rows: CompareRow[] }>(`compare?old=${from}&new=${to}`, signal)
export const checkFile = async (file: File): Promise<FileCheck> => (await request('check-file', fileForm(file))).json()
export const exportIssues = async (file: File) => (await request('check-file/issues.xlsx', fileForm(file))).blob()
export const saveRevision = (file: File, label: string) => request('revisions', fileForm(file, label))
export const saveOverride = async (body: { record_id: number; decision: string; reason: string; author: string }): Promise<Override> =>
  (await request('overrides', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })).json()
