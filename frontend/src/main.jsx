import React, {useEffect, useState} from 'react';
import {createRoot} from 'react-dom/client';
import {Amplify} from 'aws-amplify';
import {fetchAuthSession, signIn, signUp, confirmSignUp, resendSignUpCode, signOut, resetPassword, confirmResetPassword} from 'aws-amplify/auth';
import './style.css';

const cfg = {
  api: (import.meta.env.VITE_API_URL || '').replace(/\/$/, ''),
  pool: import.meta.env.VITE_COGNITO_USER_POOL_ID,
  client: import.meta.env.VITE_COGNITO_CLIENT_ID
};
if (cfg.api && cfg.pool && cfg.client) Amplify.configure({Auth:{Cognito:{
  userPoolId:cfg.pool,userPoolClientId:cfg.client,loginWith:{email:true},signUpVerificationMethod:'code'
}}});

const FOOD=['VEGETARIAN','NON_VEGETARIAN','VEGAN','OTHER'];
const foodLabel = v => ({VEGETARIAN:'Vegetarian',NON_VEGETARIAN:'Non-vegetarian',VEGAN:'Vegan',OTHER:'Other'}[v] || v);
const label = v => String(v || '').toLowerCase().replaceAll('_',' ').replace(/^./,m=>m.toUpperCase());
const formatDate = x => new Date(x).toLocaleString([], {dateStyle:'medium',timeStyle:'short'});
const message = e => typeof e?.message === 'string' ? e.message : 'Something went wrong.';
function apiError(data,status){if(Array.isArray(data?.detail))return data.detail.map(x=>x.msg).join('; ');return data?.detail || data?.message || `Request failed (${status})`;}
async function call(path, method='GET', body){
  const session=await fetchAuthSession();
  const token=session.tokens?.accessToken?.toString();
  if(!token) throw Object.assign(new Error('Please sign in again.'),{status:401});
  const response=await fetch(cfg.api+path,{method,headers:{Authorization:'Bearer '+token,...(body?{'Content-Type':'application/json'}:{})},...(body?{body:JSON.stringify(body)}:{})});
  const data=await response.json().catch(()=>null);
  if(!response.ok) throw Object.assign(new Error(apiError(data,response.status)),{status:response.status});
  return data;
}
function Brand(){return <div className="brand"><span className="mark">ff<span>↗</span></span><span>Feast<span className="brandLight">Forward</span></span></div>}
function Field({label,children,...props}){return <label className="field"><span>{label}</span>{children || <input {...props}/>}</label>}
function Alert({text,kind='error'}){return text?<div className={'alert '+kind} role="status">{text}</div>:null}
function Pill({status}){return <span className={'pill '+(status||'').toLowerCase()}>{label(status)}</span>}
function Empty({title,detail}){return <div className="empty"><strong>{title}</strong><p>{detail}</p></div>}
function LocalDate(offset=0){const d=new Date(Date.now()+offset*60000);return new Date(d-d.getTimezoneOffset()*60000).toISOString().slice(0,16)}

