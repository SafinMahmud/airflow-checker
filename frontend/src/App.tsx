/** Loads the data once, holds what is selected, and switches between the three views. */
import { useCallback, useEffect, useMemo, useState } from 'react'
import { loadAll } from './api'
import CheckFile from './components/CheckFile'
import CompareView from './components/CompareView'
import RoomsView from './components/RoomsView'
import TracePanel from './components/TracePanel'
import { buildRows, keyOf } from './derive'
import type { ApiRecord, Override, Revision, Settings } from './types'

type View = 'rooms' | 'compare' | 'file'
const VIEWS: [View, string][] = [['rooms', 'All rooms'], ['compare', 'Compare revisions'], ['file', 'Check a file']]

export default function App() {
  const [data, setData] = useState<{ settings: Settings; revisions: Revision[]; records: ApiRecord[] } | null>(null)
  const [overrides, setOverrides] = useState<Override[]>([])
  const [error, setError] = useState('')
  const [slow, setSlow] = useState(false)
  const [view, setView] = useState<View>('rooms')
  const [selectedId, setSelectedId] = useState<number | null>(null)

  const load = useCallback(() => {
    setError('')
    setSlow(false)
    const timer = setTimeout(() => setSlow(true), 4000)
    loadAll().then(([settings, revisions, records, saved]) => {
      setData({ settings, revisions, records })
      setOverrides(saved)
    }).catch((e: Error) => setError(e.message)).finally(() => clearTimeout(timer))
  }, [])
  useEffect(load, [load])

  const rows = useMemo(() => (data ? buildRows(data.records, data.revisions, data.settings, overrides) : []), [data, overrides])
  const byId = useMemo(() => new Map(rows.map((r) => [r.id, r])), [rows])
  const selected = selectedId === null ? null : byId.get(selectedId) ?? null

  const addOverride = useCallback((added: Override) =>
    setOverrides((all) => [...all.filter((o) => keyOf(o.room_number) !== keyOf(added.room_number)), added]), [])

  if (error) return (
    <main className="notice">
      <h1>The data didn't load</h1>
      <p>{error}</p>
      <p>{import.meta.env.DEV ? 'Check that PostgreSQL and the API are running, then try again. The commands are in README.md.' : 'The demo server may still be waking up. Wait a moment, then try again.'}</p>
      <button className="primary" onClick={load}>Try again</button>
    </main>
  )
  if (!data) return <main className="notice"><p>Loading room records…</p>{slow && <p>The free demo server sleeps when nobody is using it. Waking it up takes about a minute.</p>}</main>

  const { settings, revisions } = data
  return (
    <div className="app">
      <header className="titleblock">
        <div>
          <h1>Airflow checker</h1>
          <p>Example Building. Synthetic data, not for design use.</p>
        </div>
        <nav aria-label="Views">
          {VIEWS.map(([id, label]) => (
            <button key={id} aria-current={view === id ? 'page' : undefined} onClick={() => setView(id)}>{label}</button>
          ))}
        </nav>
        <p className="basis">
          {settings.rates.standard}<br />
          {settings.rates.verified ? settings.rates.edition : <strong>Rates not yet checked against the standard</strong>}
        </p>
      </header>
      <div className={selected && view !== 'file' ? 'work with-panel' : 'work'}>
        {revisions.length === 0 && view !== 'file'
          ? <div className="notice"><h2>No revisions yet</h2><p>Load the sample building with <code>python -m airflow.cli load ../data</code>, or save a file from "Check a file".</p></div>
          : <>
            {view === 'rooms' && <RoomsView rows={rows} revisions={revisions} selectedId={selectedId} onSelect={setSelectedId} />}
            {view === 'compare' && <CompareView revisions={revisions} selectedId={selectedId} onSelect={setSelectedId} />}
          </>}
        {view === 'file' && <CheckFile savingAllowed={settings.saving_allowed} onSaved={load} />}
        {selected && view !== 'file' && (
          <TracePanel row={selected} settings={settings} onSelect={setSelectedId} onClose={() => setSelectedId(null)} onOverride={addOverride} />
        )}
      </div>
    </div>
  )
}
