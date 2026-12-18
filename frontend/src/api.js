// Tiny fetch wrapper: adds the JWT token, turns errors into readable messages.
let token = localStorage.getItem('fc_token') || ''
export const setToken = (t) => { token = t; t ? localStorage.setItem('fc_token', t) : localStorage.removeItem('fc_token') }
export const hasToken = () => !!token

export async function api(path, { method = 'GET', body, form } = {}) {
  const headers = token ? { Authorization: `Bearer ${token}` } : {}
  if (body) headers['Content-Type'] = 'application/json'
  const res = await fetch(`/api/v1${path}`, { method, headers, body: form || (body ? JSON.stringify(body) : undefined) })
  if (res.status === 401 && token) { setToken(''); location.reload() }
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const d = data.detail
    throw new Error(typeof d === 'string' ? d : Array.isArray(d) ? d.map((e) => `${e.loc?.slice(-1)}: ${e.msg}`).join('; ') : 'Request failed')
  }
  return data
}

export async function download(path, filename) {
  const res = await fetch(`/api/v1${path}`, { headers: { Authorization: `Bearer ${token}` } })
  if (!res.ok) throw new Error('Download failed')
  const url = URL.createObjectURL(await res.blob())
  const a = Object.assign(document.createElement('a'), { href: url, download: filename })
  a.click(); URL.revokeObjectURL(url)
}

export const inr = (v) => (v == null ? '-' : '₹' + Math.round(v).toLocaleString('en-IN'))
export const inrShort = (v) => {
  if (v == null) return '-'
  const a = Math.abs(v), s = v < 0 ? '-' : ''
  return a >= 1e7 ? `${s}₹${(a / 1e7).toFixed(2)}Cr` : a >= 1e5 ? `${s}₹${(a / 1e5).toFixed(2)}L` : `${s}₹${Math.round(a).toLocaleString('en-IN')}`
}
