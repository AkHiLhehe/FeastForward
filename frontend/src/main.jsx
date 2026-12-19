import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Amplify } from 'aws-amplify';
import { fetchAuthSession, signIn, signUp, confirmSignUp, resendSignUpCode, signOut, resetPassword, confirmResetPassword } from 'aws-amplify/auth';
import './style.css';
import OrganisationForm from './OrganisationForm.jsx';
import LocationPicker, { locationValid } from './LocationPicker.jsx';
import ForecastWorkspace from './ForecastWorkspace.jsx';
import WinterWorkspace from './WinterWorkspace.jsx';
import RescueWorkspace from './RescueWorkspace.jsx';
import PickupContact from './PickupContact.jsx';
import { useNotifications, NotificationBell, NotificationCenter } from './Notifications.jsx';
import './maps.css';
import GeoMap from './GeoMap.jsx';
import { MapWorkspace, PlannerWorkspace } from './MapWorkspace.jsx';
import { FOOD, foodLabel, label, deadlineText, visualStatus, distanceKm, likelyCompatible, compatibilityReasons, quickDraft } from './workflow.js';
import './polar.css';

const cfg = {
  api: (import.meta.env.VITE_API_URL || '').replace(/\/$/, ''),
  pool: import.meta.env.VITE_COGNITO_USER_POOL_ID,
  client: import.meta.env.VITE_COGNITO_CLIENT_ID
};
if (cfg.api && cfg.pool && cfg.client) Amplify.configure({
  Auth: {
    Cognito: {
      userPoolId: cfg.pool, userPoolClientId: cfg.client, loginWith: { email: true }, signUpVerificationMethod: 'code'
    }
  }
});

const formatDate = x => new Date(x).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' });
const message = e => typeof e?.message === 'string' ? e.message : 'Something went wrong.';
function apiError(data, status) { if (Array.isArray(data?.detail)) return data.detail.map(x => x.msg).join('; '); return data?.detail || data?.message || `Request failed (${status})`; }
async function call(path, method = 'GET', body) {
  const session = await fetchAuthSession();
  const token = session.tokens?.accessToken?.toString();
  if (!token) throw Object.assign(new Error('Please sign in again.'), { status: 401 });
  const response = await fetch(cfg.api + path, { method, headers: { Authorization: 'Bearer ' + token, ...(body ? { 'Content-Type': 'application/json' } : {}) }, ...(body ? { body: JSON.stringify(body) } : {}) });
  const data = await response.json().catch(() => null);
  if (!response.ok) throw Object.assign(new Error(apiError(data, response.status)), { status: response.status });
  return data;
}
function Brand() { return <div className="brand"><span className="mark" aria-hidden="true">f<span>↗</span></span><span>feast<span className="brandLight">forward.</span></span></div> }
function Glyph({ children }) { return <span aria-hidden="true" className="glyph">{children}</span> }
function Field({ label, children, ...props }) { return <label className="field"><span>{label}</span>{children || <input {...props} />}</label> }
function Alert({ text, kind = 'error' }) { return text ? <div className={'alert ' + kind} role="status">{text}</div> : null }
function Pill({ status }) { return <span className={'pill ' + (status || '').toLowerCase()}>{label(status)}</span> }
function Empty({ title, detail }) { return <div className="empty"><strong>{title}</strong><p>{detail}</p></div> }
function LocalDate(offset = 0) { const d = new Date(Date.now() + offset * 60000); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16) }

