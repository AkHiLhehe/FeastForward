import React,{useState,useEffect} from 'react';
import GeoMap from './GeoMap.jsx';
import {distanceKm,likelyCompatible,visualStatus,deadlineText,foodLabel} from './workflow.js';
import {planPickups,MAX_STOPS,coordinatesOk} from './pickupPlanner.js';
const time=t=>new Date(t).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
const km=n=>Number.isFinite(n)?n.toFixed(1)+' km':'—';
const mins=n=>Math.ceil(n)+' min';
const pointsAt=(rows,now)=>rows.map(d=>({...d,status:visualStatus(d,now),urgent:new Date(d.pickup_deadline).getTime()-now<60*60000&&visualStatus(d,now)==='AVAILABLE'}));

export function MapWorkspace({profile,rows,now,city,setCity,applyCity,onRefresh,renderCard}){
  const isDonor=profile.role==='DONOR';
  const [search,setSearch]=useState(''),[compatible,setCompatible]=useState(true),[selected,setSelected]=useState(null);
  const filtered=rows.filter(d=>[d.food_name,d.city,foodLabel(d.food_type)].join(' ').toLowerCase().includes(search.toLowerCase())&&(isDonor||!compatible||likelyCompatible(d,profile,now)));
  const points=pointsAt(filtered,now),active=filtered.find(d=>d.donation_id===selected)||filtered[0];
  return <section className="mapWorkspace">
    <div className="mapToolbar panel"><label className="field"><span>Search food or city</span><input type="search" value={search} onChange={e=>setSearch(e.target.value)} placeholder="e.g. biryani"/></label>
    {!isDonor&&<><form className="mapCity" onSubmit={e=>{e.preventDefault();applyCity()}}><label className="field"><span>Pickup city</span><input value={city} onChange={e=>setCity(e.target.value)} placeholder="All cities"/></label><button className="secondary">Apply</button></form><label className="check"><input type="checkbox" checked={compatible} onChange={e=>setCompatible(e.target.checked)}/> Compatible only</label></>}
    <button className="secondary" onClick={onRefresh}>↻ Refresh listings</button></div>
    <div className="mapSplit"><section className="panel mapPanel"><div className="mapTitle"><div><h2>{isDonor?'Your donation locations':'Food rescue map'}</h2><p className="muted small">{filtered.length} listings · {points.filter(coordinatesOk).length} mapped</p></div><div className="mapLegend"><span><i className="mapDot green"/>Available</span><span><i className="mapDot orange"/>Urgent</span><span><i className="mapDot blue"/>Claimed</span><span><i className="mapDot closed"/>Closed</span><span><i className="mapDot base"/>Your base</span></div></div>
    <GeoMap base={profile} radius={isDonor?0:profile.collection_radius} points={points} selected={active?.donation_id} onSelect={setSelected}/>
    <p className="small muted">Locations are donor-declared. The circle shows your registered collection radius, not driving distance. Only use synthetic pickup addresses for the demo.</p></section>
    <aside className="panel mapList"><h3>{isDonor?'Your listings':'Nearby listings'}</h3><p className="small muted">Select a listing or map pin to inspect it.</p><div className="mapListScroll">{filtered.length?filtered.map(d=><button className={'mapListing '+(active?.donation_id===d.donation_id?'chosen':'')} key={d.donation_id} onClick={()=>setSelected(d.donation_id)}><div><strong>{d.food_name}</strong><small>{d.city} · {d.servings} servings{!isDonor?' · '+km(distanceKm(d,profile)):''}</small><small>{visualStatus(d,now)==='AVAILABLE'?deadlineText(d.pickup_deadline,now):visualStatus(d,now).toLowerCase()}</small></div><span>›</span></button>):<p className="muted">No listings match your filters.</p>}</div></aside></div>
    {active&&<div className="mapDetail"><h2>Selected donation</h2>{renderCard(active)}</div>}
  </section>;
}

