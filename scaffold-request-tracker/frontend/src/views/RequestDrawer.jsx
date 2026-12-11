import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'
import { Field, StatusBadge } from '../components.jsx'
import { fmtTime, today } from '../util.js'

const blank = (s) => ({
  request_type: s.settings.request_types[0], status: s.settings.statuses[0],
  priority: s.settings.priorities[Math.min(2, s.settings.priorities.length - 1)], date_requested: today(),
})

export default function RequestDrawer({ id, schema, listVersion, onClose, onOpen, onChanged, notify }) {
  const isNew = id === 'new'
  const [rec, setRec] = useState(null)
  const [form, setForm] = useState(isNew ? blank(schema) : null)
  const [tab, setTab] = useState('details')
  const [err, setErr] = useState(null)
  const [stale, setStale] = useState(false)
  const [saving, setSaving] = useState(false)

  const load = useCallback(() => api('/requests/' + id).then((r) => { setRec(r); setForm(r); setStale(false); setErr(null) })
    .catch((e) => setErr({ message: e.message })), [id])
  useEffect(() => { if (!isNew) load() }, [isNew, load])

  const dirty = form && (isNew || schema.fields.some((f) => (form[f.name] ?? '') !== (rec?.[f.name] ?? '')))
  useEffect(() => {
    if (!rec || listVersion == null || listVersion === rec.version) return
    if (!dirty) load(); else setStale(true)
  }, [listVersion]) // eslint-disable-line

  const close = () => { if (!dirty || window.confirm('Close without saving your changes?')) onClose() }
  const set = (n, v) => setForm((p) => ({ ...p, [n]: v }))

  const save = async () => {
    setSaving(true); setErr(null)
    try {
      if (isNew) {
        const body = {}
        schema.fields.forEach((f) => { if (!f.readonly && form[f.name] !== undefined) body[f.name] = form[f.name] })
        const r = await api('/requests', { method: 'POST', body })
        notify(`Created ${r.request_id}. You can now add materials.`, 'ok')
        onChanged(); onOpen(r.request_id)
      } else {
        const changes = {}
        schema.fields.forEach((f) => { if (!f.readonly && (form[f.name] ?? '') !== (rec[f.name] ?? '')) changes[f.name] = form[f.name] ?? '' })
        const r = await api('/requests/' + id, { method: 'PATCH', body: { changes, version: rec.version } })
        setRec(r); setForm(r); setStale(false)
        notify('Saved.', 'ok'); onChanged()
      }
    } catch (e) { setErr({ message: e.message, conflict: e.status === 409 }) }
    setSaving(false)
  }

  const quick = async (status, text) => {
    if (!window.confirm(text)) return
    try { const r = await api('/requests/' + id, { method: 'PATCH', body: { changes: { status }, version: rec.version } }); setRec(r); setForm(r); onChanged() }
    catch (e) { setErr({ message: e.message, conflict: e.status === 409 }) }
  }
  const del = async () => {
    if (!window.confirm(`Delete request ${id}? It will be hidden from the app (the record and its history are kept).`)) return
    try { await api('/requests/' + id, { method: 'DELETE' }); onChanged(); onClose() } catch (e) { setErr({ message: e.message }) }
  }

  const groups = []
  schema.fields.forEach((f) => { let g = groups.find((x) => x.name === f.group); if (!g) groups.push((g = { name: f.group, fields: [] })); g.fields.push(f) })
  const linkHint = form && form.request_type !== 'New'

  return (
    <div className="overlay" onMouseDown={(e) => { if (e.target === e.currentTarget) close() }}>
      <aside className="drawer" role="dialog" aria-label="Request details">
        <div className="drawer-head">
          <div>
            <h2>{isNew ? 'New scaffold request' : id}</h2>
            {rec && <div className="sub">{rec.request_type} <StatusBadge status={rec.status} /> - last updated {fmtTime(rec.updated_at)} by {rec.updated_by}</div>}
          </div>
          <button onClick={close} aria-label="Close">Close</button>
        </div>
        {!isNew && <div className="tabs small">{['details', 'materials', 'history'].map((t) => <button key={t} className={tab === t ? 'on' : ''} onClick={() => setTab(t)}>{t[0].toUpperCase() + t.slice(1)}</button>)}</div>}
        {err && (
          <div className="banner error">{err.message}
            {err.conflict && <button className="light" onClick={load}>Reload latest</button>}
          </div>)}
        {stale && !err && <div className="banner warn">Someone else changed this request while you were editing. <button className="light" onClick={load}>Reload latest (discards your edits)</button></div>}
        <div className="drawer-body">
          {!form ? <p className="muted">Loading...</p> : tab === 'details' ? (
            <>
              {linkHint && <p className="hint">This is a {form.request_type} request. Enter the existing scaffold's tag or request ID under "Linked scaffold".</p>}
              {groups.map((g) => (
                <section key={g.name}><h3>{g.name}</h3>
                  <div className="fields">{g.fields.map((f) => <Field key={f.name} f={f} value={form[f.name]} onChange={(v) => set(f.name, v)} options={f.options ? schema.settings[f.options] : []} />)}</div>
                </section>))}
            </>
          ) : tab === 'materials' ? <Materials rid={id} schema={schema} notify={notify} />
            : <History rid={id} version={rec?.version} />}
        </div>
        {tab === 'details' && form && (
          <div className="drawer-foot">
            {!isNew && <>
              <button className="danger" onClick={del}>Delete</button>
              {rec.status !== 'Cancelled' && <button className="danger" onClick={() => quick('Cancelled', `Cancel request ${id}? You can set the status back later.`)}>Cancel request</button>}
              {!['Completed', 'Cancelled'].includes(rec.status) && <button onClick={() => quick('Completed', `Mark ${id} as Completed?`)}>Mark completed</button>}
            </>}
            <div className="spacer" />
            <button className="primary" disabled={saving || !dirty} onClick={save}>{saving ? 'Saving...' : isNew ? 'Create request' : 'Save changes'}</button>
          </div>)}
      </aside>
    </div>
  )
}

function History({ rid, version }) {
  const [rows, setRows] = useState(null)
  useEffect(() => { api(`/requests/${rid}/history`).then(setRows).catch(() => setRows([])) }, [rid, version])
  if (!rows) return <p className="muted">Loading...</p>
  return (
    <table className="grid small"><thead><tr><th>When</th><th>Who</th><th>What</th><th>From</th><th>To</th></tr></thead>
      <tbody>{rows.map((h) => <tr key={h.history_id}><td className="nowrap">{fmtTime(h.changed_at)}</td><td>{h.changed_by}</td><td>{h.field}</td><td>{h.old_value}</td><td>{h.new_value}</td></tr>)}
        {!rows.length && <tr><td colSpan="5" className="muted center">No history yet.</td></tr>}</tbody></table>
  )
}

function Materials({ rid, schema, notify }) {
  const [rows, setRows] = useState(null)
  const [draft, setDraft] = useState({ item_type: schema.settings.item_types[0], quantity_required: 1, unit: 'ea' })
  const load = useCallback(() => api('/materials?request_id=' + rid).then(setRows).catch((e) => notify(e.message)), [rid, notify])
  useEffect(() => { load() }, [load])
  const types = schema.settings.item_types
  const add = async () => {
    try { await api('/materials', { method: 'POST', body: { ...draft, request_id: rid } }); setDraft({ ...draft, item_name: '', size_or_spec: '' }); load() } catch (e) { notify(e.message) }
  }
  const patch = async (m, field, value) => {
    if ((m[field] ?? '') === value || String(m[field] ?? '') === String(value)) return
    try { await api('/materials/' + m.material_id, { method: 'PATCH', body: { changes: { [field]: value }, version: m.version } }) } catch (e) { notify(e.message) }
    load()
  }
  const remove = async (m) => { if (window.confirm(`Remove ${m.item_name} from this request?`)) { try { await api('/materials/' + m.material_id, { method: 'DELETE' }); load() } catch (e) { notify(e.message) } } }
  if (!rows) return <p className="muted">Loading...</p>
  const cell = (m, f, type = 'text') => <input key={m.version + f} type={type} min="0" defaultValue={m[f] ?? ''} onBlur={(e) => patch(m, f, e.target.value)} />
  return (
    <>
      <table className="grid small mat"><thead><tr><th>Item</th><th>Type</th><th>Size / spec</th><th>Required</th><th>Issued</th><th>Returned</th><th>Unit</th><th /></tr></thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.material_id}>
              <td>{cell(m, 'item_name')}</td>
              <td><select key={m.version} defaultValue={m.item_type || ''} onChange={(e) => patch(m, 'item_type', e.target.value)}><option value="" />{[...new Set([...types, m.item_type].filter(Boolean))].map((t) => <option key={t}>{t}</option>)}</select></td>
              <td>{cell(m, 'size_or_spec')}</td><td>{cell(m, 'quantity_required', 'number')}</td><td>{cell(m, 'quantity_issued', 'number')}</td><td>{cell(m, 'quantity_returned', 'number')}</td><td>{cell(m, 'unit')}</td>
              <td><button className="danger" onClick={() => remove(m)}>Remove</button></td>
            </tr>))}
          <tr className="newrow">
            <td><input placeholder="Item name" value={draft.item_name || ''} onChange={(e) => setDraft({ ...draft, item_name: e.target.value })} /></td>
            <td><select value={draft.item_type} onChange={(e) => setDraft({ ...draft, item_type: e.target.value })}>{types.map((t) => <option key={t}>{t}</option>)}</select></td>
            <td><input placeholder="Size / spec" value={draft.size_or_spec || ''} onChange={(e) => setDraft({ ...draft, size_or_spec: e.target.value })} /></td>
            <td><input type="number" min="0" value={draft.quantity_required} onChange={(e) => setDraft({ ...draft, quantity_required: e.target.value })} /></td>
            <td /><td />
            <td><input value={draft.unit || ''} onChange={(e) => setDraft({ ...draft, unit: e.target.value })} /></td>
            <td><button className="primary" onClick={add} disabled={!draft.item_name}>Add</button></td>
          </tr>
        </tbody></table>
      {!rows.length && <p className="muted">No materials yet. Add what is needed to erect, modify or dismantle this scaffold.</p>}
    </>
  )
}
