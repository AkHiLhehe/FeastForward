import React,{useRef,useState} from 'react';
import GeoMap from './GeoMap.jsx';
import './location.css';

const PROVIDER=import.meta.env.VITE_GEOCODER_URL||'https://nominatim.openstreetmap.org/search';
const cache=new Map();
let lastSearch=0, searchPending=false;
const valid=v=>v.latitude!==''&&v.longitude!==''&&v.latitude!=null&&v.longitude!=null&&Number.isFinite(Number(v.latitude))&&Math.abs(Number(v.latitude))<=90&&Number.isFinite(Number(v.longitude))&&Math.abs(Number(v.longitude))<=180;
export function locationValid(v){return valid(v)&&String(v.city||'').trim().length>=2}

export default function LocationPicker({value,onChange,base,cityLabel='City'}){
  const [results,setResults]=useState([]),[status,setStatus]=useState(''),[busy,setBusy]=useState(false),[showMap,setShowMap]=useState(false),[showCoords,setShowCoords]=useState(false);
  const current=useRef(value);current.current=value;
  const change=(changes)=>onChange({...current.current,...changes});
  const reset=(key,newValue)=>{change({[key]:newValue,latitude:'',longitude:''});setResults([]);setStatus('')};
  const select=(result)=>{change({address:String(result.display_name||current.current.address).slice(0,300),city:current.current.city||result.address?.city||result.address?.town||result.address?.village||'',latitude:Number(result.lat).toFixed(6),longitude:Number(result.lon).toFixed(6)});setResults([]);setShowMap(true);setStatus('Location selected. Confirm the pin and city before saving.')};
  async function search(){
    const q=[value.address,value.city].filter(Boolean).join(', ').trim();
    if(q.length<3){setStatus('Enter a public venue or street and city to search.');return;}
    if(cache.has(q)){setResults(cache.get(q));setStatus(cache.get(q).length?'Choose the matching address.':'No matches. Use the map or GPS.');return;}
    if(searchPending||Date.now()-lastSearch<1100){setStatus('Please wait a moment before searching again.');return;}
    setBusy(true);setStatus('Searching public map data…');setResults([]);lastSearch=Date.now();searchPending=true;
    const controller=new AbortController(),timer=setTimeout(()=>controller.abort(),12000);
    try{
      const url=new URL(PROVIDER);url.searchParams.set('q',q);url.searchParams.set('format','jsonv2');url.searchParams.set('addressdetails','1');url.searchParams.set('limit','5');
      const r=await fetch(url,{signal:controller.signal,referrerPolicy:'strict-origin-when-cross-origin'});
      if(!r.ok)throw new Error('Search unavailable');
      const data=await r.json();
      if(!Array.isArray(data))throw new Error('Unexpected response');
      const items=data.filter(p=>p.display_name&&valid({latitude:p.lat,longitude:p.lon})).slice(0,5);
      cache.set(q,items);setResults(items);setStatus(items.length?'Choose the matching address.':'No matches. Try a nearby landmark, GPS or the map.');
    }catch{setStatus('Address search unavailable. Use GPS, the map or manual coordinates.')}
    finally{clearTimeout(timer);searchPending=false;setBusy(false)}
  }
  function gps(){
    if(!navigator.geolocation){setStatus('Location is not supported on this device. Use the map or address search.');return;}
    setBusy(true);setResults([]);setStatus('Waiting for your device location…');
    navigator.geolocation.getCurrentPosition(p=>{
      change({latitude:p.coords.latitude.toFixed(6),longitude:p.coords.longitude.toFixed(6)});
      setShowMap(true);setStatus('Location found (approx. '+Math.round(p.coords.accuracy)+' m accuracy). Verify the city and pin.');setBusy(false);
    },e=>{setStatus(e.code===1?'Location permission denied. You can still search or pick a map pin.':'Could not get your location. Try again or use the map.');setBusy(false)},{enableHighAccuracy:true,timeout:10000,maximumAge:0});
  }
  const pick=p=>{change(p);setStatus('Pin selected. Check the city and public address.');setResults([])};
  return <div className="locationPicker">
    <label className="field"><span>{cityLabel}</span><input value={value.city||''} onChange={e=>reset('city',e.target.value)} disabled={busy} required minLength={2} maxLength={100} placeholder="Coimbatore"/></label>
    <label className="field"><span>Public venue / street address (optional)</span><input value={value.address||''} onChange={e=>reset('address',e.target.value)} disabled={busy} maxLength={300} placeholder="Organisation, public pickup point or street"/></label>
    <p className="hint">Use fictional or public locations for the demo. Search sends the entered venue and city to a map provider; don't enter private addresses. Saved locations are visible to other participants.</p>
    <div className="locationActions"><button type="button" className="secondary" disabled={busy} onClick={search}>Search address</button><button type="button" className="primary" disabled={busy} onClick={gps}>◎ Use my location</button><button type="button" className="secondary" onClick={()=>setShowMap(v=>!v)}>{showMap?'Hide map':'Choose on map'}</button></div>
    {status&&<p className="locationStatus" role="status">{status}</p>}
    {results.length>0&&<ul className="locationResults">{results.map((r,i)=><li key={r.place_id||i}><button type="button" onClick={()=>select(r)}>{r.display_name}</button></li>)}</ul>}
    {showMap&&<GeoMap base={valid(value)?value:base} picked={valid(value)?value:null} onPick={pick}/>}
    <div className="locationSummary"><span>{valid(value)?'✓ Location selected: '+Number(value.latitude).toFixed(5)+', '+Number(value.longitude).toFixed(5):'No location selected yet'}</span><button type="button" className="navLink" onClick={()=>setShowCoords(v=>!v)}>{showCoords?'Hide coordinates':'Enter coordinates manually'}</button></div>
    {showCoords&&<div className="formTwo"><label className="field"><span>Latitude</span><input type="number" min="-90" max="90" step="any" value={value.latitude??''} onChange={e=>change({latitude:e.target.value})}/></label><label className="field"><span>Longitude</span><input type="number" min="-180" max="180" step="any" value={value.longitude??''} onChange={e=>change({longitude:e.target.value})}/></label></div>}
    <p className="hint">Address search: <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap contributors</a>.</p>
  </div>
}