function AuthPage({onLogin}){
  const [mode,setMode]=useState('login'),[email,setEmail]=useState(''),[password,setPassword]=useState(''),[code,setCode]=useState(''),[error,setError]=useState(''),[notice,setNotice]=useState(''),[busy,setBusy]=useState(false);
  const change=m=>{setMode(m);setError('');setNotice('');setCode('')};
  async function submit(e){e.preventDefault();setBusy(true);setError('');setNotice('');
    try{
      if(mode==='signup'){const r=await signUp({username:email,password,options:{userAttributes:{email}}});change(r.isSignUpComplete?'login':'confirm');setNotice(r.isSignUpComplete?'Account created. Sign in.':'Enter the code sent to your email.')}
      else if(mode==='confirm'){await confirmSignUp({username:email,confirmationCode:code});change('login');setNotice('Email confirmed. Sign in to continue.')}
      else if(mode==='reset'){await resetPassword({username:email});change('newpass');setNotice('Check your inbox for a reset code.')}
      else if(mode==='newpass'){await confirmResetPassword({username:email,confirmationCode:code,newPassword:password});change('login');setPassword('');setNotice('Password updated. Sign in.')}
      else {const r=await signIn({username:email,password,options:{authFlowType:'USER_PASSWORD_AUTH'}});
        if(r.isSignedIn){setPassword('');await onLogin();}
        else if(r.nextStep?.signInStep==='CONFIRM_SIGN_UP'){change('confirm');setNotice('Confirm your email to continue.')}
        else throw new Error('Additional sign-in step: '+r.nextStep?.signInStep);
      }
    }catch(e){setError(message(e))}finally{setBusy(false)}
  }
  const title={login:'Welcome back',signup:'Create an account',confirm:'Confirm your email',reset:'Reset your password',newpass:'Choose a new password'}[mode];
  return <main className="auth"><section className="authIntro"><Brand/><div className="introContent"><div className="eyebrow">Food redistribution</div><h1>Good food.<br/>A second chance.</h1><p>Connect surplus food with organisations that can collect and distribute it. Every verified handoff makes a difference.</p><div className="introSteps"><span>List surplus</span><span>Match NGOs</span><span>Track delivery</span></div></div><small>FeastForward · AWS-powered hackathon demo</small></section>
  <section className="authPanel"><div className="authForm"><h2>{title}</h2><p className="muted">{mode==='login'?'Sign in to manage donations and pickups.':'Use your email to access FeastForward.'}</p>
  <form onSubmit={submit}><Field label="Email address" type="email" autoComplete="email" required value={email} onChange={e=>setEmail(e.target.value)}/>
  {['login','signup','newpass'].includes(mode)&&<Field label={mode==='newpass'?'New password':'Password'} type="password" required value={password} autoComplete={mode==='login'?'current-password':'new-password'} onChange={e=>setPassword(e.target.value)}/>}
  {['signup','newpass'].includes(mode)&&<p className="hint">8+ characters, uppercase, lowercase, number and symbol.</p>}
  {['confirm','newpass'].includes(mode)&&<Field label="Email verification code" inputMode="numeric" autoComplete="one-time-code" required value={code} onChange={e=>setCode(e.target.value)}/>}
  <Alert text={error}/><Alert text={notice} kind="success"/>
  <button className="primary wide" disabled={busy} type="submit">{busy?'Please wait…':({login:'Sign in',signup:'Create account',confirm:'Verify email',reset:'Send reset code',newpass:'Save new password'}[mode])}</button></form>
  {mode==='login'?<div className="authLinks"><button onClick={()=>change('signup')}>Create account</button><button onClick={()=>change('reset')}>Forgot password?</button></div>:<div className="authLinks"><button onClick={()=>change('login')}>Back to sign in</button>{mode==='confirm'&&<button onClick={async()=>{try{await resendSignUpCode({username:email});setNotice('A new code was sent.')}catch(e){setError(message(e))}}}>Resend code</button>}</div>}
  </div></section></main>
}

function Setup({onDone,onOut}){
  const [role,setRole]=useState('DONOR'),[foods,setFoods]=useState(['VEGETARIAN']),[busy,setBusy]=useState(false),[error,setError]=useState('');
  async function submit(e){e.preventDefault();setBusy(true);setError('');const f=new FormData(e.currentTarget);
    const data={name:f.get('name'),role,city:f.get('city'),latitude:Number(f.get('latitude')),longitude:Number(f.get('longitude'))};
    if(role==='NGO')Object.assign(data,{capacity:Number(f.get('capacity')),collection_radius:Number(f.get('radius')),accepted_food_types:foods});
    try{await call('/organisations','POST',data);await onDone()}catch(e){setError(message(e))}finally{setBusy(false)}
  }
  return <main className="setup"><div className="setupHeader"><Brand/><button className="secondary" onClick={onOut}>Sign out</button></div><div className="setupCard"><h1>Set up your organisation</h1><p className="muted">Choose how you'll participate. Use fictional organisation details for the demo.</p><div className="roleChoice">{['DONOR','NGO'].map(r=><button key={r} type="button" className={role===r?'selected':''} onClick={()=>setRole(r)}><strong>{r==='DONOR'?'Food donor':'NGO'}</strong><span>{r==='DONOR'?'List surplus food':'Collect and distribute food'}</span></button>)}</div>
  <form onSubmit={submit}><Field label="Organisation name" name="name" required minLength={2} maxLength={100}/><Field label="City" name="city" defaultValue="Coimbatore" required minLength={2}/>
    <div className="formTwo"><Field label="Latitude" name="latitude" type="number" min="-90" max="90" step="any" defaultValue="11.0168" required/><Field label="Longitude" name="longitude" type="number" min="-180" max="180" step="any" defaultValue="76.9558" required/></div><p className="hint">Default coordinates are illustrative in Coimbatore; adjust for your demo location.</p>
    {role==='NGO'&&<><div className="formTwo"><Field label="Capacity (servings)" name="capacity" type="number" min="1" defaultValue="100" required/><Field label="Collection radius (km)" name="radius" type="number" min="0.1" step="0.1" defaultValue="10" required/></div><fieldset><legend>Accepted food types</legend>{FOOD.map(f=><label className="check" key={f}><input type="checkbox" checked={foods.includes(f)} onChange={e=>setFoods(old=>e.target.checked?[...old,f]:old.filter(x=>x!==f))}/>{foodLabel(f)}</label>)}</fieldset></>}
    <Alert text={error}/><button className="primary wide" disabled={busy ||(role==='NGO'&&!foods.length)}>{busy?'Saving…':'Create organisation'}</button></form></div></main>
}

