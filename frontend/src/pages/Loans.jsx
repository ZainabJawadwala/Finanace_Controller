import { useState } from 'react'
import { api, inr } from '../api.js'
import { Async, Card, Field, useData } from '../components/ui.jsx'

export default function Loans({ bid }) {
  const s = useData(`/businesses/${bid}/loans`, [bid])
  const [f, setF] = useState({ lender: '', principal: '', annual_rate: 11, tenure_months: 36, start_date: new Date().toISOString().slice(0, 10) }), [msg, setMsg] = useState(''), [calc, setCalc] = useState(null)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  async function add(e) { e.preventDefault(); setMsg(''); try { await api(`/businesses/${bid}/loans`, { method: 'POST', body: { ...f, principal: Number(f.principal), annual_rate: Number(f.annual_rate), tenure_months: Number(f.tenure_months) } }); s.reload() } catch (x) { setMsg(x.message) } }
  async function preview() { if (f.principal) setCalc(await api(`/calc/emi?principal=${f.principal}&rate=${f.annual_rate}&months=${f.tenure_months}`)) }
  return (
    <div className="stack">
      <Card title="Add a loan"><form className="form" onSubmit={add}>
        <Field label="Lender"><input value={f.lender} onChange={set('lender')} required /></Field><Field label="Principal (₹)"><input type="number" min="1" value={f.principal} onChange={set('principal')} required /></Field>
        <Field label="Rate % p.a."><input type="number" step="0.01" value={f.annual_rate} onChange={set('annual_rate')} /></Field><Field label="Tenure (months)"><input type="number" value={f.tenure_months} onChange={set('tenure_months')} /></Field>
        <Field label="Start date"><input type="date" value={f.start_date} onChange={set('start_date')} required /></Field><button className="btn">Save loan</button><button type="button" className="btn ghost" onClick={preview}>Preview EMI</button></form>
        {calc && <div className="notice" style={{ marginTop: 8 }}>EMI {inr(calc.emi)} per month (calculated by {calc.engine}).</div>}{msg && <div className="err">{msg}</div>}</Card>
      <Async s={s}>{(rows) => rows.length === 0 ? <div className="card empty">No loans recorded.</div> : <div className="grid g2">{rows.map((l) => (
        <Card key={l.id} title={l.lender}><table><tbody>
          <tr><td>Principal</td><td className="r num">{inr(l.principal)}</td></tr><tr><td>Monthly EMI</td><td className="r num">{inr(l.emi)}</td></tr><tr><td>Outstanding (est.)</td><td className="r num">{inr(l.outstanding)}</td></tr>
          <tr><td>Months left</td><td className="r num">{l.months_left}</td></tr><tr><td>Total interest over life</td><td className="r num">{inr(l.total_interest)}</td></tr>
          <tr><td>EMI as % of monthly revenue</td><td className={`r num ${l.emi_to_revenue_pct > 20 ? 'neg' : ''}`}>{l.emi_to_revenue_pct}%</td></tr></tbody></table></Card>))}</div>}</Async>
    </div>
  )
}
