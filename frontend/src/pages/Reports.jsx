import { useState } from 'react'
import { download } from '../api.js'
import { Async, Card, useData } from '../components/ui.jsx'

export default function Reports({ bid }) {
  const a = useData(`/businesses/${bid}/audit`, [bid]), [msg, setMsg] = useState('')
  return (
    <div className="stack">
      <Card title="Export"><button className="btn" onClick={() => download(`/businesses/${bid}/reports/excel`, 'fincontrol_report.xlsx').catch((e) => setMsg(e.message))}>Download Excel report</button>{' '}
        <button className="btn ghost" onClick={() => window.print()}>Print / save as PDF</button>
        <div className="small muted" style={{ marginTop: 8 }}>The Excel file contains a summary, monthly cash flow and the full ledger. PDF export uses your browser's print dialog.</div>{msg && <div className="err">{msg}</div>}</Card>
      <Card title="Audit log (latest 50 actions)"><Async s={a}>{(rows) => rows.length === 0 ? <div className="empty">No activity recorded yet.</div> : <div className="tscroll"><table>
        <thead><tr><th>When</th><th>Action</th><th>Detail</th></tr></thead><tbody>{rows.map((r) => <tr key={r.id}><td className="num small">{r.at.replace('T', ' ').slice(0, 19)}</td><td>{r.action}</td><td>{r.detail}</td></tr>)}</tbody></table></div>}</Async></Card>
    </div>
  )
}
