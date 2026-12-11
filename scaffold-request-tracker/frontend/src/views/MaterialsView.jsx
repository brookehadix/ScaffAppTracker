import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { downloadCsv, today } from '../util.js'

export default function MaterialsView({ schema, onOpen, notify, tick }) {
  const [q, setQ] = useState('')
  const [type, setType] = useState('')
  const [closed, setClosed] = useState(false)
  const [rows, setRows] = useState(null)

  useEffect(() => {
    const p = new URLSearchParams({ q, item_type: type, include_closed: closed ? '1' : '' })
    api('/materials/summary?' + p).then(setRows).catch((e) => notify(e.message))
  }, [q, type, closed, tick, notify])

  const cols = [['item_name', 'Item'], ['item_type', 'Type'], ['size_or_spec', 'Size / spec'], ['unit', 'Unit'], ['required', 'Required'], ['issued', 'Issued'],
    ['returned', 'Returned'], ['still_to_issue', 'Still to issue'], ['out_on_site', 'Out on site'], ['requests', 'Requests']]
  const sum = (k) => (rows || []).reduce((a, r) => a + r[k], 0)

  return (
    <div className="pad">
      <div className="toolbar">
        <h2>Material summary</h2><div className="spacer" />
        <input placeholder="Search item / size..." value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={type} onChange={(e) => setType(e.target.value)}><option value="">All types</option>{schema.settings.item_types.map((t) => <option key={t}>{t}</option>)}</select>
        <label className="inline"><input type="checkbox" checked={closed} onChange={(e) => setClosed(e.target.checked)} /> Include completed / cancelled</label>
        <button disabled={!rows} onClick={() => downloadCsv(`materials_summary_${today()}.csv`, cols.map(([k, l]) => ({ label: l, get: (r) => (k === 'requests' ? r.requests.join('; ') : r[k]) })), rows)}>Export CSV</button>
      </div>
      <p className="muted">Totals across {closed ? 'all' : 'active'} requests. "Still to issue" = required - issued. "Out on site" = issued - returned.</p>
      {!rows ? <p className="muted">Loading...</p> : (
        <div className="tablewrap"><table className="grid">
          <thead><tr>{cols.map(([k, l]) => <th key={k}>{l}</th>)}</tr></thead>
          <tbody>
            {rows.map((r, i) => (
              <tr key={i}>{cols.map(([k]) => k === 'requests'
                ? <td key={k}>{r.requests.map((id) => <button key={id} className="link" onClick={() => onOpen(id)}>{id}</button>)}</td>
                : <td key={k} className={typeof r[k] === 'number' ? 'num' : ''}>{r[k]}</td>)}</tr>))}
            {!rows.length && <tr><td colSpan={cols.length} className="muted center">No materials found.</td></tr>}
            {!!rows.length && <tr className="total"><td colSpan="4">Totals</td><td className="num">{sum('required')}</td><td className="num">{sum('issued')}</td><td className="num">{sum('returned')}</td><td className="num">{sum('still_to_issue')}</td><td className="num">{sum('out_on_site')}</td><td /></tr>}
          </tbody></table></div>)}
    </div>
  )
}
