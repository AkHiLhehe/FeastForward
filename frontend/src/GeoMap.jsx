import React,{useEffect,useRef,useState} from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import {coordinatesOk} from './pickupPlanner.js';

const coords=p=>[Number(p.latitude),Number(p.longitude)];
const TILE=import.meta.env.VITE_MAP_TILE_URL||'https://tile.openstreetmap.org/{z}/{x}/{y}.png';
const ATTR=import.meta.env.VITE_MAP_ATTRIBUTION||'&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>';
export default function GeoMap({base,points=[],selected,onSelect,route=[],radius,onPick,picked,searchResults=[],onSearchSelect,pickerMode=false}){
  const el=useRef(null), map=useRef(null), layers=useRef(null), markerMap=useRef(new Map()), callbacks=useRef({onSelect,onPick,onSearchSelect}),[tileError,setTileError]=useState(false);
  callbacks.current={onSelect,onPick,onSearchSelect};
  useEffect(()=>{
    const center=coordinatesOk(base)?coords(base):[20.5937,78.9629];
    const m=L.map(el.current,{scrollWheelZoom:false,zoomControl:true,maxZoom:19,zoomAnimation:false,fadeAnimation:false,markerZoomAnimation:false}).setView(center,coordinatesOk(base)?12:5);
    map.current=m;
    const tiles=L.tileLayer(TILE,{attribution:ATTR,maxZoom:19,referrerPolicy:'strict-origin-when-cross-origin'}).addTo(m);
    tiles.on('tileerror',()=>setTileError(true));tiles.on('tileload',()=>setTileError(false));
    layers.current=L.layerGroup().addTo(m);
    m.on('click',e=>callbacks.current.onPick?.({latitude:e.latlng.lat.toFixed(6),longitude:e.latlng.lng.toFixed(6)}));
    const observer=new ResizeObserver(()=>map.current===m&&m.invalidateSize({pan:false,animate:false}));observer.observe(el.current);
    return()=>{observer.disconnect();m.stop();m.remove();map.current=null;layers.current=null};
  },[]);
  useEffect(()=>{
    if(!map.current||!layers.current)return;
    const group=layers.current;group.clearLayers();markerMap.current.clear();
    const bounds=[];
    if(!pickerMode&&coordinatesOk(base)){
      const pos=coords(base);bounds.push(pos);
      L.circleMarker(pos,{radius:10,color:'#fff',weight:3,fillColor:'#13243e',fillOpacity:1}).addTo(group).bindTooltip('Organisation location');
      if(Number(radius)>0)L.circle(pos,{radius:Number(radius)*1000,color:'#7599c8',weight:1,dashArray:'5 6',fillOpacity:.06}).addTo(group);
    }
    for(const p of points){
      if(!coordinatesOk(p))continue;
      const pos=coords(p);bounds.push(pos);
      const index=route.findIndex(d=>d.donation_id===p.donation_id);
      const color=p.status==='CLAIMED'?'#7459b0':p.status!=='AVAILABLE'?'#6c7770':p.urgent?'#cb782f':'#2e669a';
      const content=document.createElement('span');content.textContent=index>=0?String(index+1):'●';
      const marker=L.marker(pos,{icon:L.divIcon({className:'ff-map-pin',html:content,iconSize:[30,30],iconAnchor:[15,15]}),title:p.food_name,keyboard:true}).addTo(group);
      marker.getElement()?.style.setProperty('--pin-color',color);
      const tip=document.createElement('span');tip.textContent=p.food_name+' · '+p.servings+' servings';marker.bindTooltip(tip,{direction:'top',offset:[0,-15]});
      marker.on('click',()=>callbacks.current.onSelect?.(p.donation_id));markerMap.current.set(p.donation_id,marker);
    }
    if(route.length&&coordinatesOk(base))L.polyline([coords(base),...route.filter(coordinatesOk).map(coords)],{color:'#2e669a',weight:3,dashArray:'8 7',opacity:.85}).addTo(group);
    // Address results are independent of donation markers.
    searchResults.forEach((r,index)=>{
      if(!coordinatesOk(r))return;
      const pos=coords(r);bounds.push(pos);
      const content=document.createElement('span');content.textContent=String(index+1);
      const marker=L.marker(pos,{icon:L.divIcon({className:'ff-address-pin',html:content,iconSize:[32,32],iconAnchor:[16,16]}),title:r.address,keyboard:true,bubblingMouseEvents:false}).addTo(group);
      const tip=document.createElement('span');tip.textContent=r.address;marker.bindTooltip(tip,{direction:'top',offset:[0,-14]});
      marker.on('click',()=>callbacks.current.onSearchSelect?.(r));
    });
    if(coordinatesOk(picked)){const pos=coords(picked);bounds.push(pos);L.circleMarker(pos,{radius:11,color:'#fff',weight:3,fillColor:'#e5a32b',fillOpacity:1}).addTo(group).bindTooltip('Selected pickup');}
    // Fit only when the set of coordinates changes; selection is handled separately.
    if(bounds.length>1)map.current.fitBounds(bounds,{padding:[35,35],maxZoom:14,animate:false});
    else if(bounds.length===1)map.current.setView(bounds[0],pickerMode?16:13,{animate:false});
  },[base?.latitude,base?.longitude,radius,points.map(p=>p.donation_id+':'+p.latitude+':'+p.longitude+':'+p.status+':'+p.urgent).join('|'),route.map(d=>d.donation_id).join('|'),picked?.latitude,picked?.longitude,pickerMode,searchResults.map(r=>r.id+':'+r.latitude+':'+r.longitude).join('|')]);
  useEffect(()=>{
    const marker=markerMap.current.get(selected);if(marker&&map.current){map.current.panTo(marker.getLatLng(),{animate:false});marker.openTooltip();}
  },[selected]);
  return <div className="geoMapWrap"><div ref={el} className="geoMap" aria-label="Interactive donation map"/>{tileError&&<div className="mapNotice" role="status">Map imagery unavailable. Location markers and pickup list remain usable.</div>}<div className="mapFoot"><span>Drag to explore · use +/− to zoom</span><a href="https://www.openstreetmap.org/fixthemap" target="_blank" rel="noreferrer">Report a map issue</a></div></div>;
}
