export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status }
}

export async function api(path, { method = 'GET', body, form } = {}) {
  const o = { method, headers: {} }
  if (body !== undefined) { o.body = JSON.stringify(body); o.headers['Content-Type'] = 'application/json' }
  if (form) o.body = form
  let res
  try { res = await fetch('/api' + path, o) }
  catch { throw new ApiError('Cannot reach the server. Is the start.bat window still open?', 0) }
  if (!res.ok) {
    let msg = 'Something went wrong. Please try again.'
    try { const j = await res.json(); if (typeof j.detail === 'string') msg = j.detail } catch { /* ignore */ }
    throw new ApiError(msg, res.status)
  }
  return res.json()
}
