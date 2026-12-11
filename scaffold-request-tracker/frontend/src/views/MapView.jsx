import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from '../api.js'
import { MARKER_COLORS } from '../util.js'

export default function MapView({ schema, requests, onOpen, notify, tick }) {
  const [maps, setMaps] = useState(null)
  const [mapId, setMapId] = useState('')
  const [markers, setMarkers] = useState([])
  const [layers, setLayers] = useState(Object.fromEntries(schema.marker_states.map((s) => [s, true])))
  const [placing, setPlacing] = useState(null)
  const [pick, setPick] = useState({ request_id: '', shape: 'point', state: 'Planned' })
  const [sel, setSel] = useState(null)
  const [drag, setDrag] = useState(null)
  const wrap = useRef(null)

  useEffect(() => { api('/site-maps').then((m) => { setMaps(m); setMapId((cur) => cur || m[0]?.site_map_id || '') }).catch((e) => notify(e.message)) }, [notify, tick])
  const loadMarkers = useCallback(() => mapId && api('/markers?site_map_id=' + mapId).then(setMarkers).catch((e) => notify(e.message)), [mapId, notify])
  useEffect(() => { if (!drag) loadMarkers() }, [loadMarkers, tick]) // eslint-disable-line

  if (!maps) return <p className="muted pad">Loading...</p>
  if (!maps.length) return <div className="pad"><p>No site map yet. Go to <b>Settings - Site maps</b> and upload a plan image (PNG or JPG).</p></div>

  const reqById = Object.fromEntries(requests.map((r) => [r.request_id, r]))
  const visible = markers.filter((m) => reqById[m.request_id] && layers[m.state])
  const placed = new Set(markers.map((m) => m.request_id))
  const available = requests.filter((r) => !placed.has(r.request_id) && !schema.closed_statuses.includes(r.status))
  const selected = markers.find((m) => m.marker_id === sel)

  const pct = (e) => {
    const b = wrap.current.getBoundingClientRect()
    return { x: Math.min(100, Math.max(0, ((e.clientX - b.left) / b.width) * 100)), y: Math.min(100, Math.max(0, ((e.clientY - b.top) / b.height) * 100)) }
  }
  const place = async (e) => {
    if (!placing) return
    const { x, y } = pct(e)
    try {
      const m = await api('/markers', { method: 'POST', body: { request_id: placing.request_id, site_map_id: mapId, x, y, shape: placing.shape, state: placing.state } })
      setPlacing(null); setPick({ ...pick, request_id: '' }); await loadMarkers(); setSel(m.marker_id)
    } catch (err) { notify(err.message) }
  }
  const down = (e, m) => {
    if (placing) return
    e.stopPropagation(); e.currentTarget.setPointerCapture(e.pointerId)
    setDrag({ id: m.marker_id, sx: e.clientX, sy: e.clientY, x: m.x, y: m.y, moved: false })
  }
  const move = (e) => {
    if (!drag) return
    const moved = drag.moved || Math.hypot(e.clientX - drag.sx, e.clientY - drag.sy) > 4
    setDrag({ ...drag, moved, ...(moved ? pct(e) : {}) })
  }
  const up = async (m) => {
    const d = drag; setDrag(null)
    if (!d) return
    if (!d.moved) { setSel(m.marker_id); onOpen(m.request_id); return }
    setMarkers((ms) => ms.map((x) => (x.marker_id === m.marker_id ? { ...x, x: d.x, y: d.y } : x)))
    try { await api('/markers/' + m.marker_id, { method: 'PATCH', body: { changes: { x: d.x, y: d.y } } }) } catch (err) { notify(err.message); loadMarkers() }
  }
  const patchMarker = async (changes) => {
    try { await api('/markers/' + selected.marker_id, { method: 'PATCH', body: { changes } }); loadMarkers() } catch (err) { notify(err.message) }
  }
  const removeMarker = async () => {
    if (!window.confirm(`Remove the marker for ${selected.request_id} from this map? The request itself is not affected.`)) return
    try { await api('/markers/' + selected.marker_id, { method: 'DELETE' }); setSel(null); loadMarkers() } catch (err) { notify(err.message) }
  }

  return (
    <div className="pad mapview">
      <div className="toolbar">
        <select value={mapId} onChange={(e) => { setMapId(e.target.value); setSel(null) }}>{maps.map((m) => <option key={m.site_map_id} value={m.site_map_id}>{m.name}</option>)}</select>
        <div className="layers">
          <span className="muted">Layers:</span>
          {schema.marker_states.map((s) => (
            <label key={s} className="layer"><input type="checkbox" checked={layers[s]} onChange={(e) => setLayers({ ...layers, [s]: e.target.checked })} />
              <i style={{ background: MARKER_COLORS[s] }} />{s}</label>))}
          <button onClick={() => setLayers({ Current: true, Planned: false, 'Being Modified': true, 'Being Demolished': true })}>Current only</button>
          <button onClick={() => setLayers({ Current: false, Planned: true, 'Being Modified': false, 'Being Demolished': false })}>Future only</button>
          <button onClick={() => setLayers(Object.fromEntries(schema.marker_states.map((s) => [s, true])))}>All</button>
        </div>
      </div>
      <div className="placebar">
        <b>Add a request to the map:</b>
        <select value={pick.request_id} onChange={(e) => setPick({ ...pick, request_id: e.target.value })}>
          <option value="">Choose request...</option>
          {available.map((r) => <option key={r.request_id} value={r.request_id}>{r.request_id} - {r.reason.slice(0, 50)}</option>)}
        </select>
        <select value={pick.shape} onChange={(e) => setPick({ ...pick, shape: e.target.value })}><option value="point">Point</option><option value="rectangle">Rectangle</option></select>
        <select value={pick.state} onChange={(e) => setPick({ ...pick, state: e.target.value })}>{schema.marker_states.map((s) => <option key={s}>{s}</option>)}</select>
        <button className="primary" disabled={!pick.request_id} onClick={() => setPlacing(pick)}>Click map to place</button>
        {placing && <><span className="hint inline">Click on the map where {placing.request_id} goes.</span><button onClick={() => setPlacing(null)}>Cancel</button></>}
      </div>
      <div className="mapcols">
        <div className="mapscroll">
          <div className={'mapwrap' + (placing ? ' placing' : '')} ref={wrap} onClick={place}>
            <img src={`/api/site-maps/${mapId}/image`} alt="Site plan" draggable="false" />
            {visible.map((m) => {
              const d = drag && drag.id === m.marker_id ? drag : null
              const x = d && d.moved ? d.x : m.x, y = d && d.moved ? d.y : m.y
              const r = reqById[m.request_id]
              const rect = m.shape === 'rectangle'
              return (
                <div key={m.marker_id} className={'marker' + (rect ? ' rect' : '') + (sel === m.marker_id ? ' sel' : '')}
                  style={{ left: x + '%', top: y + '%', background: MARKER_COLORS[m.state], ...(rect ? { width: m.width + '%', height: m.height + '%' } : {}) }}
                  title={`${m.request_id} (${m.state})\n${r.request_type} - ${r.status}\n${r.reason}`}
                  onPointerDown={(e) => down(e, m)} onPointerMove={move} onPointerUp={() => up(m)} onClick={(e) => e.stopPropagation()}>
                  <span>{m.request_id.replace('SCF-', '')}</span>
                </div>)
            })}
          </div>
        </div>
        <div className="sidepanel">
          {selected ? (
            <>
              <h3>{selected.request_id}</h3>
              <p className="sub">{reqById[selected.request_id]?.reason}</p>
              <label className="field"><span>Marker state</span>
                <select value={selected.state} onChange={(e) => patchMarker({ state: e.target.value })}>{schema.marker_states.map((s) => <option key={s}>{s}</option>)}</select></label>
              <label className="field"><span>Shape</span>
                <select value={selected.shape} onChange={(e) => patchMarker({ shape: e.target.value })}><option value="point">Point</option><option value="rectangle">Rectangle</option></select></label>
              {selected.shape === 'rectangle' && <div className="fields">
                <label className="field"><span>Width %</span><input type="number" min="1" max="100" defaultValue={selected.width} key={selected.version + 'w'} onBlur={(e) => patchMarker({ width: e.target.value })} /></label>
                <label className="field"><span>Height %</span><input type="number" min="1" max="100" defaultValue={selected.height} key={selected.version + 'h'} onBlur={(e) => patchMarker({ height: e.target.value })} /></label></div>}
              <div className="row"><button onClick={() => onOpen(selected.request_id)}>Open request</button><button className="danger" onClick={removeMarker}>Remove marker</button></div>
            </>
          ) : <p className="muted">Click a marker to open its request. Drag a marker to move it.</p>}
          <h3>Legend</h3>
          {schema.marker_states.map((s) => <div key={s} className="layer"><i style={{ background: MARKER_COLORS[s] }} />{s}</div>)}
          <p className="muted">{visible.length} of {markers.length} markers shown.</p>
        </div>
      </div>
    </div>
  )
}
