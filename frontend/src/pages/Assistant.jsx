import { useRef, useState } from 'react'
import { api } from '../api.js'
import { Card } from '../components/ui.jsx'

const SUGGEST = ['Which invoices are overdue?', 'Why did my expenses increase this month?', 'Which department is spending the most?',
  'What are my biggest financial risks?', 'How much money can I safely spend?', 'Why is my cash flow declining?', 'What happens if revenue decreases?', 'How can I improve profitability?']

export default function Assistant({ bid }) {
  const [msgs, setMsgs] = useState([{ who: 'bot', text: 'Ask about your own records. Every number I give comes from your stored data, never from guesswork.' }])
  const [q, setQ] = useState(''), [busy, setBusy] = useState(false), end = useRef()
  async function ask(text) {
    if (!text.trim() || busy) return
    setMsgs((m) => [...m, { who: 'me', text }]); setQ(''); setBusy(true)
    try { const r = await api(`/businesses/${bid}/assistant`, { method: 'POST', body: { question: text } }); setMsgs((m) => [...m, { who: 'bot', text: r.answer, src: r.source }]) }
    catch (e) { setMsgs((m) => [...m, { who: 'bot', text: `Could not answer: ${e.message}` }]) }
    setBusy(false); setTimeout(() => end.current?.scrollIntoView({ behavior: 'smooth' }), 50)
  }
  return (
    <Card title="Financial assistant">
      <div className="chips" style={{ marginBottom: 12 }}>{SUGGEST.map((s) => <button key={s} className="chip" onClick={() => ask(s)}>{s}</button>)}</div>
      <div className="chat">{msgs.map((m, i) => <div key={i} className={`msg ${m.who}`}>{m.text}{m.src && <div className="small muted">Source: {m.src === 'rules' ? 'your data (calculated)' : 'your data, phrased by LLM'}</div>}</div>)}{busy && <div className="msg bot">Checking your records…</div>}<div ref={end} /></div>
      <form onSubmit={(e) => { e.preventDefault(); ask(q) }} style={{ display: 'flex', gap: 8, marginTop: 12 }}>
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask a question about your finances" maxLength={500} /><button className="btn" disabled={busy}>Ask</button></form>
    </Card>
  )
}
