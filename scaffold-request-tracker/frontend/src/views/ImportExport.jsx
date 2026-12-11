import { useState } from 'react'
import { api } from '../api.js'

const COLLECTIONS = [['requests', 'Requests'], ['materials', 'Materials'], ['site_maps', 'Site maps'], ['markers', 'Map markers'], ['history', 'History / audit log'], ['settings', 'Dropdown lists']]

export default function ImportExport({ schema, notify, refresh }) {
  const [file, setFile] = useState(null)
  const [pv, setPv] = useState(null)
  const [map, setMap] = useState({})
  const [sheet, setSheet] = useState('')
  const [res, setRes] = useState(null)
  const [busy, setBusy] = useState(false)

  const form = (extra = {}) => { const fd = new FormData(); fd.append('file', file); Object.entries(extra).forEach(([k, v]) => fd.append(k, v)); return fd }
  const preview = async (f, sh = '') => {
    setBusy(true); setRes(null)
    try {
      const fd = new FormData(); fd.append('file', f); fd.append('sheet', sh)
      const p = await api('/import/preview', { method: 'POST', form: fd }); setPv(p); setMap(p.mapping); setSheet(p.sheet)
    } catch (e) { notify(e.message); setPv(null) }
    setBusy(false)
  }
  const run = async (dry) => {
    setBusy(true)
    try {
      const r = await api('/import/run', { method: 'POST', form: form({ sheet, mapping: JSON.stringify(map), dry_run: dry }) })
      setRes(r)
      if (!dry) { notify(`Import finished: ${r.added} added, ${r.skipped} skipped, ${r.failed} failed.`, 'ok'); refresh() }
    } catch (e) { notify(e.message) }
    setBusy(false)
  }
  const used = Object.values(map).filter(Boolean)
  const dup = used.find((f, i) => used.indexOf(f) !== i)

  return (
    <div className="pad narrow">
      <section className="card">
        <h2>Import requests from Excel / CSV</h2>
        <p className="muted">Nothing is imported until you review the preview, map the columns and check for errors. Rows whose Request ID already exists are skipped, so re-importing the same file is safe.
          Values for Type, Status, Priority and Reason category must match the dropdown lists (add missing values under Settings first).</p>
        <input type="file" accept=".xlsx,.xlsm,.csv" onChange={(e) => { const f = e.target.files[0]; setFile(f); if (f) preview(f) }} />
        {pv && (
          <>
            {pv.sheets.length > 1 && <label className="field"><span>Sheet</span><select value={sheet} onChange={(e) => { setSheet(e.target.value); preview(file, e.target.value) }}>{pv.sheets.map((s) => <option key={s}>{s}</option>)}</select></label>}
            <h3>1. Preview (first {pv.rows.length} of {pv.total_rows} rows) and 2. map columns</h3>
            <div className="tablewrap"><table className="grid small">
              <thead><tr>{pv.headers.map((h) => <th key={h}>{h}
                <select value={map[h] || ''} onChange={(e) => { setMap({ ...map, [h]: e.target.value }); setRes(null) }}>
                  <option value="">(ignore)</option>{schema.fields.filter((f) => !f.readonly || f.name === 'request_id').map((f) => <option key={f.name} value={f.name}>{f.label}</option>)}
                </select></th>)}</tr></thead>
              <tbody>{pv.rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</tbody></table></div>
            {dup && <div className="banner error">Two columns are mapped to the same field ({dup}). Please fix before importing.</div>}
            <h3>3. Check, then import</h3>
            <div className="row">
              <button disabled={busy || !!dup} onClick={() => run(true)}>Check for errors (imports nothing)</button>
              <button className="primary" disabled={busy || !!dup || !res || !res.dry_run || !res.added} onClick={() => window.confirm(`Import ${res.added} requests now?`) && run(false)}>Import {res?.dry_run ? res.added : ''} rows</button>
            </div>
          </>)}
        {res && (
          <div className={'result ' + (res.failed ? 'warn' : 'ok')}>
            <b>{res.dry_run ? 'Check result (nothing imported yet)' : 'Import complete'}:</b> {res.added} {res.dry_run ? 'ready to add' : 'added'}, {res.skipped} skipped (already exist), {res.failed} failed - of {res.total} rows.
            {res.errors.length > 0 && <table className="grid small"><thead><tr><th>Row</th><th>Problem</th></tr></thead><tbody>{res.errors.map((e, i) => <tr key={i}><td>{e.row}</td><td>{e.message}</td></tr>)}</tbody></table>}
          </div>)}
      </section>
      <section className="card">
        <h2>Export data</h2>
        <p className="muted">Download any collection. Open CSV files in Excel; JSON is for migrating to company hosting.</p>
        <table className="grid small"><tbody>{COLLECTIONS.map(([c, l]) => (
          <tr key={c}><td>{l}</td><td><a href={`/api/export/${c}?format=csv`}>CSV</a></td><td><a href={`/api/export/${c}?format=json`}>JSON</a></td></tr>))}</tbody></table>
        <p className="muted">To export just the filtered requests you see, use "Export CSV" on the Requests tab. The materials summary has its own Export button.</p>
      </section>
    </div>
  )
}
