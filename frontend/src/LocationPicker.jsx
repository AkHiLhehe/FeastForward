import React,{useEffect,useRef,useState} from 'react';
import GeoMap from './GeoMap.jsx';
import {coordinateValid as valid,locationValid,normaliseResults,resultToLocation,searchUrl} from './addressSearch.js';
import './location.css';
import './address-first.css';
export {locationValid};

const key=import.meta.env.VITE_GEOAPIFY_KEY||'';
const url=import.meta.env.VITE_GEOCODER_URL||'';
const provider=key?'geoapify':'nominatim';
const cache=new Map();
let lastSearch=0,pending=false;
export default function LocationPicker({value,onChange,base,cityLabel='City'}){
 const [results,setResults]=useState([]),[status,setStatus]=useState(''),[busy,setBusy]=useState(false),[showCoords,setShowCoords]=useState(false);
 const [query,setQuery]=useState(value.address||''),[dirty,setDirty]=useState(false);
 const current=useRef(value),mounted=useRef(true),controllerRef=useRef(null);current.current=value;
 useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;controllerRef.current?.abort()}},[]);
 // The parent can change the address (e.g. edit profile or AI draft).
 useEffect(()=>{if(!dirty)setQuery(value.address||'')},[value.address,dirty]);
 const change=changes=>onChange({...current.current,...changes});
 function editQuery(text){setDirty(true);setQuery(text);change({address:text.slice(0,300),latitude:'',longitude:''});setResults([]);setStatus('')}
 function select(r){setDirty(false);setQuery(r.address.slice(0,300));change(resultToLocation(r));setResults([]);setStatus(r.city?'Address selected. Confirm the highlighted pin before saving.':'Address selected. Enter the correct city below before saving.')}
 async function search(){
  const q=query.trim();
  if(q.length<3){setStatus('Enter a public venue or street address, including the city.');return}
  if(!key&&!url){setStatus('Address search provider not configured. Use GPS or the map for now.');return}
  if(pending||Date.now()-lastSearch<1100){setStatus('Please wait a moment before searching again.');return}
  const stored=cache.get(q);
  if(stored){setResults(stored);setStatus(stored.length?'Choose an address from the list or the matching numbered map pin.':'No results. Try a more specific address.');return}
  setBusy(true);setResults([]);setStatus('Searching addresses…');lastSearch=Date.now();pending=true;
  const controller=new AbortController();controllerRef.current=controller;
  const timer=setTimeout(()=>controller.abort(),12000);
  try{
   const r=await fetch(searchUrl({provider,url,key,query:q}),{signal:controller.signal,referrerPolicy:'strict-origin-when-cross-origin'});
   if(!r.ok)throw new Error('Search unavailable');
   const items=normaliseResults(await r.json(),provider);
   if(cache.size>=128)cache.delete(cache.keys().next().value);
   cache.set(q,items);
   if(mounted.current){setResults(items);setStatus(items.length?'Choose an address from the list or the matching numbered map pin.':'No results. Try a nearby public landmark or choose a map pin.')}
  }catch{if(mounted.current)setStatus('Address search is unavailable. Check the provider or choose GPS / map pin.')}
  finally{clearTimeout(timer);pending=false;controllerRef.current=null;if(mounted.current)setBusy(false)}
 }
 function setManualPin(p,description){
  setDirty(false);setResults([]);change({...p,address:query.trim().slice(0,300)});
  setStatus(description+' Verify the address and city before saving.');
 }
 function gps(){
  if(!navigator.geolocation){setStatus('GPS is not supported. Search an address or choose a map pin.');return}
  setBusy(true);setResults([]);setStatus('Waiting for your device location…');
  navigator.geolocation.getCurrentPosition(p=>{
   if(!mounted.current)return;
   setManualPin({latitude:p.coords.latitude.toFixed(6),longitude:p.coords.longitude.toFixed(6)},'GPS pin found (approx. '+Math.round(p.coords.accuracy)+' m accuracy).');setBusy(false)
  },e=>{if(mounted.current){setStatus(e.code===1?'Location permission denied. Search an address or use the map.':'Could not get GPS. Try address search or the map.');setBusy(false)}},{enableHighAccuracy:true,timeout:10000,maximumAge:0})
 }
 const selected=valid(value);
 return <section className="locationPicker addressFirst">
   <div className="addressHeading"><div><h3>Find your location</h3><p className="muted small">Search an address, then confirm its position on the map.</p></div>{selected&&<span className="addressConfirmed">✓ Pin selected</span>}</div>
   <label className="field addressQuery"><span>Public pickup address or venue</span><div className="addressSearchLine"><input value={query} onChange={e=>editQuery(e.target.value)} onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();if(!busy)search()}}} disabled={busy} maxLength={300} placeholder="e.g. Chennai Central, Chennai, Tamil Nadu"/><button type="button" className="primary" disabled={busy||query.trim().length<3} onClick={search}>{busy?'Searching…':'Search address'}</button></div></label>
   <p className="addressPrivacy">Public venue only. Search sends your entered address to the configured map provider. Saved addresses are visible to other participants.</p>
   {status&&<p className="locationStatus" role="status">{status}</p>}
   <div className={'addressMapLayout'+(results.length?' withResults':'')}>
   {results.length>0&&<ul className="locationResults addressResultList" aria-label="Matching addresses">{results.map((r,i)=><li key={r.id}><button type="button" disabled={busy} onClick={()=>select(r)}><span className="addressResultIndex">{i+1}</span><span>{r.address}</span></button></li>)}</ul>}
   <GeoMap base={base} picked={selected?value:null} onPick={busy?undefined:p=>setManualPin(p,'Map pin selected.')} searchResults={results} onSearchSelect={busy?undefined:select} pickerMode/>
   </div>
   <div className="locationActions addressAlternatives"><button type="button" className="secondary" disabled={busy} onClick={gps}>◎ Use my GPS location</button><button type="button" className="secondary" disabled={busy} onClick={()=>setShowCoords(v=>!v)}>{showCoords?'Hide coordinates':'Manual coordinates'}</button><span className="hint">Or tap the map to place a pin.</span></div>
   <label className="field"><span>{cityLabel} (confirm)</span><input value={value.city||''} onChange={e=>change({city:e.target.value})} disabled={busy} required minLength={2} maxLength={100} placeholder="City or town"/></label>
   <div className="locationSummary"><span>{selected?'✓ Selected coordinates: '+Number(value.latitude).toFixed(5)+', '+Number(value.longitude).toFixed(5):'Choose an address result, GPS or a map pin before saving.'}</span></div>
   {showCoords&&<div className="formTwo"><label className="field"><span>Latitude</span><input type="number" min="-90" max="90" step="any" value={value.latitude??''} onChange={e=>{setResults([]);change({latitude:e.target.value})}}/></label><label className="field"><span>Longitude</span><input type="number" min="-180" max="180" step="any" value={value.longitude??''} onChange={e=>{setResults([]);change({longitude:e.target.value})}}/></label></div>}
   <p className="hint">Map data: <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>{key&&<> · Address lookup: <a href="https://www.geoapify.com/" target="_blank" rel="noreferrer">Geoapify</a></>}{!key&&url&&<> · Address lookup: configured Nominatim-compatible provider</>}</p>
 </section>
}
