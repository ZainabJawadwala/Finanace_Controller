import { Async, Badge, Card, Kpi, useData } from '../components/ui.jsx'
import { inrShort } from '../api.js'

const NAMES = { liquidity: 'Liquidity / runway', profitability: 'Profitability', expense_growth: 'Expense growth', debt: 'Debt service', collections: 'Collections' }

export default function Risk({ bid }) {
  const s = useData(`/businesses/${bid}/risk`, [bid])
  return <Async s={s}>{(r) => (
    <div className="stack">
      <div className="grid g4">
        <Kpi label="Risk score (0 = safest)" value={r.score} /><Kpi label="Risk level" value={<Badge v={r.level}>{r.level}</Badge>} />
        <Kpi label="Financial health score" value={r.health_score} /><Kpi label="Cash on hand" value={inrShort(r.inputs.cash)} />
      </div>
      <Card title="Why this level?"><ul>{r.reasons.map((x, i) => <li key={i}>{x}</li>)}</ul><div className="small muted">{r.disclaimer}</div></Card>
      <Card title="Score breakdown (weights: liquidity 30%, profitability 25%, others 15% each)">
        <div className="stack" style={{ gap: 12 }}>{Object.entries(r.components).map(([k, v]) => (
          <div key={k}><div style={{ display: 'flex', justifyContent: 'space-between' }}><span>{NAMES[k]}</span><span className="num">{v}/100</span></div>
            <div className="meter"><i className={v >= 70 ? 'over' : v >= 40 ? 'warning' : ''} style={{ width: `${v}%` }} /></div></div>))}</div>
      </Card>
    </div>
  )}</Async>
}