function DonationForm({profile,onSaved,onCancel}){
  const [error,setError]=useState(''),[busy,setBusy]=useState(false);
  async function submit(e){e.preventDefault();setBusy(true);setError('');const f=new FormData(e.currentTarget);
    try{await call('/donations/','POST',{food_name:f.get('food_name'),food_type:f.get('food_type'),servings:Number(f.get('servings')),city:f.get('city'),latitude:Number(f.get('latitude')),longitude:Number(f.get('longitude')),prepared_at:new Date(f.get('prepared_at')).toISOString(),pickup_deadline:new Date(f.get('pickup_deadline')).toISOString(),storage_details:f.get('storage_details')});await onSaved()}catch(e){setError(message(e))}finally{setBusy(false)}
  }
  return <section className="panel formPanel"><div className="sectionHead"><div><h2>Create a donation</h2><p className="muted">Enter donor-declared food and pickup information.</p></div><button className="secondary" onClick={onCancel}>Cancel</button></div>
    <form onSubmit={submit}><Field label="Food name" name="food_name" required minLength={2} maxLength={100} placeholder="e.g. Vegetable biryani"/>
    <div className="formTwo"><Field label="Food category"><select name="food_type">{FOOD.map(f=><option key={f} value={f}>{foodLabel(f)}</option>)}</select></Field><Field label="Servings available" name="servings" type="number" min="1" required defaultValue="50"/></div>
    <Field label="Pickup city" name="city" required defaultValue={profile.city}/><div className="formTwo"><Field label="Latitude" name="latitude" type="number" step="any" min="-90" max="90" required defaultValue={profile.latitude}/><Field label="Longitude" name="longitude" type="number" step="any" min="-180" max="180" required defaultValue={profile.longitude}/></div>
    <div className="formTwo"><Field label="Prepared at" name="prepared_at" type="datetime-local" required defaultValue={LocalDate(-10)}/><Field label="Pickup deadline" name="pickup_deadline" type="datetime-local" required defaultValue={LocalDate(120)}/></div>
    <Field label="Storage and pickup details"><textarea name="storage_details" rows="4" required minLength={3} maxLength={500} placeholder="Conditions and collection instructions (demo details only)."/></Field>
    <p className="hint">The platform does not certify that food is safe; the collecting NGO must verify it.</p><Alert text={error}/><button className="primary" disabled={busy}>{busy?'Creating…':'Publish donation'}</button></form>
  </section>
}

