import { CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { inr, inrShort } from '../api.js'
import { Async, Card, useData } from '../components/ui.jsx'

function Block({ title, f, history, key_ }) {
  if (!f.ok) return <Card title={title}><div className="notice">{f.message}</div></Card>
  const lastH = history[history.length - 1]
  const data = [...history.map((h) => ({ month: h.month, actual: h[key_] })),
    { month: lastH.month, forecast: lastH[key_], band: [lastH[key_], lastH[key_]] },
    ...f.forecast.map((p) => ({ month: p.month, forecast: p.forecast, band: [p.lower, p.upper] }))]
  return (
    <Card title={title} right={<span className="small muted">Best model: <b>{f.best_model}</b></span>}>
      <ResponsiveContainer width="100%" height={250}><ComposedChart data={data}>
        <CartesianGrid stroke="var(--line)" vertical={false} /><XAxis dataKey="month" tick={{ fontSize: 11 }} /><YAxis tickFormatter={inrShort} tick={{ fontSize: 11 }} width={64} />
        <Tooltip formatter={(v) => (Array.isArray(v) ? `${inr(v[0])} to ${inr(v[1])}` : inr(v))} contentStyle={{ background: 'var(--panel)', border: '1px solid var(--line)' }} /><Legend />
        <Line dataKey="actual" stroke="#0b5fff" dot={false} name="Actual" /><Line dataKey="forecast" stroke="#c2362b" strokeDasharray="5 4" name="Forecast" />
        <Line dataKey="band" stroke="#c2362b55" dot={false} name="80% range" /></ComposedChart></ResponsiveContainer>
      <div className="tscroll"><table><thead><tr><th>Model</th><th className="r">MAE</th><th className="r">RMSE</th><th className="r">MAPE %</th></tr></thead><tbody>
        {f.comparison.map((c) => <tr key={c.model}><td>{c.model}{c.model === f.best_model && ' ✓'}</td>
          {c.error ? <td colSpan={3} className="muted">Failed: {c.error}</td> : <><td className="r num">{inr(c.mae)}</td><td className="r num">{inr(c.rmse)}</td><td className="r num">{c.mape?.toFixed(1)}</td></>}</tr>)}
      </tbody></table></div>
      <div className="small muted">Walk-forward validation: each of the last {f.validation_months} months was predicted using only earlier months. {f.note}</div>
    </Card>
  )
}

export default function Forecast({ bid }) {
  const s = useData(`/businesses/${bid}/forecast`, [bid])
  return <Async s={s}>{(d) => (
    <div className="stack">
      <Block title="Revenue forecast" f={d.revenue} history={d.history} key_="revenue" />
      <Block title="Expense forecast" f={d.expenses} history={d.history} key_="expenses" />
      {d.net && <Card title="Projected net cash flow"><table><thead><tr><th>Month</th><th className="r">Estimate</th><th className="r">Range (80%)</th></tr></thead><tbody>
        {d.net.map((n) => <tr key={n.month}><td>{n.month}</td><td className={`r num ${n.forecast < 0 ? 'neg' : 'pos'}`}>{inr(n.forecast)}</td><td className="r num">{inr(n.lower)} to {inr(n.upper)}</td></tr>)}</tbody></table></Card>}
    </div>
  )}</Async>
}