function AuthPage({ onLogin }) {
  const [mode, setMode] = useState('login'), [email, setEmail] = useState(''), [password, setPassword] = useState(''), [code, setCode] = useState(''), [error, setError] = useState(''), [notice, setNotice] = useState(''), [busy, setBusy] = useState(false);
  const change = m => { setMode(m); setError(''); setNotice(''); setCode('') };
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError(''); setNotice('');
    try {
      if (mode === 'signup') { const r = await signUp({ username: email, password, options: { userAttributes: { email } } }); change(r.isSignUpComplete ? 'login' : 'confirm'); setNotice(r.isSignUpComplete ? 'Account created. Sign in.' : 'Enter the code sent to your email.') }
      else if (mode === 'confirm') { await confirmSignUp({ username: email, confirmationCode: code }); change('login'); setNotice('Email confirmed. Sign in to continue.') }
      else if (mode === 'reset') { await resetPassword({ username: email }); change('newpass'); setNotice('Check your inbox for a reset code.') }
      else if (mode === 'newpass') { await confirmResetPassword({ username: email, confirmationCode: code, newPassword: password }); change('login'); setPassword(''); setNotice('Password updated. Sign in.') }
      else {
        const r = await signIn({ username: email, password, options: { authFlowType: 'USER_PASSWORD_AUTH' } });
        if (r.isSignedIn) { setPassword(''); await onLogin(); }
        else if (r.nextStep?.signInStep === 'CONFIRM_SIGN_UP') { change('confirm'); setNotice('Confirm your email to continue.') }
        else throw new Error('Additional sign-in step: ' + r.nextStep?.signInStep);
      }
    } catch (e) { setError(message(e)) } finally { setBusy(false) }
  }
  const title = { login: 'Welcome back', signup: 'Create an account', confirm: 'Confirm your email', reset: 'Reset your password', newpass: 'Choose a new password' }[mode];
  return <div className="landing">
    <header className="landingNav"><Brand /><nav><a href="#how">How it works</a><button className="navLink" onClick={() => { change('login'); document.getElementById('login').scrollIntoView({ behavior: 'smooth' }) }}>Sign in <span>↗</span></button></nav></header>
    <main className="landingMain">
      <section className="heroVisual">
        <img src="/winter-relief.png" alt="Volunteers sharing hot food on a winter evening" />
        <div className="heroShade" />
        <div className="heroCopy"><span className="heroKicker">Winter relief initiative</span><h1>Cold nights.<br /><span>Warm meals.</span></h1><p>Rescue festive surplus, connect with local relief organisations and track every completed handoff.</p></div>
        <div className="heroFoot"><span>Food donors</span><span className="heroArrow">→</span><span>Community organisations</span></div>
      </section>
      <section className="authPanel" id="login"><div className="authForm"><div className="authHeading"><span className="overline">Your food rescue workspace</span><h2>{title}</h2><p className="muted">{mode === 'login' ? 'Sign in to manage donations and collections.' : 'Use your email to access FeastForward.'}</p></div>
        <form onSubmit={submit}>
          <Field label="Email address" type="email" autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)} placeholder="you@organisation.org" />
          {['login', 'signup', 'newpass'].includes(mode) && <Field label={mode === 'newpass' ? 'New password' : 'Password'} type="password" required value={password} autoComplete={mode === 'login' ? 'current-password' : 'new-password'} onChange={e => setPassword(e.target.value)} placeholder="Enter your password" />}
          {['signup', 'newpass'].includes(mode) && <p className="hint">8+ characters, uppercase, lowercase, number and symbol.</p>}
          {['confirm', 'newpass'].includes(mode) && <Field label="Email verification code" inputMode="numeric" autoComplete="one-time-code" required value={code} onChange={e => setCode(e.target.value)} />}
          <Alert text={error} /><Alert text={notice} kind="success" />
          <button className="primary wide" disabled={busy} type="submit">{busy ? 'Please wait…' : ({ login: 'Sign in', signup: 'Create account', confirm: 'Verify email', reset: 'Send reset code', newpass: 'Save new password' }[mode])} {!busy && <span>→</span>}</button>
        </form>
        {mode === 'login' ? <div className="authLinks"><button onClick={() => change('signup')}>Create account</button><button onClick={() => change('reset')}>Forgot password?</button></div> : <div className="authLinks"><button onClick={() => change('login')}>← Back to sign in</button>{mode === 'confirm' && <button onClick={async () => { try { await resendSignUpCode({ username: email }); setNotice('A new code was sent.') } catch (e) { setError(message(e)) } }}>Resend code</button>}</div>}
        <div className="authNote"><span className="dot" /> Secure sign-in powered by Amazon Cognito</div>
      </div></section>
    </main>
    <section className="how" id="how"><div className="howTitle"><span className="overline">How it works</span><h2>From surplus to someone’s table.</h2></div><div className="howGrid">{[['01', 'List a donation', 'Enter food details, servings and a pickup window.'], ['02', 'Connect with an NGO', 'See eligible organisations ranked by distance, capacity and urgency.'], ['03', 'Track the handoff', 'Follow the claim, collection and distribution through to completion.']].map(([n, t, d]) => <div key={n}><span className="stepNum">{n}</span><h3>{t}</h3><p>{d}</p></div>)}</div></section>
    <footer className="landingFooter"><Brand /><span>Demo platform · Use simulated food and organisation data.</span></footer>
  </div>

}

function Setup({ onDone, onOut }) {
  return <main className="setup"><div className="setupHeader"><Brand /><button className="secondary" onClick={onOut}>Sign out</button></div><div className="setupCard"><h1>Set up your organisation</h1><p className="muted">Choose how you'll participate. Use fictional organisation details for the demo.</p><OrganisationForm call={call} onSaved={onDone} /></div></main>
}

