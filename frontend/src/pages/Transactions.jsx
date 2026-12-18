import { useState } from 'react'
import { api, inr } from '../api.js'
import { Async, Card, Field, useData } from '../components/ui.jsx'

export default function Transactions({ bid, role }) {
  const [q, setQ] = useState(''), [type, setType] = useState('')
  const s = useData(`/businesses/${bid}/transactions?limit=100&q=${encodeURIComponent(q)}${type ? `&type=${type}` : ''}`, [bid])
  const [f, setF] = useState({ date: new Date().toISOString().slice(0, 10), amount: '', type: 'expense', category: '', vendor: '', description: '' })
  const [msg, setMsg] = useState('')
  async function add(e) {
    e.preventDefault(); setMsg('')
    try { await api(`/businesses/${bid}/transactions`, { method: 'POST', body: { ...f, amount: Number(f.amount), category: f.category || 'Uncategorised' } }); setF({ ...f, amount: '', description: '' }); s.reload() } catch (x) { setMsg(x.message) }
  }
  async function upload(e) {
    const file = e.target.files[0]; if (!file) return
    const fd = new FormData(); fd.append('file', file); setMsg('Importing…')
    try { const r = await api(`/businesses/${bid}/transactions/import`, { method: 'POST', form: fd }); setMsg(`Imported ${r.imported} rows (${r.auto_categorised_by_ml} categorised by ML). ${r.errors.length ? r.errors.length + ' rows had errors: ' + r.errors.map((x) => `row ${x.row}`).join(', ') : ''}`); s.reload() } catch (x) { setMsg(x.message) }
    e.target.value = ''
  }
  async function del(id) { if (!confirm('Delete this transaction?')) return; try { await api(`/businesses/${bid}/transactions/${id}`, { method: 'DELETE' }); s.reload() } catch (x) { setMsg(x.message) } }
  return (
    <div className="stack">
      <Card title="Add a transaction"><form className="form" onSubmit={add}>
        <Field label="Date"><input type="date" value={f.date} onChange={(e) => setF({ ...f, date: e.target.value })} required /></Field>
        <Field label="Amount (₹)"><input type="number" min="0.01" step="0.01" value={f.amount} onChange={(e) => setF({ ...f, amount: e.target.value })} required /></Field>
        <Field label="Type"><select value={f.type} onChange={(e) => setF({ ...f, type: e.target.value })}><option value="expense">Expense</option><option value="income">Income</option></select></Field>
        <Field label="Category"><input value={f.category} onChange={(e) => setF({ ...f, category: e.target.value })} placeholder="e.g. Marketing" /></Field>
        <Field label="Vendor / customer"><input value={f.vendor} onChange={(e) => setF({ ...f, vendor: e.target.value })} /></Field>
        <Field label="Description"><input value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
        <button className="btn">Add transaction</button></form>
        <div style={{ marginTop: 12 }}><label>Or import a CSV (columns: date, amount, type, description, vendor)</label><input type="file" accept=".csv" onChange={upload} /></div>
        {msg && <div className="small" style={{ marginTop: 8 }}>{msg}</div>}</Card>
      <Card title="Ledger" right={<div style={{ display: 'flex', gap: 8 }}><input style={{ width: 180 }} placeholder="Search description" value={q} onChange={(e) => setQ(e.target.value)} />
        <select style={{ width: 120 }} value={type} onChange={(e) => setType(e.target.value)}><option value="">All</option><option value="income">Income</option><option value="expense">Expense</option></select></div>}>
        <Async s={s}>{(d) => d.items.length === 0 ? <div className="empty">No transactions. Add one or import a CSV.</div> : <div className="tscroll"><table>
          <thead><tr><th>Date</th><th>Description</th><th>Category</th><th className="r">Amount</th><th /></tr></thead><tbody>
            {d.items.map((t) => <tr key={t.id}><td>{t.date}</td><td>{t.description}<div className="small muted">{t.vendor}</div></td><td>{t.category}</td>
              <td className={`r num ${t.type === 'income' ? 'pos' : ''}`}>{t.type === 'income' ? '+' : '-'}{inr(t.amount)}</td>
              <td>{role === 'admin' && <button className="btn ghost sm" onClick={() => del(t.id)}>Delete</button>}</td></tr>)}</tbody></table>
          <div className="small muted">Showing {d.items.length} of {d.total}.</div></div>}</Async></Card>
    </div>
  )
}
