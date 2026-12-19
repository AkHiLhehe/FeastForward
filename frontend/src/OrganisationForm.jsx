import React,{useState} from 'react';
import LocationPicker,{locationValid} from './LocationPicker.jsx';
import {FOOD,foodLabel} from './workflow.js';
const localDate=v=>{if(!v)return '';const d=new Date(v);return new Date(d-d.getTimezoneOffset()*60000).toISOString().slice(0,16)};

export default function OrganisationForm({profile,call,onSaved,onCancel}){
  const [role,setRole]=useState(profile?.role||'DONOR'),[name,setName]=useState(profile?.name||''),[loc,setLoc]=useState({city:profile?.city||'Coimbatore',address:profile?.address||'',latitude:profile?.latitude??'',longitude:profile?.longitude??''});
  const [capacity,setCapacity]=useState(profile?.capacity??''),[radius,setRadius]=useState(profile?.collection_radius??'10'),[foods,setFoods]=useState(profile?.accepted_food_types||['VEGETARIAN']),[until,setUntil]=useState(localDate(profile?.available_until)),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const [winterRelief,setWinterRelief]=useState(profile?.winter_relief===true);
  async function submit(e){
    e.preventDefault();setError('');
    if(!locationValid(loc)){setError('Choose a valid location using search, GPS or the map.');return;}
    if(role==='NGO'&&(!foods.length||!Number.isInteger(Number(capacity))||Number(capacity)<1||Number(radius)<=0)){setError('Enter collection capacity, radius and at least one food category.');return;}
    const body={name:name.trim(),role,city:loc.city.trim(),address:loc.address.trim(),latitude:Number(loc.latitude),longitude:Number(loc.longitude),...(role==='NGO'?{capacity:Number(capacity),collection_radius:Number(radius),accepted_food_types:foods,winter_relief:winterRelief,available_until:until?new Date(until).toISOString():null}:{})};
    setBusy(true);try{const saved=await call(profile?'/profile':'/organisations','POST',body);await onSaved(saved)}catch(e){setError(e.message||'Could not save profile.')}finally{setBusy(false)}
  }
  return <form onSubmit={submit} className="organisationForm">
    {!profile&&<div className="roleChoice">{['DONOR','NGO'].map(r=><button key={r} type="button" className={role===r?'selected':''} onClick={()=>setRole(r)}><strong>{r==='DONOR'?'Food donor':'NGO'}</strong><span>{r==='DONOR'?'List surplus food':'Collect and distribute food'}</span></button>)}</div>}
    {profile&&<p className="muted">Account role: <strong>{role==='NGO'?'NGO':'Food donor'}</strong> · roles cannot be changed after registration.</p>}
    <label className="field"><span>Organisation name</span><input required minLength={2} maxLength={100} value={name} onChange={e=>setName(e.target.value)}/></label>
    <LocationPicker value={loc} onChange={setLoc} base={profile||{latitude:11.0168,longitude:76.9558}}/>
    {role==='NGO'&&<><h3>Collection preferences</h3><div className="formTwo"><label className="field"><span>Maximum capacity (servings)</span><input type="number" min="1" step="1" required value={capacity} onChange={e=>setCapacity(e.target.value)} placeholder="e.g. 200"/></label><label className="field"><span>Collection radius (km)</span><input type="number" min="0.1" step="0.1" required value={radius} onChange={e=>setRadius(e.target.value)}/></label></div><p className="hint">Donations exceeding your capacity or radius cannot be claimed.</p>
    <fieldset><legend>Accepted food types</legend>{FOOD.map(f=><label className="check" key={f}><input type="checkbox" checked={foods.includes(f)} onChange={e=>setFoods(v=>e.target.checked?[...v,f]:v.filter(x=>x!==f))}/>{foodLabel(f)}</label>)}</fieldset>
    <label className="field"><span>Available until (optional, local time)</span><input type="datetime-local" value={until} onChange={e=>setUntil(e.target.value)}/></label><p className="hint">Leave blank if you have no fixed availability cutoff. Existing claims are not cancelled by changing preferences.</p><label className="check"><input type="checkbox" checked={winterRelief} onChange={e=>setWinterRelief(e.target.checked)}/> Participate in winter relief (self-reported)</label><p className="hint">Select only if your NGO is actively supporting winter relief. This affects recommendations, not eligibility.</p></>}
    {error&&<div role="alert" className="alert error">{error}</div>}
    <div className="formActions">{onCancel&&<button type="button" className="secondary" disabled={busy} onClick={onCancel}>Cancel</button>}<button className="primary" disabled={busy||(role==='NGO'&&!foods.length)}>{busy?'Saving…':profile?'Save changes':'Create organisation'}</button></div>
  </form>
}