function DonationCard({d,role,view,onAction}){
  const [matches,setMatches]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState(''),[servings,setServings]=useState(String(d.servings));
  async function doAction(action, body){setBusy(true);setError('');try{await call('/donations/'+d.donation_id+'/'+action,'POST',body);await onAction()}catch(e){setError(message(e))}finally{setBusy(false)}}
  async function findMatches(){if(matches!==null){setMatches(null);return}setBusy(true);setError('');try{setMatches(await call('/donations/'+d.donation_id+'/matches'))}catch(e){setError(message(e))}finally{setBusy(false)}}
  const expired=new Date(d.pickup_deadline)<new Date()&&d.status==='AVAILABLE';
  return <article className="donation"><div className="donationHead"><span className="foodType">{foodLabel(d.food_type)}</span><Pill status={expired?'EXPIRED':d.status}/></div><h3>{d.food_name}</h3><div className="donationMeta"><strong>{d.servings}</strong> servings <span>•</span> {d.city}</div>
  <dl><div><dt>Pickup deadline</dt><dd>{formatDate(d.pickup_deadline)}</dd></div><div><dt>Storage</dt><dd>{d.storage_details}</dd></div>{d.status==='DISTRIBUTED'&&<div><dt>Distributed</dt><dd>{d.distributed_servings} servings</dd></div>}</dl>
  <Alert text={error}/>
  {role==='DONOR'&&d.status==='AVAILABLE'&&!expired&&<button className="secondary wide" disabled={busy} onClick={findMatches}>{busy?'Loading…':matches!==null?'Hide matches':'Find matching NGOs'}</button>}
  {role==='NGO'&&view==='available'&&d.status==='AVAILABLE'&&!expired&&<button className="primary wide" disabled={busy} onClick={()=>doAction('claim')}>{busy?'Claiming…':'Claim donation'}</button>}
  {role==='NGO'&&view==='pickups'&&d.status==='CLAIMED'&&<button className="primary wide" disabled={busy} onClick={()=>doAction('status',{new_status:'COLLECTED'})}>{busy?'Updating…':'Confirm collection'}</button>}
  {role==='NGO'&&view==='pickups'&&d.status==='COLLECTED'&&<form className="collectForm" onSubmit={e=>{e.preventDefault();doAction('status',{new_status:'DISTRIBUTED',distributed_servings:Number(servings)})}}><Field label="Servings distributed" type="number" min="1" max={d.servings} required value={servings} onChange={e=>setServings(e.target.value)}/><button className="primary wide" disabled={busy}>{busy?'Updating…':'Confirm distribution'}</button></form>}
  {matches!==null&&<div className="matches"><h4>Eligible NGOs</h4>{!matches.length?<p className="muted">No eligible NGOs found.</p>:matches.map(m=><div key={m.organisation_id} className="match"><div><strong>{m.organisation_name}</strong><small>{Number(m.distance_km).toFixed(1)} km straight-line · capacity fit {Math.round(m.capacity_fit_score*100)}%</small></div><b>{Math.round(m.total_score*100)}<small>/100</small></b></div>)}</div>}
  </article>
}

