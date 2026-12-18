import { useState } from 'react'
import { CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { api, inr, inrShort } from '../api.js'
import { Badge, Card, Field } from '../components/ui.jsx'

const FIELDS = [
  ['revenue_change_pct', 'Revenue change (%)'], ['expense_change_pct', 'Expense change (%)'], ['fixed_cost_increase', 'Extra monthly cost (₹), e.g. rent rise'],
  ['new_hires', 'New hires'], ['salary_each', 'Monthly salary per hire (₹)'], ['equipment_purchase', 'Equipment purchase (₹)'],
  ['new_loan_amount', 'New loan (₹)'], ['new_loan_rate', 'Loan rate (% p.a.)'], ['new_loan_tenure', 'Loan tenure (months)'],
  ['marketing_cut', 'Monthly marketing cut (₹)'], ['delayed_payment_amount', 'Customer payment delayed (₹)'], ['delayed_months', 'Delay (months)'],
]
const PRESETS = {
  'Revenue −20%': { revenue_change_pct: -20 }, 'Rent +20%': { fixed_cost_increase: 16000 },
  'Buy ₹5L equipment': { equipment_purchase: 500000 }, 'Hire 3 people': { new_hires: 3, salary_each: 35000 },
  'Big customer pays 3 months late': { delayed_payment_amount: 185000, delayed_months: 3 }, 'Take ₹10L loan': { new_loan_amount: 1000000, new_loan_rate: 12, new_loan_tenure: 36 },
}
const empty = Object.fromEntries(FIELDS.map(([k]) => [k, k === 'new_loan_rate' ? 11 : k === 'new_loan_tenure' ? 36 : 0]))

export default function Simulator({ bid }) {
  const [p, setP] = useState(empty), [res, setRes] = useState(null), [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  async function run(params = p) {
    setBusy(true); setErr('')
    try { setRes(await api(`/businesses/${bid}/simulate`, { method: 'POST', body: Object.fromEntries(Object.entries(params).map(([k, v]) => [k, Number(v) || 0])) })) }
    catch (e) { setErr(e.message) } setBusy(false)
  }
  const data = res?.months.map((m, i) => ({ month: `M${m}`, baseline: res.baseline_cash[i], scenario: res.scenario_cash[i], p10: res.p10[i], p90: res.p90[i] }))
  return (
    <div className="stack">
      <div className="notice">Simulations are estimates built from your recent averages. They are not actual results, and no transaction is ever executed.</div>
      <Card title="Try a decision">
        <div className="chips" style={{ marginBottom: 12 }}>{Object.entries(PRESETS).map(([n, v]) => <button key={n} className="chip" onClick={() => { const np = { ...empty, ...v }; setP(np); run(np) }}>{n}</button>)}</div>
        <div className="form">{FIELDS.map(([k, l]) => <Field key={k} label={l}><input type="number" value={p[k]} onChange={(e) => setP({ ...p, [k]: e.target.value })} /></Field>)}</div>
        <div style={{ marginTop: 12, display: 'flex', gap: 8 }}><button className="btn" disabled={busy} onClick={() => run()}>{busy ? 'Simulating…' : 'Run simulation'}</button><button className="btn ghost" onClick={() => { setP(empty); setRes(null) }}>Reset</button></div>
        {err && <div className="err">{err}</div>}
      </Card>
      {res && <>
        <div className="grid g4">
          <Card title="Verdict"><Badge v={res.verdict.split(' ')[0] === 'Low' ? 'Low' : res.verdict.split(' ')[0]}>{res.verdict}</Badge></Card>
          <Card title="Chance cash goes negative"><div className="num" style={{ fontSize: 24 }}>{(res.prob_cash_negative * 100).toFixed(0)}%</div></Card>
          <Card title="Cash after period"><div className="num" style={{ fontSize: 24 }}>{inrShort(res.end_cash)}</div></Card>
          <Card title="First month below zero"><div className="num" style={{ fontSize: 24 }}>{res.first_negative_month ? `Month ${res.first_negative_month}` : 'None'}</div></Card>
        </div>
        <Card title="Projected cash balance (simulation)"><ResponsiveContainer width="100%" height={300}><LineChart data={data}>
          <CartesianGrid stroke="var(--line)" vertical={false} /><XAxis dataKey="month" /><YAxis tickFormatter={inrShort} width={64} /><ReferenceLine y={0} stroke="#c2362b" />
          <Tooltip formatter={(v) => inr(v)} contentStyle={{ background: 'var(--panel)', border: '1px solid var(--line)' }} /><Legend />
          <Line dataKey="baseline" stroke="#8a97ab" name="No change" dot={false} /><Line dataKey="scenario" stroke="#0b5fff" strokeWidth={2} name="Scenario" dot={false} />
          <Line dataKey="p10" stroke="#c2362b88" strokeDasharray="4 4" name="Bad case (10th pct)" dot={false} /><Line dataKey="p90" stroke="#0e7c6688" strokeDasharray="4 4" name="Good case (90th pct)" dot={false} /></LineChart></ResponsiveContainer>
          <ul className="small muted">{res.assumptions.map((a, i) => <li key={i}>{a}</li>)}</ul>{res.new_loan_emi > 0 && <div className="small">New loan EMI: {inr(res.new_loan_emi)} per month.</div>}</Card></>}
    </div>
  )
}
