// Company palette
export const PALETTE = { smoke: '#A1AFB3', amber: '#FFBF33', lime: '#9EDE24', flame: '#FF8D00', burnt: '#C96100' }

// Request status -> palette colour (unknown / admin-added statuses fall back to Smoke)
export const STATUS_COLORS = {
  Requested: PALETTE.smoke, Approved: PALETTE.amber, Scheduled: PALETTE.amber, 'In Progress': PALETTE.amber,
  Blocked: PALETTE.burnt, Modified: PALETTE.flame, Completed: PALETTE.lime, Cancelled: '#D5DCDE',
}
export const statusColor = (s) => STATUS_COLORS[s] || PALETTE.smoke
export const textOn = (bg) => (bg === PALETTE.burnt ? '#fff' : '#1d2a30')

export const MARKER_COLORS = { Current: PALETTE.lime, Planned: PALETTE.smoke, 'Being Modified': PALETTE.amber, 'Being Demolished': PALETTE.burnt }

// Priority badges are intentionally NOT palette colours so they read separately from status
export const PRIORITY_COLORS = ['#B3261E', '#E8590C', '#2F6DB5', '#6B7A80']
export const priorityColor = (list, p) => { const i = list.indexOf(p); return i < 0 ? '#6B7A80' : PRIORITY_COLORS[Math.min(i, 3)] }

export const today = () => new Date().toISOString().slice(0, 10)
export const isOpen = (r, closed) => !closed.includes(r.status)
export const isOverdue = (r, closed) => isOpen(r, closed) && r.needed_by && r.needed_by < today()

export function downloadCsv(filename, cols, rows) {
  const esc = (v) => { const s = v == null ? '' : String(v); return /[",\n\r]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s }
  const text = '﻿' + [cols.map((c) => esc(c.label)).join(','), ...rows.map((r) => cols.map((c) => esc(c.get ? c.get(r) : r[c.name])).join(','))].join('\r\n')
  const a = document.createElement('a')
  a.href = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }))
  a.download = filename
  a.click()
  URL.revokeObjectURL(a.href)
}

export const fmtTime = (iso) => (iso ? new Date(iso).toLocaleString() : '')
