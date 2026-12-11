import { statusColor, textOn, priorityColor } from './util.js'

export const StatusBadge = ({ status }) => {
  const bg = statusColor(status)
  return <span className="badge" style={{ background: bg, color: textOn(bg), textDecoration: status === 'Cancelled' ? 'line-through' : 'none' }}>{status}</span>
}
export const PriorityBadge = ({ priority, list }) => (
  <span className="badge" style={{ background: priorityColor(list, priority), color: '#fff' }}>{priority}</span>
)

export function Field({ f, value, onChange, options }) {
  const v = value ?? ''
  let input
  if (f.type === 'select') {
    const opts = options.includes(v) || !v ? options : [v, ...options]
    input = <select value={v} onChange={(e) => onChange(e.target.value)}><option value="">-</option>{opts.map((o) => <option key={o}>{o}</option>)}</select>
  } else if (f.type === 'textarea') {
    input = <textarea rows={3} value={v} onChange={(e) => onChange(e.target.value)} />
  } else if (f.type === 'date') {
    input = <input type="date" value={v} onChange={(e) => onChange(e.target.value)} />
  } else if (f.type === 'number') {
    input = <input type="number" min="0" step="any" value={v} onChange={(e) => onChange(e.target.value)} />
  } else {
    input = <input type="text" value={v} disabled={f.readonly} onChange={(e) => onChange(e.target.value)} />
  }
  return (
    <label className={'field' + (f.type === 'textarea' ? ' wide' : '')}>
      <span>{f.label}{f.required && <b className="req"> *</b>}</span>
      {input}
      {f.help && <small>{f.help}</small>}
    </label>
  )
}
