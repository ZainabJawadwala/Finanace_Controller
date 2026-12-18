import { useEffect, useState } from 'react'
import { api, hasToken, setToken } from './api.js'
import Landing from './pages/Landing.jsx'
import Dashboard from './pages/Dashboard.jsx'
import Forecast from './pages/Forecast.jsx'
import Risk from './pages/Risk.jsx'
import Anomalies from './pages/Anomalies.jsx'
import Simulator from './pages/Simulator.jsx'
import Assistant from './pages/Assistant.jsx'
import Transactions from './pages/Transactions.jsx'
import Budgets from './pages/Budgets.jsx'
import Invoices from './pages/Invoices.jsx'
import Loans from './pages/Loans.jsx'
import Reports from './pages/Reports.jsx'

const PAGES = [
  ['Dashboard', Dashboard], ['Forecast', Forecast], ['Risk centre', Risk], ['Anomalies', Anomalies], ['What-if simulation', Simulator],
  ['Assistant', Assistant], ['Transactions', Transactions], ['Budgets', Budgets], ['Invoices', Invoices], ['Loans', Loans], ['Reports', Reports],
]

export default function App() {
  const [user, setUser] = useState(null), [ready, setReady] = useState(!hasToken())
  const [biz, setBiz] = useState([]), [bid, setBid] = useState(null), [page, setPage] = useState('Dashboard')
  const [theme, setTheme] = useState(localStorage.getItem('fc_theme') || 'light'), [err, setErr] = useState('')

  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem('fc_theme', theme) }, [theme])
  useEffect(() => { if (hasToken()) api('/auth/me').then(setUser).catch(() => setToken('')).finally(() => setReady(true)) }, [])
  const loadBiz = () => api('/businesses').then((b) => { setBiz(b); setBid((cur) => cur ?? b[0]?.id ?? null) }).catch((e) => setErr(e.message))
  useEffect(() => { if (user) loadBiz() }, [user])

  async function makeDemo() { setErr(''); try { const b = await api('/businesses/demo', { method: 'POST' }); await loadBiz(); setBid(b.id) } catch (e) { setErr(e.message) } }
  async function makeBlank() {
    const name = prompt('Business name?'); if (!name) return
    try { const b = await api('/businesses', { method: 'POST', body: { name } }); await loadBiz(); setBid(b.id) } catch (e) { setErr(e.message) }
  }

  if (!ready) return <div className="empty">Loading…</div>
  if (!user) return <Landing onAuth={setUser} />
  const Page = PAGES.find((p) => p[0] === page)[1]

  return (
    <div className="shell">
      <aside className="side">
        <div className="logo">FinControl AI<small>Financial controller</small></div>
        <nav className="nav">{PAGES.map(([n]) => <button key={n} className={n === page ? 'on' : ''} onClick={() => setPage(n)}>{n}</button>)}</nav>
      </aside>
      <main className="main">
        <div className="top">
          <h1>{page}</h1>
          <div className="tools">
            {biz.length > 0 && <select value={bid ?? ''} onChange={(e) => setBid(Number(e.target.value))} aria-label="Business" style={{ width: 240 }}>{biz.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}</select>}
            <button className="btn ghost sm" onClick={makeBlank}>New business</button>
            <button className="btn ghost sm" onClick={() => setTheme(theme === 'light' ? 'dark' : 'light')}>{theme === 'light' ? 'Dark mode' : 'Light mode'}</button>
            <button className="btn ghost sm" onClick={() => { setToken(''); location.reload() }}>Sign out ({user.name})</button>
          </div>
        </div>
        {err && <div className="err" role="alert">{err}</div>}
        {bid ? <Page bid={bid} role={user.role} /> : (
          <div className="card empty"><h2>No business yet</h2><p>Load the synthetic demo business to explore every feature, or create your own and import a CSV.</p>
            <button className="btn" onClick={makeDemo}>Load demo business</button></div>)}
      </main>
    </div>
  )
}