function Dashboard({profile,onOut}){
  const isDonor=profile.role==='DONOR',[tab,setTab]=useState(isDonor?'mine':'available'),[rows,setRows]=useState([]),[stats,setStats]=useState(null),[error,setError]=useState(''),[busy,setBusy]=useState(true),[city,setCity]=useState(profile.city),[query,setQuery]=useState(profile.city),[notice,setNotice]=useState('');
  async function load(view=tab,filter=query){if(view==='create')return;setBusy(true);setError('');try{const path=view==='mine'?'/donations/?mine=true&limit=100':view==='pickups'?'/pickups/':'/donations/?limit=100'+(filter?'&city='+encodeURIComponent(filter):'');const [r,s]=await Promise.all([call(path),call('/stats/')]);setRows(r);setStats(s);}catch(e){setError(message(e))}finally{setBusy(false)}}
  useEffect(()=>{let active=true;const view=tab;if(view==='create'){setBusy(false);return}setRows([]);setBusy(true);setError('');const path=view==='mine'?'/donations/?mine=true&limit=100':view==='pickups'?'/pickups/':'/donations/?limit=100'+(query?'&city='+encodeURIComponent(query):'');Promise.all([call(path),call('/stats/')]).then(([r,s])=>{if(active){setRows(r);setStats(s)}}).catch(e=>{if(active)setError(message(e))}).finally(()=>{if(active)setBusy(false)});return()=>{active=false}},[tab,query]);
  const tabs=isDonor?[['mine','My donations'],['create','New donation']]:[['available','Available donations'],['pickups','My pickups']];
  const title={mine:'My donations',create:'New donation',available:'Available donations',pickups:'My pickups'}[tab];
  return <div className="layout"><aside className="sidebar"><Brand/><div className="profile"><div className="avatar">{profile.name.slice(0,2).toUpperCase()}</div><strong>{profile.name}</strong><small>{label(profile.role)} · {profile.city}</small></div><nav>{tabs.map(([k,t])=><button key={k} className={tab===k?'active':''} onClick={()=>{setTab(k);setNotice('')}}>{t}</button>)}</nav><div className="sideBottom"><small>Demo workspace</small><button onClick={onOut}>Sign out</button></div></aside>
  <main className="dashboard"><header className="dashboardHeader"><div><span className="eyebrow">FeastForward / {isDonor?'Donor':'NGO'}</span><h1>{title}</h1><p className="muted">{isDonor?'Turn surplus into shared meals.':'Find surplus and coordinate collection. Eligibility is checked when claiming.'}</p></div>{tab!=='create'&&<button className={isDonor?'primary':'secondary'} onClick={()=>isDonor?setTab('create'):load()}>{isDonor?'+ New donation':'Refresh'}</button>}</header>
  {stats&&<section className="stats"><div className="stat"><span>Meals distributed · platform</span><strong>{Number(stats.distributed_servings).toLocaleString()}</strong><small>NGO-reported servings</small></div><div className="stat"><span>Completed donations · platform</span><strong>{Number(stats.completed_donations).toLocaleString()}</strong><small>Distributed batches</small></div><div className="stat"><span>{isDonor?'My organisation':'Collection capacity'}</span><strong className={isDonor?'statText':''}>{isDonor?profile.city:profile.capacity}</strong><small>{isDonor?'Pickup area':'Servings per pickup'}</small></div></section>}
  {tab==='create'?<DonationForm profile={profile} onCancel={()=>setTab('mine')} onSaved={()=>{setNotice('Donation published successfully.');setTab('mine')}}/>:<><Alert text={notice} kind="success"/><Alert text={error}/>{tab==='available'&&<form className="search" onSubmit={e=>{e.preventDefault();setQuery(city)}}><Field label="Filter by city" value={city} onChange={e=>setCity(e.target.value)} placeholder="All cities"/><button className="secondary">Search</button></form>}
  {busy?<div className="panel loading">Loading donations…</div>:rows.length===0?<Empty title="No donations found" detail={isDonor?'Create your first donation to get started.':'Try a different city or check back when a donor lists food.'}/>:<div className="cards">{rows.map(d=><DonationCard key={d.donation_id} d={d} role={profile.role} view={tab} onAction={()=>load()}/>)}</div>}</>}
  <footer>Food listings are donor-declared. Confirm food safety before collection.</footer></main></div>
}

function App(){
  const [loading,setLoading]=useState(true),[authed,setAuthed]=useState(false),[profile,setProfile]=useState(null),[error,setError]=useState('');
  async function refresh(){setLoading(true);setError('');try{const s=await fetchAuthSession();if(!s.tokens?.accessToken){setAuthed(false);setProfile(null);return}setAuthed(true);try{setProfile(await call('/profile'))}catch(e){if(e.status===404)setProfile(null);else throw e}}catch(e){setError(message(e))}finally{setLoading(false)}}
  useEffect(()=>{if(cfg.api&&cfg.pool&&cfg.client)refresh();else setLoading(false)},[]);
  async function out(){await signOut();setAuthed(false);setProfile(null);setError('')}
  if(!cfg.api||!cfg.pool||!cfg.client)return <main className="setup"><div className="setupCard"><Brand/><h2>Configure FeastForward</h2><p>Set VITE_API_URL, VITE_COGNITO_USER_POOL_ID and VITE_COGNITO_CLIENT_ID in frontend/.env, then restart Vite.</p></div></main>;
  if(loading)return <main className="setup"><div className="setupCard"><Brand/><p>Connecting to FeastForward…</p></div></main>;
  if(error)return <main className="setup"><div className="setupCard"><Brand/><Alert text={error}/><button className="primary" onClick={refresh}>Retry</button> <button className="secondary" onClick={out}>Sign out</button></div></main>;
  if(!authed)return <AuthPage onLogin={refresh}/>;
  if(!profile)return <Setup onDone={refresh} onOut={out}/>;
  return <Dashboard profile={profile} onOut={out}/>;
}
createRoot(document.getElementById('root')).render(<App/>);
