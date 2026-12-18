import { useState } from 'react'
import { api, inr } from '../api.js'
import { Async, Badge, Card, Field, useData } from '../components/ui.jsx'

export default function Invoices({ bid }) {
  const s = useData(`/businesses/${bid}/invoices`, [bid])
  const today = new Date().toISOString().slice(0, 10)
  const [f, setF] = useState({ number: '', party: '', kind: 'receivable', issue_date: today, due_date: today, subtotal: '', tax_rate: 18 }), [msg, setMsg] = useState('')
  async function add(e) { e.preventDefault(); setMsg(''); try { await api(`/businesses/${bid}/invoices`, { method: 'POST', body: { ...f, subtotal: Number(f.subtotal), tax_rate: Number(f.tax_rate) } }); setF({ ...f, number: '', subtotal: '' }); s.reload() } catch (x) { setMsg(x.message) } }
  async function pay(id) { await api(`/businesses/${bid}/invoices/${id}/pay`, { method: 'POST' }); s.reload() }
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })
  return (
    <div className="stack">
      <Card title="Add invoice (GST calculated automatically, duplicates rejected)"><form className="form" onSubmit={add}>
        <Field label="Invoice no."><input value={f.number} onChange={set('number')} required /></Field><Field label="Customer / vendor"><input value={f.party} onChange={set('party')} required /></Field>
        <Field label="Type"><select value={f.kind} onChange={set('kind')}><option value="receivable">Receivable (we invoice)</option><option value="payable">Payable (we owe)</option></select></Field>
        <Field label="Issue date"><input type="date" value={f.issue_date} onChange={set('issue_date')} required /></Field><Field label="Due date"><input type="date" value={f.due_date} onChange={set('due_date')} required /></Field>
        <Field label="Subtotal (₹)"><input type="number" min="1" step="0.01" value={f.subtotal} onChange={set('subtotal')} required /></Field>
        <Field label="GST %"><select value={f.tax_rate} onChange={set('tax_rate')}>{[0, 5, 12, 18, 28].map((r) => <option key={r}>{r}</option>)}</select></Field><button className="btn">Add invoice</button></form>
        {msg && <div className="err" role="alert">{msg}</div>}<div className="small muted" style={{ marginTop: 6 }}>OCR upload of scanned invoices is not implemented in this version. Enter invoices manually.</div></Card>
      <Async s={s}>{(rows) => rows.length === 0 ? <div className="card empty">No invoices yet.</div> : <Card title="Invoices"><div className="tscroll"><table>
        <thead><tr><th>No.</th><th>Party</th><th>Type</th><th>Due</th><th className="r">GST</th><th className="r">Total</th><th>Status</th><th /></tr></thead><tbody>
          {rows.map((i) => <tr key={i.id}><td>{i.number}</td><td>{i.party}</td><td>{i.kind}</td><td>{i.due_date}{i.overdue && <div className="small neg">{i.days_overdue} days overdue</div>}</td>
            <td className="r num">{inr(i.tax)}</td><td className="r num">{inr(i.total)}</td><td><Badge v={i.overdue ? 'over' : i.status}>{i.overdue ? 'overdue' : i.status}</Badge></td>
            <td>{i.status === 'pending' && <button className="btn sm ghost" onClick={() => pay(i.id)}>Mark paid</button>}</td></tr>)}</tbody></table></div></Card>}</Async>
    </div>
  )
}
