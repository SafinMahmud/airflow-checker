/** Reads an Excel schedule, lists every problem with its row, and can hand the list back as Excel. */
import type { ColDef } from 'ag-grid-community'
import { useState } from 'react'
import { checkFile, exportIssues, saveRevision } from '../api'
import { reasonWord } from '../format'
import type { FileCheck, Issue } from '../types'
import DataGrid from './DataGrid'

const columns: ColDef<Issue>[] = [
  { headerName: 'Excel row', width: 96, valueGetter: (p) => p.data?.row ?? 'Whole file' },
  { headerName: 'Room', field: 'room', width: 90, cellClass: 'room' },
  { headerName: 'Issue', width: 200, valueGetter: (p) => reasonWord(p.data!.code) },
  { headerName: 'Details', field: 'message', flex: 1, minWidth: 300 },
]
const defaultColDef = { sortable: true, resizable: true, suppressHeaderMenuButton: true }

export default function CheckFile({ savingAllowed, onSaved }: { savingAllowed: boolean; onSaved: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [result, setResult] = useState<FileCheck | null>(null)
  const [label, setLabel] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function run(work: () => Promise<void>) {
    setBusy(true); setError(''); setMessage('')
    try { await work() } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }
  const choose = (chosen?: File) => {
    if (!chosen) return
    setFile(chosen); setResult(null); setLabel(chosen.name.replace(/\.xlsx$/i, ''))
    run(async () => setResult(await checkFile(chosen)))
  }
  const download = () => run(async () => {
    const url = URL.createObjectURL(await exportIssues(file!))
    Object.assign(document.createElement('a'), { href: url, download: `issues-${file!.name}` }).click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  })
  const save = () => run(async () => { await saveRevision(file!, label.trim()); setMessage(`Saved as "${label.trim()}".`); onSaved() })

  return (
    <section className="view">
      <label className="drop" onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); choose(e.dataTransfer.files[0]) }}>
        <b>{busy ? 'Reading the file…' : file ? file.name : 'Choose or drop an Excel room schedule'}</b>
        <span>It needs columns for room number, room type, area, people and outdoor air. Checking a file doesn't save it.</span>
        <input type="file" accept=".xlsx" onChange={(e) => { choose(e.target.files?.[0]); e.target.value = '' }} />
      </label>
      {error && <p className="error" role="alert">{error}</p>}
      {message && <p className="done" role="status">{message}</p>}
      {result && <>
        <div className="filters">
          <p><b>{result.rooms.toLocaleString('en-CA')} rooms</b>: {result.statuses.pass ?? 0} pass, {result.statuses.fail ?? 0} fail, {result.statuses.cant_tell ?? 0} can't tell. <b>{result.issues.length} issues</b> to look at.</p>
          <button onClick={download} disabled={busy || !result.issues.length}>Download issues as Excel</button>
          {savingAllowed && <><input value={label} aria-label="Revision name" maxLength={80} onChange={(e) => setLabel(e.target.value)} />
            <button className="primary" onClick={save} disabled={busy || !label.trim()}>Save as new revision</button></>}
        </div>
        <DataGrid<Issue> rowData={result.issues} columnDefs={columns} defaultColDef={defaultColDef} overlayNoRowsTemplate="No issues found in this file." />
      </>}
    </section>
  )
}
