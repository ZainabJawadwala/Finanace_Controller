import { Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Legend, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { inr, inrShort } from '../api.js'
import { Async, Badge, Card, Kpi, useData } from '../components/ui.jsx'

const COLORS = ['#0b5fff', '#0e7c66', '#b7791f', '#c2362b', '#6b5bd2', '#14a3b8', '#8a97ab']
const tip = { formatter: (v) => inr(v), contentStyle: { background: 'var(--panel)', border: '1px solid var(--line)' } }

export default function Dashboard({ bid }) {
  const s = useData(`/businesses/${bid}/dashboard`, [bid])
  return (
    <Async s={s}>{(d) => (
      <div className="stack">
        {d.is_demo && <div className="notice">Synthetic demonstration data. Every figure below is calculated from the stored records.</div>}
        <div className="grid g4">
          <Kpi label="Available cash" value={inrShort(d.cash)} />
          <Kpi label="Revenue (last 12 months)" value={inrShort(d.revenue_12m)} />
          <Kpi label="Expenses (last 12 months)" value={inrShort(d.expenses_12m)} />
          <Kpi label="Net profit (last 12 months)" value={inrShort(d.net_profit_12m)} tone={d.net_profit_12m >= 0 ? 'pos' : 'neg'} />
          <Kpi label="Receivables outstanding" value={inrShort(d.receivables)} sub={`${inrShort(d.overdue_receivables)} overdue`} />
          <Kpi label="Payables outstanding" value={inrShort(d.payables)} sub={`${inrShort(d.payables_due_30d)} due in 30 days`} />
          <Kpi label="Budget used this month" value={d.budget_utilisation == null ? '-' : `${(d.budget_utilisation * 100).toFixed(0)}%`} />
          <Kpi label="Forecast net cash flow, next month" value={d.predicted_next_month_net == null ? 'Not enough data' : inrShort(d.predicted_next_month_net)} tone={d.predicted_next_month_net < 0 ? 'neg' : 'pos'} sub="Model estimate" />
        </div>
        <div className="grid g2">
          <Card title="Financial risk"><div style={{ display: 'flex', gap: 18, alignItems: 'center' }}>
            <div className="num" style={{ fontSize: 40 }}>{d.risk.score}</div>
            <div><Badge v={d.risk.level}>{d.risk.level} risk</Badge><div className="small muted">Health score {d.risk.health_score}/100</div></div></div>
            <ul className="small">{d.risk.reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
            <div className="small muted">{d.risk.disclaimer}</div></Card>
          <Card title="Alerts">{d.alerts.length ? <div className="stack" style={{ gap: 8 }}>{d.alerts.map((a, i) => <div key={i} className={`alert ${a.level}`}>{a.text}</div>)}</div> : <div className="empty">No active alerts.</div>}</Card>
        </div>
        <div className="grid g2">
          <Card title="Income versus expenses"><ResponsiveContainer width="100%" height={260}><BarChart data={d.monthly}>
            <CartesianGrid stroke="var(--line)" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11 }} /><YAxis tickFormatter={inrShort} tick={{ fontSize: 11 }} width={64} />
            <Tooltip {...tip} /><Legend /><Bar dataKey="revenue" fill="#0e7c66" name="Revenue" /><Bar dataKey="expenses" fill="#c2362b" name="Expenses" /></BarChart></ResponsiveContainer></Card>
          <Card title="Net cash flow by month"><ResponsiveContainer width="100%" height={260}><AreaChart data={d.monthly}>
            <CartesianGrid stroke="var(--line)" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11 }} /><YAxis tickFormatter={inrShort} tick={{ fontSize: 11 }} width={64} />
            <Tooltip {...tip} /><Area dataKey="net" stroke="#0b5fff" fill="#0b5fff33" name="Net" /></AreaChart></ResponsiveContainer></Card>
        </div>
        <div className="grid g2">
          <Card title="Where money went (last 90 days)"><ResponsiveContainer width="100%" height={260}><PieChart>
            <Pie data={d.expense_distribution} dataKey="value" nameKey="name" outerRadius={95} innerRadius={50}>{d.expense_distribution.map((_, i) => <Cell key={i} fill={COLORS[i % COLORS.length]} />)}</Pie>
            <Tooltip {...tip} /><Legend /></PieChart></ResponsiveContainer></Card>
          <Card title="Upcoming payments">{d.upcoming_payables.length ? <table><tbody>{d.upcoming_payables.map((p) => (
            <tr key={p.number}><td>{p.party}<div className="small muted">{p.number}</div></td><td>{p.due_date}</td><td className="r num">{inr(p.total)}</td></tr>))}</tbody></table> : <div className="empty">No pending payables.</div>}
            <div className="small muted">{d.pending_flags} transaction(s) awaiting review in Anomalies.</div></Card>
        </div>
      </div>
    )}</Async>
  )
}
