import { useMemo, useState } from 'react'
import { StatusBadge, PriorityBadge } from '../components.jsx'
import { downloadCsv, isOverdue, isOpen, today } from '../util.js'

const PAGE = 100
const TABS = [['active', 'Active'], ['modified', 'Modified'], ['completed', 'Completed'], ['cancelled', 'Cancelled'], ['all', 'All']]
const inTab = (r, t) => t === 'all' || (t === 'active' ? !['Modified', 'Completed', 'Cancelled'].includes(r.status) : r.status === t[0].toUpperCase() + t.slice(1))
const EMPTY = { q: '', type: '', status: '', priority: '', requester: '', site: '', from: '', to: '' }

export default function RequestsView({ schema, requests, onOpen }) {
  const { priorities, request_types, statuses } = schema.settings
  const closed = schema.closed_statuses
  const [tab, setTab] = useState('active')
  const [f, setF] = useState(EMPTY)
  const [sort, setSort] = useState({ key: 'default', dir: 1 })
  const [page, setPage] = useState(0)
  const [mode, setMode] = useState('table')
  const set = (k, v) => { setF({ ...f, [k]: v }); setPage(0) }

  const requesters = useMemo(() => [...new Set(requests.map((r) => r.requested_by_name))].sort(), [requests])
  const counts = useMemo(() => Object.fromEntries(TABS.map(([t]) => [t, requests.filter((r) => inTab(r, t)).length])), [requests])

  const rows = useMemo(() => {
    const q = f.q.toLowerCase().trim()
    const site = f.site.toLowerCase().trim()
    let out = requests.filter((r) => {
      if (!inTab(r, tab)) return false
      if (f.type && r.request_type !== f.type) return false
      if (f.status && r.status !== f.status) return false
      if (f.priority && r.priority !== f.priority) return false
      if (f.requester && r.requested_by_name !== f.requester) return false
      if (site && !`${r.site || ''} ${r.area || ''} ${r.unit || ''}`.toLowerCase().includes(site)) return false
      if (f.from && (!r.needed_by || r.needed_by < f.from)) return false
      if (f.to && (!r.needed_by || r.needed_by > f.to)) return false
      if (q && !r._s) r._s = schema.fields.map((x) => r[x.name] ?? '').join(' ').toLowerCase()
      return !q || r._s.includes(q)
    })
    const pr = (r) => { const i = priorities.indexOf(r.priority); return i < 0 ? 99 : i }
    const nb = (r) => r.needed_by || '9999-99-99'
    const keyFn = {
      default: (r) => [pr(r), nb(r)], priority: (r) => [pr(r)], needed_by: (r) => [nb(r)],
    }[sort.key] || ((r) => [String(r[sort.key] ?? '').toLowerCase()])
    return [...out].sort((a, b) => {
      const x = keyFn(a), y = keyFn(b)
      for (let i = 0; i < x.length; i++) if (x[i] !== y[i]) return (x[i] < y[i] ? -1 : 1) * sort.dir
      return a.request_id < b.request_id ? -1 : 1
    })
  }, [requests, tab, f, sort, priorities, schema.fields])

  const people = useMemo(() => {
    const m = {}
    for (const r of requests) {
      const k = `${r.requested_by_name}||${r.requested_by_company_or_craft || ''}`
      const g = (m[k] ||= { name: r.requested_by_name, company: r.requested_by_company_or_craft || '', total: 0, open: 0, overdue: 0 })
      g.total++
      if (isOpen(r, closed)) g.open++
      if (isOverdue(r, closed)) g.overdue++
    }
    return Object.values(m).sort((a, b) => b.open - a.open || b.total - a.total)
  }, [requests, closed])

  const th = (key, label) => (
    <th onClick={() => { setSort({ key, dir: sort.key === key ? -sort.dir : 1 }); setPage(0) }} className="sortable">
      {label}{sort.key === key ? (sort.dir > 0 ? ' ▲' : ' ▼') : ''}
    </th>
  )
  const pages = Math.max(1, Math.ceil(rows.length / PAGE))
  const cur = Math.min(page, pages - 1)
  const exportCsv = () => downloadCsv(`scaffold_requests_${today()}.csv`,
    schema.fields.map((x) => ({ name: x.name, label: x.name })), rows)

  return (
    <div className="pad">
      <div className="toolbar">
        <div className="tabs">
          {TABS.map(([t, l]) => <button key={t} className={tab === t ? 'on' : ''} onClick={() => { setTab(t); setPage(0) }}>{l} <span className="count">{counts[t]}</span></button>)}
        </div>
        <div className="spacer" />
        <div className="seg">
          <button className={mode === 'table' ? 'on' : ''} onClick={() => setMode('table')}>Table</button>
          <button className={mode === 'people' ? 'on' : ''} onClick={() => setMode('people')}>By person / company</button>
        </div>
        <button onClick={exportCsv}>Export CSV ({rows.length})</button>
        <button className="primary" onClick={() => onOpen('new')}>+ New request</button>
      </div>

      {mode === 'people' ? (
        <table className="grid"><thead><tr><th>Requested by</th><th>Company / craft</th><th>Open</th><th>Overdue</th><th>Total</th></tr></thead>
          <tbody>{people.map((p) => (
            <tr key={p.name + p.company} className="click" onClick={() => { setF({ ...EMPTY, requester: p.name }); setTab('all'); setMode('table') }}>
              <td>{p.name}</td><td>{p.company}</td><td>{p.open}</td><td>{p.overdue ? <b className="overdue-text">{p.overdue}</b> : 0}</td><td>{p.total}</td>
            </tr>))}</tbody></table>
      ) : (
        <>
          <div className="filters">
            <input placeholder="Search everything..." value={f.q} onChange={(e) => set('q', e.target.value)} />
            <select value={f.type} onChange={(e) => set('type', e.target.value)}><option value="">All types</option>{request_types.map((o) => <option key={o}>{o}</option>)}</select>
            <select value={f.status} onChange={(e) => set('status', e.target.value)}><option value="">Any status</option>{statuses.map((o) => <option key={o}>{o}</option>)}</select>
            <select value={f.priority} onChange={(e) => set('priority', e.target.value)}><option value="">Any priority</option>{priorities.map((o) => <option key={o}>{o}</option>)}</select>
            <select value={f.requester} onChange={(e) => set('requester', e.target.value)}><option value="">Anyone</option>{requesters.map((o) => <option key={o}>{o}</option>)}</select>
            <input placeholder="Site / area / unit" value={f.site} onChange={(e) => set('site', e.target.value)} />
            <label className="inline">Needed from <input type="date" value={f.from} onChange={(e) => set('from', e.target.value)} /></label>
            <label className="inline">to <input type="date" value={f.to} onChange={(e) => set('to', e.target.value)} /></label>
            <button onClick={() => { setF(EMPTY); setPage(0) }}>Clear</button>
          </div>
          <div className="tablewrap">
            <table className="grid">
              <thead><tr>{th('request_id', 'ID')}{th('request_type', 'Type')}{th('status', 'Status')}{th('priority', 'Priority')}{th('requested_by_name', 'Requested by')}{th('reason', 'Reason')}{th('area', 'Site / area')}{th('needed_by', 'Needed by')}{th('scaffold_tag', 'Tag')}</tr></thead>
              <tbody>
                {rows.slice(cur * PAGE, cur * PAGE + PAGE).map((r) => {
                  const od = isOverdue(r, closed)
                  return (
                    <tr key={r.request_id} className={'click' + (od ? ' overdue' : '')} onClick={() => onOpen(r.request_id)}>
                      <td className="nowrap"><b>{r.request_id}</b></td>
                      <td>{r.request_type}</td>
                      <td><StatusBadge status={r.status} /></td>
                      <td><PriorityBadge priority={r.priority} list={priorities} /></td>
                      <td>{r.requested_by_name}<div className="sub">{r.requested_by_company_or_craft}</div></td>
                      <td className="reason">{r.reason}</td>
                      <td>{[r.site, r.area, r.unit].filter(Boolean).join(' / ')}</td>
                      <td className="nowrap">{r.needed_by}{od && <span className="tag-overdue">OVERDUE</span>}</td>
                      <td>{r.scaffold_tag}</td>
                    </tr>)
                })}
                {!rows.length && <tr><td colSpan="9" className="muted center">No requests match these filters.</td></tr>}
              </tbody>
            </table>
          </div>
          <div className="pager">
            <button disabled={cur === 0} onClick={() => setPage(cur - 1)}>Previous</button>
            <span>Page {cur + 1} of {pages} - {rows.length} requests</span>
            <button disabled={cur >= pages - 1} onClick={() => setPage(cur + 1)}>Next</button>
          </div>
        </>
      )}
    </div>
  )
}
