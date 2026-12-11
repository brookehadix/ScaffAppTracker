import { useEffect, useState } from 'react'
import { api } from '../api.js'

function ListEditor({ k, label, values, reloadSchema, notify }) {
  const [text, setText] = useState(values.join('\n'))
  useEffect(() => setText(values.join('\n')), [values])
  const save = async () => {
    try { await api('/settings/' + k, { method: 'PUT', body: { values: text.split('\n') } }); notify(`${label} saved.`, 'ok'); reloadSchema() } catch (e) { notify(e.message) }
  }
  return (
    <section className="card"><h3>{label}</h3>
      <textarea rows={Math.max(4, values.length + 1)} value={text} onChange={(e) => setText(e.target.value)} />
      <button disabled={text.trim() === values.join('\n')} onClick={save}>Save</button></section>
  )
}

export default function Settings({ schema, me, notify, reloadSchema, refresh }) {
  const [maps, setMaps] = useState([])
  const [name, setName] = useState('')
  const [file, setFile] = useState(null)
  const loadMaps = () => api('/site-maps').then(setMaps).catch((e) => notify(e.message))
  useEffect(() => { loadMaps() }, []) // eslint-disable-line

  const upload = async () => {
    const fd = new FormData(); fd.append('name', name); fd.append('file', file)
    try { await api('/site-maps', { method: 'POST', form: fd }); setName(''); setFile(null); document.getElementById('mapfile').value = ''; notify('Map uploaded.', 'ok'); loadMaps() } catch (e) { notify(e.message) }
  }
  const rename = async (m) => { const n = window.prompt('New map name', m.name); if (n && n !== m.name) { try { await api('/site-maps/' + m.site_map_id, { method: 'PATCH', body: { name: n } }); loadMaps() } catch (e) { notify(e.message) } } }
  const remove = async (m) => { if (window.confirm(`Delete the map "${m.name}" and its markers? Requests are not affected.`)) { try { await api('/site-maps/' + m.site_map_id, { method: 'DELETE' }); loadMaps() } catch (e) { notify(e.message) } } }
  const demo = async (load) => {
    if (!load && !window.confirm('Remove all demo requests, materials, markers and the demo map? Your real data is not touched.')) return
    try { const r = await api('/demo', { method: load ? 'POST' : 'DELETE' }); notify(load ? 'Demo data loaded.' : `Removed ${r.removed} demo records.`, 'ok'); refresh(); loadMaps() } catch (e) { notify(e.message) }
  }

  return (
    <div className="pad narrow">
      <p className="muted">Signed in as <b>{me?.email}</b> ({me?.env} mode). Changes to lists apply to the dropdowns right away. Renaming a value here does not rename it on existing requests.</p>
      <h2>Dropdown lists <span className="muted small">(one value per line)</span></h2>
      <div className="cards">{Object.entries(schema.setting_labels).map(([k, l]) => <ListEditor key={k} k={k} label={l} values={schema.settings[k]} reloadSchema={reloadSchema} notify={notify} />)}</div>
      <section className="card">
        <h2>Site maps</h2>
        <table className="grid small"><tbody>{maps.map((m) => <tr key={m.site_map_id}><td>{m.name}</td><td><button onClick={() => rename(m)}>Rename</button> <button className="danger" onClick={() => remove(m)}>Delete</button></td></tr>)}
          {!maps.length && <tr><td className="muted">No maps yet.</td></tr>}</tbody></table>
        <div className="row"><input placeholder="Map name" value={name} onChange={(e) => setName(e.target.value)} />
          <input id="mapfile" type="file" accept=".png,.jpg,.jpeg,.webp" onChange={(e) => setFile(e.target.files[0])} />
          <button className="primary" disabled={!name || !file} onClick={upload}>Upload map</button></div>
        <p className="muted">PNG or JPG plan/drawing. For a PDF, export or screenshot the page as an image first.</p>
      </section>
      <section className="card">
        <h2>Demo data</h2>
        <p className="muted">Fake sample requests, materials and a sample map for trying things out. Clearing removes only the demo records.</p>
        <div className="row"><button onClick={() => demo(true)}>Load demo data</button><button className="danger" onClick={() => demo(false)}>Clear demo data</button></div>
      </section>
    </div>
  )
}