const fmt = v => Number(v || 0).toLocaleString();
const statusList = ['AVAILABLE', 'CLAIMED', 'COLLECTED', 'DISTRIBUTED'];
function Timeline({ status }) {
  const n = statusList.indexOf(status);
  if (n < 0) return <div className="closedState">Listing {label(status).toLowerCase()}</div>;
  return <ol className="timeline" aria-label="Donation progress">{['Listed', 'Claimed', 'Collected', 'Distributed'].map((text, i) => <li key={text} className={i <= n ? 'complete' : ''} aria-current={i === n ? 'step' : undefined}><span className="timelineDot">{i <= n ? '✓' : ''}</span><span>{text}</span></li>)}</ol>
}
function ScoreBar({ name, value }) { const score = Math.min(100, Math.max(0, Math.round(Number(value || 0) * 100))); return <div className="scoreRow"><div><span>{name}</span><b>{score}%</b></div><div className="scoreTrack"><div style={{ width: score + '%' }} /></div></div> }
function MatchPanel({ matches }) {
  return <div className="matches"><h4>Eligible NGO matches</h4><p className="muted small">Ranked by the backend's matching algorithm. Straight-line distances, not driving times.</p>
    {!matches.length ? <Empty title="No eligible NGOs yet" detail="A match must satisfy capacity, food category, distance and availability." /> : matches.map((m, i) => <div key={m.organisation_id} className="match"><div className="matchTop"><div><small>{i === 0 ? 'Highest ranked' : 'Rank ' + (i + 1)}</small><strong>{m.organisation_name}</strong><p>{Number(m.distance_km).toFixed(1)} km away</p></div><div className="scoreBadge">{Math.round(m.total_score * 100)}<small>/100</small></div></div>
      <ScoreBar name="Urgency" value={m.urgency_score} /><ScoreBar name="Proximity" value={m.proximity_score} /><ScoreBar name="Capacity fit" value={m.capacity_fit_score} /></div>)}</div>
}
function DonationForm({ profile, onSaved, onCancel }) {
  const [step, setStep] = useState(0), [draft, setDraft] = useState(''), [draftNotice, setDraftNotice] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false);
  const [aiBusy, setAiBusy] = useState(false), [aiError, setAiError] = useState('');
  const [values, setValues] = useState({ food_name: '', food_type: '', servings: '', city: profile.city, address: profile.address || '', latitude: String(profile.latitude), longitude: String(profile.longitude), prepared_at: '', pickup_deadline: '', storage_details: '' });
  const set = (key, val) => setValues(v => ({ ...v, [key]: val }));
  const change = key => e => set(key, e.target.value);
  function extract() { setAiError(''); const found = quickDraft(draft); setValues(v => ({ ...v, ...found })); setDraftNotice(Object.keys(found).length ? 'Draft filled with the recognised details. Review them and enter times yourself.' : 'No clear details found. Try a phrase such as “150 servings of vegetarian biryani”.') }
  async function aiExtract() {
    setAiBusy(true); setAiError(''); setDraftNotice('');
    try {
      const response = await call('/ai/draft', 'POST', { description: draft.trim() });
      if (response?.source !== 'bedrock' || !response?.draft) throw new Error('Unexpected draft response.');
      const found = Object.fromEntries(Object.entries(response.draft).filter(([k, v]) => ['food_name', 'food_type', 'servings', 'city'].includes(k) && v != null));
      setValues(v => {
        const next = { ...v, ...found };
        if (found.servings != null) next.servings = String(found.servings);
        if (found.city && found.city.toLowerCase() !== v.city.toLowerCase()) {
          next.latitude = ''; next.longitude = ''; next.address = '';
        }
        return next;
      });
      setDraftNotice(Object.keys(found).length ? 'Bedrock draft ready. Verify the extracted fields and enter pickup times and storage details yourself.' : 'Bedrock found no unambiguous details. Enter the information manually.');
    } catch (e) {
      if (e.status === 503) {
        const found = quickDraft(draft);
        setValues(v => ({ ...v, ...found }));
        setDraftNotice(Object.keys(found).length ? 'Bedrock is unavailable. Local rule-based extraction filled the recognised fields; review them before publishing.' : 'Bedrock is unavailable, and local rules found no clear details. Enter the details manually.');
      } else setAiError(message(e) + ' You can use local extraction or continue manually.');
    }
    finally { setAiBusy(false) }
  }
  async function submit(e) {
    e.preventDefault(); setError(''); if (aiBusy) return; if (step < 2) {
      if (step === 1) { if (!locationValid(values)) { setError('Choose a valid pickup location first.'); return } const prepared = new Date(values.prepared_at), deadline = new Date(values.pickup_deadline), now = new Date(); if (prepared > now) { setError('Preparation time cannot be in the future.'); return } if (deadline <= now || deadline <= prepared) { setError('Pickup deadline must be after preparation and in the future.'); return } }
      setStep(step + 1); return;
    }
    setBusy(true); try { await call('/donations/', 'POST', { ...values, servings: Number(values.servings), latitude: Number(values.latitude), longitude: Number(values.longitude), prepared_at: new Date(values.prepared_at).toISOString(), pickup_deadline: new Date(values.pickup_deadline).toISOString() }); await onSaved() } catch (e) { setError(message(e)) } finally { setBusy(false) }
  }
  return <section className="createGrid"><div className="panel formPanel">
    <div className="sectionHead"><div><span className="overline">New food listing</span><h2>{['What food is available?', 'Where and when?', 'Review your donation'][step]}</h2><p className="muted">{['Start with a quick description or enter the details directly.', 'Set the pickup details carefully.', 'Check the details before publishing.'][step]}</p></div><button className="iconButton" type="button" onClick={onCancel} aria-label="Cancel donation">×</button></div>
    <ol className="formSteps">{['Food details', 'Pickup window', 'Review'].map((x, i) => <li key={x} aria-current={i === step ? 'step' : undefined} className={i <= step ? 'current' : ''}><span>{i < step ? '✓' : i + 1}</span>{x}</li>)}</ol>
    <form onSubmit={submit}>
      {step === 0 && <>
        <div className="quickDraft"><div className="quickHead"><div className="quickIcon">✦</div><div><h3>AI donation assistant</h3><p>Describe the surplus in English, Tamil or Hindi. Review the suggested fields.</p></div></div>
          <textarea value={draft} maxLength={1500} disabled={aiBusy} onChange={e => setDraft(e.target.value)} placeholder="e.g. 150 servings of vegetarian biryani left from a wedding." rows="3" aria-label="Describe the surplus" />
          <div className="quickBottom aiActions"><span>Amazon Bedrock · review required</span><div className="aiButtons"><button type="button" className="secondary" disabled={aiBusy || !draft.trim()} onClick={extract}>Local extraction</button><button type="button" className="primary" disabled={aiBusy || draft.trim().length < 3} onClick={aiExtract}>{aiBusy ? 'Generating…' : '✦ Generate AI draft'}</button></div></div><Alert text={aiError} /><Alert text={draftNotice} kind="success" /></div>
        <Field label="Food name" required minLength={2} maxLength={100} value={values.food_name} onChange={change('food_name')} placeholder="Vegetable biryani" />
        <div className="formTwo"><Field label="Food category"><select required value={values.food_type} onChange={change('food_type')}><option value="">Select category</option>{FOOD.map(f => <option key={f} value={f}>{foodLabel(f)}</option>)}</select></Field><Field label="Servings available" type="number" min="1" required value={values.servings} onChange={change('servings')} placeholder="150" /></div>
      </>}
      {step === 1 && <>
        <LocationPicker value={values} base={profile} cityLabel="Pickup city" onChange={v => setValues(v)} />
        <div className="formTwo"><Field label="Prepared at" type="datetime-local" required max={LocalDate()} value={values.prepared_at} onChange={change('prepared_at')} /><Field label="Pickup deadline" type="datetime-local" required min={LocalDate()} value={values.pickup_deadline} onChange={change('pickup_deadline')} /></div>
        <Field label="Storage and collection details"><textarea rows="4" minLength={3} maxLength={500} required value={values.storage_details} onChange={change('storage_details')} placeholder="Describe actual storage conditions and pickup instructions." /></Field>
      </>}
      {step === 2 && <><div className="reviewCard"><div className="reviewTop"><div><span className="overline">{foodLabel(values.food_type)}</span><h3>{values.food_name}</h3></div><strong>{fmt(values.servings)}<small> servings</small></strong></div><dl>{[['Pickup city', values.city], ['Pickup address', values.address || 'Not provided'], ['Coordinates', values.latitude + ', ' + values.longitude], ['Prepared at', formatDate(values.prepared_at)], ['Pickup deadline', formatDate(values.pickup_deadline)], ['Storage details', values.storage_details]].map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl></div><label className="check reviewCheck"><input type="checkbox" required />I confirm these are accurate donor-declared details for this demo listing.</label></>}
      <Alert text={error} /><div className="formActions"><button className="secondary" type="button" onClick={() => step === 0 ? onCancel() : setStep(step - 1)} disabled={busy}>{step === 0 ? 'Cancel' : '← Back'}</button><button type="submit" className="primary" disabled={busy || aiBusy}>{busy ? 'Publishing…' : step === 2 ? 'Publish donation →' : 'Continue →'}</button></div>
    </form></div><aside className="formAside"><img src="/winter-relief.png" alt="Community food collection" /><div><h3>Make the handoff count.</h3><p>Accurate information helps eligible NGOs plan collection. The app coordinates logistics; it does not certify food safety.</p></div></aside></section>
}
function DonationCard({ d, profile, view, onAction, now }) {
  const role = profile.role, status = visualStatus(d, now), available = status === 'AVAILABLE';
  const [matches, setMatches] = useState(null), [busy, setBusy] = useState(false), [error, setError] = useState(''), [servings, setServings] = useState(String(d.servings));
  async function doAction(action, body) { setBusy(true); setError(''); try { await call('/donations/' + d.donation_id + '/' + action, 'POST', body); await onAction(action, body) } catch (e) { setError(message(e)) } finally { setBusy(false) } }
  async function findMatches() { if (matches !== null) { setMatches(null); return } setBusy(true); setError(''); try { setMatches(await call('/donations/' + d.donation_id + '/matches')) } catch (e) { setError(message(e)) } finally { setBusy(false) } }
  const km = role === 'NGO' ? distanceKm(d, profile) : null;
  const compatible = role === 'NGO' && likelyCompatible(d, profile, now);
  const urgent = available && new Date(d.pickup_deadline).getTime() - now < 60 * 60000;
  return <article className="donation"><div className="donationHead"><span className="category"><span className={'foodDot ' + (d.food_type === 'NON_VEGETARIAN' ? 'nonveg' : '')} />{foodLabel(d.food_type)}</span><Pill status={status} /></div>
    <h3>{d.food_name}</h3><div className="donationMeta"><span><strong>{fmt(d.servings)}</strong> servings</span><span>·</span><span>{d.city}</span>{km !== null && <><span>·</span><span>{km.toFixed(1)} km</span></>}</div>
    <div className={'deadline ' + (urgent ? 'urgent' : '')}><div><span>Pickup deadline</span><strong>{formatDate(d.pickup_deadline)}</strong></div>{available && <span className="countdown">{deadlineText(d.pickup_deadline, now)}</span>}</div>
    <details className="storage"><summary>Storage and pickup details</summary>{d.address && <p><strong>Pickup address:</strong> {d.address}</p>}<p>{d.storage_details}</p><p className="muted">Prepared {formatDate(d.prepared_at)}</p></details>
    {(view !== 'available' || role === 'DONOR') && <Timeline status={status} />}
    {d.status === 'DISTRIBUTED' && <div className="distributedNote">✓ {fmt(d.distributed_servings)} servings reported distributed</div>}
    <Alert text={error} />
    {role === 'DONOR' && available && <button className="secondary wide" disabled={busy} onClick={findMatches}>{busy ? 'Loading…' : matches !== null ? 'Hide matching NGOs ↑' : 'Find matching NGOs →'}</button>}
    {role === 'NGO' && view === 'available' && available && <><p className={'compat ' + (compatible ? 'good' : '')}>{compatible ? '✓ Appears compatible with your profile' : (compatibilityReasons(d, profile, now).join(' ') || 'Not compatible with the saved profile.') + ' Update Organisation settings if needed.'}</p><button className="primary wide" disabled={busy || !compatible} onClick={() => doAction('claim')}>{busy ? 'Claiming…' : 'Claim donation →'}</button></>}
    {role === 'NGO' && view === 'pickups' && d.status === 'CLAIMED' && <button className="primary wide" disabled={busy} onClick={() => doAction('status', { new_status: 'COLLECTED' })}>{busy ? 'Updating…' : 'Confirm collection →'}</button>}
    {role === 'NGO' && view === 'pickups' && d.status === 'COLLECTED' && <form className="collectForm" onSubmit={e => { e.preventDefault(); doAction('status', { new_status: 'DISTRIBUTED', distributed_servings: Number(servings) }) }}><Field label="Servings distributed" type="number" min="1" max={d.servings} required value={servings} onChange={e => setServings(e.target.value)} /><button className="primary wide" disabled={busy}>{busy ? 'Updating…' : 'Confirm distribution →'}</button></form>}
    {['CLAIMED', 'COLLECTED'].includes(d.status) && d.claimed_by && (String(d.donor_id) === String(profile.organisation_id) || String(d.claimed_by) === String(profile.organisation_id)) && <PickupContact key={d.donation_id} donationId={d.donation_id} call={call} />}
    {matches !== null && <MatchPanel matches={matches} />}
  </article>
}
function Dashboard({ profile, onOut, onProfileSaved }) {
  const isDonor = profile.role === 'DONOR';
  const [tab, setTab] = useState('overview'), [rows, setRows] = useState([]), [personal, setPersonal] = useState([]), [stats, setStats] = useState(null), [error, setError] = useState(''), [busy, setBusy] = useState(true), [city, setCity] = useState(profile.city), [query, setQuery] = useState(profile.city), [notice, setNotice] = useState(''), [search, setSearch] = useState(''), [filter, setFilter] = useState('ALL'), [compatibleOnly, setCompatibleOnly] = useState(true), [now, setNow] = useState(Date.now()), [reload, setReload] = useState(0);
  const notifications = useNotifications(call, tab === 'notifications');
  const personalPath = isDonor ? '/donations/?mine=true&limit=100' : '/pickups/';
  const availablePath = '/donations/?limit=100' + (query ? '&city=' + encodeURIComponent(query) : '');
  useEffect(() => { const timer = setInterval(() => setNow(Date.now()), 30000); return () => clearInterval(timer) }, []);
  useEffect(() => {
    if (['create', 'notifications', 'forecast', 'rescue', 'profile', 'winter'].includes(tab)) return; let active = true; setBusy(true); setError(''); setRows([]);
    Promise.all([call(personalPath), call('/stats/'), (tab === 'available' || (!isDonor && ['overview', 'map'].includes(tab))) ? call(availablePath) : Promise.resolve(null)]).then(([own, s, available]) => { if (active) { setPersonal(own); setStats(s); setRows(!isDonor && ['available', 'overview', 'map'].includes(tab) ? available : own) } }).catch(e => { if (active) setError(message(e)) }).finally(() => { if (active) setBusy(false) }); return () => { active = false }
  }, [tab, query, reload]);
  function navigate(v) { setNotice(''); setSearch(''); setFilter('ALL'); setTab(v); window.scrollTo({ top: 0, behavior: 'smooth' }) }
  function onAction(action, body) { if (action === 'claim') { navigate('pickups'); setNotice('Donation claimed successfully. You can now coordinate collection.') } else { setNotice(body?.new_status === 'COLLECTED' ? 'Collection confirmed.' : 'Distribution recorded. Thank you for completing the handoff.'); setReload(v => v + 1) } }
  const tabs = [['overview', '⌂', 'Overview'], ...(isDonor ? [['mine', '▤', 'My donations'], ['create', '＋', 'New donation'], ['forecast', '◷', 'Planning'], ['rescue', '↗', 'Rescue centre'], ['map', '⌖', 'Donation map']] : [['available', '◎', 'Find donations'], ['map', '⌖', 'Food map'], ['pickups', '▤', 'My pickups'], ['planner', '↗', 'Pickup planner']]), ['winter', '❄', 'Winter relief'], ['notifications', '♧', 'Notifications'], ['impact', '◒', 'Impact'], ['profile', '⚙', 'Organisation settings']];
  const title = { overview: 'Overview', mine: 'My donations', create: 'New donation', available: 'Find donations', pickups: 'My pickups', map: isDonor ? 'Donation map' : 'Food rescue map', planner: 'Pickup planner', notifications: 'Notifications', forecast: 'Planning', impact: 'Impact', profile: 'Organisation settings', winter: 'Winter relief', rescue: 'Rescue Command Centre', }[tab];
  const myActive = personal.filter(d => ['AVAILABLE', 'CLAIMED', 'COLLECTED'].includes(visualStatus(d, now))).length;
  const myCompleted = personal.filter(d => d.status === 'DISTRIBUTED').length;
  const ownServings = personal.reduce((n, d) => n + (d.status === 'DISTRIBUTED' ? Number(d.distributed_servings) : 0), 0);
  const display = rows.filter(d => (!search || [d.food_name, d.city, foodLabel(d.food_type)].join(' ').toLowerCase().includes(search.toLowerCase())) && (filter === 'ALL' || visualStatus(d, now) === filter) && ((tab !== 'available' && !(tab === 'overview' && !isDonor)) || !compatibleOnly || likelyCompatible(d, profile, now))).sort((a, b) => tab === 'available' || (!isDonor && tab === 'overview') ? new Date(a.pickup_deadline) - new Date(b.pickup_deadline) : new Date(b.created_at) - new Date(a.created_at));
  const cardView = tab === 'overview' ? (isDonor ? 'mine' : 'available') : tab;
  const statCards = <div className="stats"><div className="stat"><span className="statIcon">◉</span><span>Platform servings distributed</span><strong>{stats ? fmt(stats.distributed_servings) : '—'}</strong><small>Reported by collecting NGOs</small></div><div className="stat"><span className="statIcon">✓</span><span>Completed donations · platform</span><strong>{stats ? fmt(stats.completed_donations) : '—'}</strong><small>Distributed batches</small></div><div className="stat"><span className="statIcon">↗</span><span>{isDonor ? 'Your active donations' : 'Your active pickups'}</span><strong>{busy && !personal.length ? '—' : fmt(myActive)}</strong><small>{isDonor ? 'Open or in progress' : 'Claimed or collected'}</small></div></div>;
  return <div className="layout"><aside className="sidebar"><Brand /><div className="workspaceLabel">WORKSPACE</div><div className="profile"><div className="avatar">{profile.name.slice(0, 2).toUpperCase()}</div><div><strong>{profile.name}</strong><small>{label(profile.role)} · {profile.city}</small></div></div><nav aria-label="Workspace navigation">{tabs.map(([k, i, t]) => <button key={k} className={tab === k ? 'active' : ''} aria-current={tab === k ? 'page' : undefined} onClick={() => navigate(k)}><Glyph>{i}</Glyph>{t}{tab === k && <span className="navActive">›</span>}</button>)}</nav><div className="sideBottom"><span><span className="dot" /> Demo workspace</span><button onClick={onOut}>↪ Sign out</button></div></aside>
    <main className="dashboard"><header className="topbar"><div className="breadcrumb">Workspace <span>/</span> {title}</div><div className="topActions"><NotificationBell state={notifications} onClick={() => navigate('notifications')} /><div className="topRole"><span className="dot" />{label(profile.role)} account</div></div></header><section className="dashboardBody">
      <div className="dashboardHeader"><div><span className="overline">{profile.city} · Food redistribution</span><h1>{title}</h1><p className="muted">{tab === 'overview' ? 'Welcome back, ' + profile.name + '.' : tab === 'mine' ? 'Manage and track your submitted food donations.' : tab === 'available' ? 'Find food listings that suit your collection capacity.' : tab === 'pickups' ? 'Manage claimed donations through to distribution.' : tab === 'notifications' ? 'Stay up to date with food rescue activity.' : tab === 'winter' ? 'Weather-aware rescue coordination and seasonal impact.' : tab === 'profile' ? 'Update your organisation location and collection preferences.' : tab === 'forecast' ? "Plan upcoming events, estimate potential food surplus, and review your organisation's historical listing patterns." : tab === 'rescue' ? 'Explore feasible NGO capacity and generate read-only food allocation recommendations.' : tab === 'impact' ? 'See the results of completed handoffs.' : tab === 'map' ? 'Explore donation locations and collection coverage.' : tab === 'planner' ? 'Plan a capacity- and deadline-aware collection sequence.' : 'Share surplus food with nearby eligible NGOs.'}</p></div>{!['create', 'impact', 'map', 'planner', 'notifications', 'forecast', 'rescue', 'profile', 'winter'].includes(tab) && <button className="primary" onClick={() => isDonor ? navigate('create') : navigate('available')}>{isDonor ? '+ New donation' : 'Find food →'}</button>}</div>
      <Alert text={notice} kind="success" /><Alert text={error} />
      {tab === 'overview' && <><div className="welcomeBanner"><div><span className="bannerLabel">Winter relief · FeastForward</span><h2>{isDonor ? 'Make winter a little warmer.' : 'Bring warmth to your community.'}</h2><p>{isDonor ? 'List your surplus and let FeastForward find compatible NGOs for pickup.' : 'Explore available surplus, claim a suitable donation and coordinate the handoff.'}</p><div className="bannerActions"><button className="bannerButton" onClick={() => navigate(isDonor ? 'create' : 'available')}>{isDonor ? 'Create a donation' : 'Browse donations'} →</button><button className="winterLink" onClick={() => navigate('winter')}>Winter relief →</button></div></div><img src="/winter-relief.png" alt="Community volunteers sharing a meal tray" /></div>{statCards}<div className="listHead"><div><h2>{isDonor ? 'Recent donations' : 'Nearby compatible donations'}</h2><p className="muted"> {isDonor ? 'Check the latest status of your listings.' : 'Matched against your saved NGO profile.'}</p></div><button className="secondary" onClick={() => navigate(isDonor ? 'mine' : 'available')}>View all →</button></div></>}
      {tab === 'winter' ? <WinterWorkspace profile={profile} call={call} navigate={navigate} /> : tab === 'rescue' ? (isDonor ? <RescueWorkspace call={call} /> : <div className="empty">Rescue Centre is available to donor accounts.</div>) : tab === 'profile' ? <section className="panel formPanel profilePanel"><h2>Edit organisation profile</h2><OrganisationForm profile={profile} call={call} onCancel={() => navigate('overview')} onSaved={updated => { onProfileSaved(updated); setCity(updated.city); setQuery(updated.city); setCompatibleOnly(true); navigate('overview'); setNotice('Organisation settings saved.') }} /></section> : tab === 'forecast' ? <ForecastWorkspace call={call} /> : tab === 'notifications' ? <NotificationCenter state={notifications} navigate={navigate} profile={profile} /> : tab === 'map' ? (busy ? <div className="empty">Loading mapped listings…</div> : <MapWorkspace profile={profile} rows={rows} now={now} city={city} setCity={setCity} applyCity={() => setQuery(city)} onRefresh={() => setReload(n => n + 1)} renderCard={d => <DonationCard key={d.donation_id} d={d} profile={profile} view={isDonor ? 'mine' : 'available'} onAction={onAction} now={now} />} />) : tab === 'planner' ? (busy ? <div className="empty">Loading claimed pickups…</div> : <PlannerWorkspace profile={profile} personal={personal} now={now} onRefresh={() => setReload(n => n + 1)} navigate={navigate} />) : tab === 'create' ? <DonationForm profile={profile} onCancel={() => navigate('mine')} onSaved={() => { navigate('mine'); setNotice('Donation published successfully. It is now available for eligible NGOs.') }} /> : tab === 'impact' ? <>{statCards}<section className="impactGrid"><article className="panel"><span className="overline">Your completed handoffs</span><h2>{fmt(ownServings)} <small>servings</small></h2><p className="muted">{myCompleted} completed {isDonor ? 'donations' : 'pickups'} in the records currently loaded.</p><div className="impactBar"><div style={{ width: personal.length ? Math.min(100, myCompleted / personal.length * 100) + '%' : '0%' }} /></div><p className="small muted">Completed / {fmt(personal.length)} loaded records</p></article><article className="panel impactStory"><h2>Every handoff counts.</h2><p>Only donations marked distributed contribute to the reported impact. These are reported servings, not an estimate of unique people fed.</p><button className="secondary" onClick={() => navigate(isDonor ? 'mine' : 'pickups')}>View your history →</button></article></section></> : <>
        {tab !== 'overview' && <div className="toolbar"><Field label="Search listings" value={search} onChange={e => setSearch(e.target.value)} placeholder="Food, city, or category" />{tab === 'available' ? <><form className="cityFilter" onSubmit={e => { e.preventDefault(); setQuery(city) }}><Field label="Pickup city" value={city} onChange={e => setCity(e.target.value)} placeholder="All cities" /><button className="secondary">Apply</button></form><label className="check compatToggle"><input type="checkbox" checked={compatibleOnly} onChange={e => setCompatibleOnly(e.target.checked)} /> Compatible with my profile</label></> : <Field label="Status"><select value={filter} onChange={e => setFilter(e.target.value)}>{['ALL', ...statusList, 'EXPIRED', 'CANCELLED'].map(s => <option key={s} value={s}>{s === 'ALL' ? 'All statuses' : label(s)}</option>)}</select></Field>}<button className="secondary refresh" onClick={() => setReload(v => v + 1)}>↻ Refresh</button></div>}
        {busy ? <div className="loadingGrid">{[1, 2, 3].map(i => <div className="skeleton" key={i}><div /><div /><div /></div>)}</div> : display.length === 0 ? <div className="empty"><div className="emptyIcon">↗</div><strong>No {tab === 'pickups' ? 'pickups' : 'donations'} yet</strong><p>{isDonor ? 'Your first listing starts a new food rescue journey.' : tab === 'pickups' ? 'Claim an available donation to see it here.' : 'Try another city or check back for new listings.'}</p><button className="primary" onClick={() => isDonor ? navigate('create') : tab === 'available' ? (setCompatibleOnly(false), setCity(''), setQuery(''), setSearch(''), setReload(v => v + 1)) : navigate('available')}>{isDonor ? 'Create donation' : tab === 'available' ? 'Show all available food' : 'Browse donations'} →</button></div> : <><div className="resultCount">{tab === 'overview' ? Math.min(3, display.length) : display.length} {display.length === 1 ? 'listing' : 'listings'} shown</div><div className="cards">{(tab === 'overview' ? display.slice(0, 3) : display).map(d => <DonationCard key={d.donation_id} d={d} profile={profile} view={cardView} onAction={onAction} now={now} />)}</div></>}
      </>}
      <footer>FeastForward · Demo food listings are donor-declared. Verify food safety before collection.</footer></section></main></div>
}

