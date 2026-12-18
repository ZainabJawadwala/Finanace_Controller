import { useState } from 'react'
import { api, inr } from '../api.js'
import { Async, Badge, Card, Field, useData } from '../components/ui.jsx'

export default function Budgets({ bid }) {
  const s = useData(`/businesses/${bid}/budgets`, [bid])
  const [f, setF] = useState({ category: '', monthly_amount: '' }), [sug, setSug] = useState(null), [msg, setMsg] = useState('')
  async function add(e) { e.preventDefault(); try { await api(`/businesses/${bid}/budgets`, { method: 'POST', body: { category: f.category, monthly_amount: Number(f.monthly_amount) } }); setF({ category: '', monthly_amount: '' }); s.reload() } catch (x) { setMsg(x.message) } }
  async function suggest() { setSug(await api(`/businesses/${bid}/budgets/suggest`, { method: 'POST' })) }
  return (
    <div className="stack">
      <Card title="Add a monthly budget"><form className="form" onSubmit={add}>
        <Field label="Category"><input value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })} required minLength={2} /></Field>
        <Field label="Monthly limit (₹)"><input type="number" min="1" value={f.monthly_amount} onChange={(e) => setF({ ...f, monthly_amount: e.target.value })} required /></Field>
        <button className="btn">Save budget</button><button type="button" className="btn ghost" onClick={suggest}>Suggest from history</button></form>
        {msg && <div className="err">{msg}</div>}
        {sug && <div className="notice" style={{ marginTop: 10 }}>Suggested (90th percentile of last 6 months + 5%): {sug.map((x) => `${x.category} ${inr(x.suggested)}`).join(' · ')}</div>}</Card>
      <Async s={s}>{(rows) => rows.length === 0 ? <div className="card empty">No budgets yet.</div> : (
        <Card title="This month: actual versus plan"><div className="stack">{rows.map((b) => (
          <div key={b.id}><div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}><span>{b.category} <Badge v={b.status} /></span><span className="num small">{inr(b.spent)} of {inr(b.budget)}</span></div>
            <div className="meter"><i className={b.status} style={{ width: `${Math.min(100, b.utilisation * 100)}%` }} /></div>
            <div className="small muted">{(b.utilisation * 100).toFixed(0)}% used. Projected month-end {inr(b.projected_month_end)}{b.will_exceed ? ' (likely to exceed budget)' : ''}.</div></div>))}</div></Card>)}</Async>
    </div>
  )
}
