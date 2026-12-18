import { useState } from 'react'
import { api, setToken } from '../api.js'
import { Field } from '../components/ui.jsx'

export default function Landing({ onAuth }) {
  const [mode, setMode] = useState('login')
  const [f, setF] = useState({ name: '', email: '', password: '' })
  const [err, setErr] = useState(''), [busy, setBusy] = useState(false)
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value })

  async function submit(e) {
    e.preventDefault(); setErr(''); setBusy(true)
    try {
      const r = await api(`/auth/${mode}`, { method: 'POST', body: mode === 'login' ? { email: f.email, password: f.password } : f })
      setToken(r.token); onAuth(r.user)
    } catch (x) { setErr(x.message) } finally { setBusy(false) }
  }

  return (
    <div className="land">
      <section className="hero">
        <h1>Know when cash runs short before it does.</h1>
        <p>FinControl AI reads your ledger, forecasts the next three months, flags payments that look wrong, and tests decisions before you make them.</p>
        <div className="runway" aria-label="Example cash runway">
          <div className="row"><span>Cash today</span><span>₹4,96,640</span></div>
          <div className="row"><span>Average monthly burn</span><span>-₹1,65,269</span></div>
          <div className="bar"><i /></div>
          <div className="row"><span>Runway</span><span>3.0 months</span></div>
          <div className="small" style={{ color: '#7d90ad', marginTop: 6 }}>Illustration from the synthetic demo business.</div>
        </div>
      </section>
      <form className="authbox" onSubmit={submit}>
        <h2>{mode === 'login' ? 'Sign in' : 'Create your account'}</h2>
        {mode === 'register' && <Field label="Full name"><input value={f.name} onChange={set('name')} required minLength={2} /></Field>}
        <Field label="Email"><input type="email" value={f.email} onChange={set('email')} required /></Field>
        <Field label="Password (min 8 characters)"><input type="password" value={f.password} onChange={set('password')} required minLength={8} /></Field>
        {err && <div className="err" role="alert">{err}</div>}
        <button className="btn" disabled={busy}>{busy ? 'Please wait…' : mode === 'login' ? 'Sign in' : 'Create account'}</button>
        <button type="button" className="btn ghost" onClick={() => { setMode(mode === 'login' ? 'register' : 'login'); setErr('') }}>
          {mode === 'login' ? 'New here? Create an account' : 'Have an account? Sign in'}
        </button>
        <div className="notice">Demo uses synthetic data only. Never enter real banking credentials, UPI PINs or OTPs.</div>
      </form>
    </div>
  )
}
