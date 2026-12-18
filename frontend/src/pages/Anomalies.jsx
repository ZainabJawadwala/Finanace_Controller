import { useState } from 'react'
import { api, inr } from '../api.js'
import { Async, Badge, Card, useData } from '../components/ui.jsx'

export default function Anomalies({ bid }) {
  const s = useData(`/businesses/${bid}/anomalies`, [bid])
  const [busy, setBusy] = useState(false), [msg, setMsg] = useState(''), [ev, setEv] = useState(null)
  async function run() { setBusy(true); setMsg(''); try { const r = await api(`/businesses/${bid}/anomalies/run`, { method: 'POST' }); setMsg(`Scanned ${r.scanned} expenses, flagged ${r.flagged}.`); s.reload() } catch (e) { setMsg(e.message) } setBusy(false) }
  async function review(id, status) { await api(`/businesses/${bid}/anomalies/${id}/review`, { method: 'POST', body: { status } }); s.reload() }
  async function evaluate() { setEv(await api(`/businesses/${bid}/anomalies/evaluate`)) }
  return (
    <div className="stack">
      <Card title="Detection" right={<div style={{ display: 'flex', gap: 8 }}><button className="btn ghost sm" onClick={evaluate}>Measure accuracy</button><button className="btn" disabled={busy} onClick={run}>{busy ? 'Scanning…' : 'Scan transactions'}</button></div>}>
        <div className="small muted">Isolation Forest, Local Outlier Factor, a robust z-score and a duplicate-payment rule. Items are suggestions for human review, not accusations of fraud.</div>
        {msg && <div className="small" style={{ marginTop: 8 }}>{msg}</div>}
        {ev && (ev.ok ? <div className="notice" style={{ marginTop: 8 }}>Precision {ev.precision}, recall {ev.recall}, F1 {ev.f1} ({ev.true_positives} of {ev.labelled_anomalies} injected anomalies found, {ev.flagged} flagged). {ev.note}</div> : <div className="notice" style={{ marginTop: 8 }}>{ev.message}</div>)}
      </Card>
      <Async s={s}>{(rows) => rows.length === 0 ? <div className="card empty">Nothing flagged yet. Run a scan.</div> : (
        <Card title="Review queue"><div className="tscroll"><table><thead><tr><th>Date</th><th>Vendor</th><th className="r">Amount</th><th>Why flagged</th><th>Status</th><th /></tr></thead><tbody>
          {rows.map((r) => <tr key={r.id}><td>{r.date}</td><td>{r.vendor}<div className="small muted">#{r.transaction_id} {r.category}</div></td><td className="r num">{inr(r.amount)}</td>
            <td style={{ maxWidth: 420 }}>{r.reason}<div className="small muted">{r.method}</div></td><td><Badge v={r.status} /></td>
            <td style={{ whiteSpace: 'nowrap' }}>{r.status === 'pending' && <><button className="btn sm bad" onClick={() => review(r.id, 'confirmed')}>Confirm issue</button>{' '}<button className="btn sm ghost" onClick={() => review(r.id, 'dismissed')}>Dismiss</button></>}</td></tr>)}
        </tbody></table></div></Card>)}</Async>
    </div>
  )
}
