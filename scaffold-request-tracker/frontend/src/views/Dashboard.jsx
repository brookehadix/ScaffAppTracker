import { useEffect, useState } from 'react'
import { api } from '../api.js'
import { statusColor, priorityColor, PALETTE } from '../util.js'

function Bars({ title, data, order, color }) {
  const keys = order ? [...order.filter((k) => k in data), ...Object.keys(data).filter((k) => !order.includes(k))] : Object.keys(data)
  const max = Math.max(1, ...Object.values(data))
  return (
    <section className="card"><h3>{title}</h3>
      {keys.map((k) => (
        <div className="bar" key={k}><span className="bl" title={k}>{k}</span>
          <span className="bt"><i style={{ width: (data[k] / max) * 100 + '%', background: color ? color(k) : '#3b6f86' }} /></span><b>{data[k]}</b></div>))}
      {!keys.length && <p className="muted">No data.</p>}
    </section>
  )
}

export default function Dashboard({ tick, notify, schema }) {
  const [d, setD] = useState(null)
  useEffect(() => { api('/dashboard').then(setD).catch((e) => notify(e.message)) }, [tick, notify])
  if (!d) return <p className="muted pad">Loading...</p>
  const tile = (label, v, color) => <div className="tile" style={{ borderTopColor: color }}><div className="tv">{v}</div><div className="tl">{label}</div></div>
  return (
    <div className="pad">
      <div className="tiles">
        {tile('Total requests', d.total, PALETTE.smoke)}{tile('Open requests', d.open, PALETTE.amber)}
        {tile('Overdue', d.overdue, PALETTE.burnt)}{tile('High priority (open)', d.high_priority_open, PALETTE.flame)}
      </div>
      <div className="cards">
        <Bars title="By status" data={d.by_status} order={d.status_order} color={statusColor} />
        <Bars title="By type" data={d.by_type} />
        <Bars title="By priority" data={d.by_priority} order={d.priority_order} color={(k) => priorityColor(schema.settings.priorities, k)} />
        <Bars title="By requester (top 10)" data={d.by_requester} />
        <Bars title="By site / area (top 10)" data={d.by_area} />
      </div>
    </div>
  )
}