function App() {
  const [loading, setLoading] = useState(true), [authed, setAuthed] = useState(false), [profile, setProfile] = useState(null), [error, setError] = useState('');
  async function refresh() { setLoading(true); setError(''); try { const s = await fetchAuthSession(); if (!s.tokens?.accessToken) { setAuthed(false); setProfile(null); return } setAuthed(true); try { setProfile(await call('/profile')) } catch (e) { if (e.status === 404) setProfile(null); else throw e } } catch (e) { setError(message(e)) } finally { setLoading(false) } }
  useEffect(() => { if (cfg.api && cfg.pool && cfg.client) refresh(); else setLoading(false) }, []);
  async function out() { await signOut(); setAuthed(false); setProfile(null); setError('') }
  if (!cfg.api || !cfg.pool || !cfg.client) return <main className="setup"><div className="setupCard"><Brand /><h2>Configure FeastForward</h2><p>Set VITE_API_URL, VITE_COGNITO_USER_POOL_ID and VITE_COGNITO_CLIENT_ID in frontend/.env, then restart Vite.</p></div></main>;
  if (loading) return <main className="setup"><div className="setupCard"><Brand /><p>Connecting to FeastForward…</p></div></main>;
  if (error) return <main className="setup"><div className="setupCard"><Brand /><Alert text={error} /><button className="primary" onClick={refresh}>Retry</button> <button className="secondary" onClick={out}>Sign out</button></div></main>;
  if (!authed) return <AuthPage onLogin={refresh} />;
  if (!profile) return <Setup onDone={refresh} onOut={out} />;
  return <Dashboard profile={profile} onOut={out} onProfileSaved={setProfile} />;
}
createRoot(document.getElementById('root')).render(<App />);