export function PlannerWorkspace({profile,personal,now,onRefresh,navigate}){
  const pending=personal.filter(d=>d.status==='CLAIMED').sort((a,b)=>new Date(a.pickup_deadline)-new Date(b.pickup_deadline));
  const valid=pending.filter(d=>coordinatesOk(d)&&new Date(d.pickup_deadline).getTime()>now);
  const [selected,setSelected]=useState(()=>valid.slice(0,MAX_STOPS).map(d=>d.donation_id)),[capacity,setCapacity]=useState(''),[speed,setSpeed]=useState('25'),[service,setService]=useState('5'),[plan,setPlan]=useState(null),[error,setError]=useState(''),[focus,setFocus]=useState(null);
  const selectedRows=pending.filter(d=>selected.includes(d.donation_id));
  function changeSelection(id){setSelected(s=>s.includes(id)?s.filter(x=>x!==id):s.length<MAX_STOPS?[...s,id]:s);setPlan(null);setError('')}
  function changeParameter(setter,value){setter(value);setPlan(null);setError('')}
  const signature=pending.map(d=>[d.donation_id,d.status,d.pickup_deadline,d.latitude,d.longitude,d.servings].join(':')).join('|');
  useEffect(()=>{setPlan(null)},[signature]);
  function calculate(e){e.preventDefault();setError('');try{setPlan(planPickups({base:profile,donations:selectedRows,capacity:Number(capacity),speed:Number(speed),service:Number(service),now:Date.now(),availableUntil:profile.available_until}));}catch(e){setPlan(null);setError(e.message)}}
  const route=plan?.stops.map(s=>s.donation)||[];
  return <section className="plannerWorkspace"><div className="plannerIntro"><h2>Build your collection plan</h2><p className="muted">Prioritise the most servings that can be picked up before their deadlines within your remaining load capacity. Only claimed donations are included; planning never changes a claim or status.</p></div>
    {!pending.length?<div className="empty"><strong>No claimed pickups awaiting collection</strong><p>Claim food from the map to build a route.</p><button className="primary" onClick={()=>navigate('map')}>Explore food map →</button></div>:<>
    <div className="mapSplit"><section className="panel plannerControls"><h3>Trip settings</h3><form onSubmit={calculate}><div className="plannerInputs"><label className="field"><span>Remaining vehicle capacity (servings)</span><input type="number" required min="1" step="1" value={capacity} onChange={e=>changeParameter(setCapacity,e.target.value)} placeholder="e.g. 200"/></label><label className="field"><span>Assumed average speed (km/h)</span><input type="number" required min="5" max="80" step="1" value={speed} onChange={e=>changeParameter(setSpeed,e.target.value)}/></label><label className="field"><span>Handoff time per stop (min)</span><input type="number" min="0" max="30" required step="1" value={service} onChange={e=>changeParameter(setService,e.target.value)}/></label></div>
    <p className="hint">Starts at your registered NGO location now. Enter remaining capacity after any food already collected. Timing uses straight-line distance and assumed speed, not traffic or road travel.</p>
    <div className="plannerSelectHead"><h3>Claimed pickups</h3><button type="button" className="secondary" onClick={()=>{setSelected(valid.slice(0,MAX_STOPS).map(d=>d.donation_id));setPlan(null)}}>Select next {MAX_STOPS}</button></div><p className="small muted">{selectedRows.length} / {MAX_STOPS} selected · {pending.length} claimed</p>
    <div className="plannerChoices">{pending.map(d=><label key={d.donation_id} className="plannerChoice"><input type="checkbox" checked={selected.includes(d.donation_id)} disabled={!selected.includes(d.donation_id)&&selectedRows.length>=MAX_STOPS} onChange={()=>changeSelection(d.donation_id)}/><div><strong>{d.food_name}</strong><small>{d.servings} servings · {d.city} · {deadlineText(d.pickup_deadline,now)}</small></div></label>)}</div>
    {error&&<div className="alert error" role="alert">{error}</div>}<div className="plannerActions"><button type="button" className="secondary" onClick={onRefresh}>Refresh</button><button className="primary" disabled={!selectedRows.length}>Calculate pickup plan →</button></div></form></section>
    <section className="panel mapPanel"><div className="mapTitle"><div><h3>Collection area</h3><p className="small muted">{plan?'Numbered stops · suggested order':'Select pickups and calculate a suggested sequence'}</p></div></div><GeoMap base={profile} points={pointsAt(selectedRows,now)} route={route} selected={focus} onSelect={setFocus}/><p className="small muted">Dashed lines represent straight-line legs, not road directions. Check actual travel conditions before dispatch.</p></section></div>
    {plan&&<section className="panel planResults"><div className="mapTitle"><div><h2>Suggested pickup sequence</h2><p className="small muted">Calculated at {time(plan.startedAt)} · recalculate before leaving</p></div><span className="planTag">Capacity + deadline aware</span></div>
      <div className="plannerStats"><div><small>Servings planned</small><strong>{plan.servings}</strong></div><div><small>Stops</small><strong>{plan.stops.length}</strong></div><div><small>Approx. straight-line travel</small><strong>{km(plan.distance)}</strong></div><div><small>Estimated collection time</small><strong>{mins(plan.durationMinutes)}</strong></div></div>
      {!plan.stops.length?<p className="alert error">No feasible collection sequence under the selected assumptions. Adjust capacity or check upcoming deadlines.</p>:<ol className="planStops">{plan.stops.map((s,i)=><li key={s.donation.donation_id}><button className="planStop" onClick={()=>setFocus(s.donation.donation_id)}><span className="stopNumber">{i+1}</span><div><strong>{s.donation.food_name}</strong><small>{s.donation.servings} servings · {km(s.legKm)} from previous stop</small></div><div className="stopTime"><strong>{time(s.arrival)}</strong><small>Finish {time(s.finish)}</small></div><span className={s.slackMinutes<15?'risk slack':'slack'}>{s.slackMinutes} min buffer</span></button></li>)}</ol>}
      {plan.stops.length>0&&<p className="small muted">Additional straight-line return to NGO base: {km(plan.returnKm)} (not included in the collection time). Arrange actual transport and safe storage separately.</p>}
      {plan.excluded.length>0&&<div className="excludedStops"><h3>Not included · {plan.excluded.length}</h3>{plan.excluded.map(({donation,reason})=><div key={donation.donation_id}><strong>{donation.food_name}</strong><span>{reason}</span></div>)}</div>}
      <button className="secondary" onClick={()=>navigate('pickups')}>Manage collection status →</button></section>}
    </>}
  </section>;
}
