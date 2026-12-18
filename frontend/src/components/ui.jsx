import { useCallback, useEffect, useState } from 'react'
import { api } from '../api.js'

// Loads data from the API and exposes loading / error / reload states.
export function useData(path, deps = []) {
  const [state, setState] = useState({ data: null, loading: true, error: '' })
  const load = useCallback(() => {
    if (!path) return
    setState((s) => ({ ...s, loading: true, error: '' }))
    api(path).then((data) => setState({ data, loading: false, error: '' }))
      .catch((e) => setState({ data: null, loading: false, error: e.message }))
  }, [path])
  useEffect(load, [load, ...deps])
  return { ...state, reload: load }
}

export const Badge = ({ v, children }) => <span className={`badge b-${v}`}>{children || v}</span>

export const Kpi = ({ label, value, sub, tone }) => (
  <div className="card kpi"><div className="label">{label}</div><div className={`val ${tone || ''}`}>{value}</div>{sub && <div className="sub">{sub}</div>}</div>
)

export const Card = ({ title, right, children }) => (
  <div className="card">{(title || right) && <div className="top" style={{ marginBottom: 8 }}><h2>{title}</h2>{right}</div>}{children}</div>
)

export const Async = ({ s, children }) => {
  if (s.loading && !s.data) return <div className="empty">Loading…</div>
  if (s.error) return <div className="card"><div className="err">{s.error}</div><button className="btn ghost sm" onClick={s.reload}>Try again</button></div>
  return s.data ? children(s.data) : null
}

export const Field = ({ label, children }) => <div><label>{label}</label>{children}</div>
