// Provider selection is explicit: no automatic public geocoding endpoint.
export const coordinateValid=(v)=>!!v&&v.latitude!==''&&v.longitude!==''&&v.latitude!=null&&v.longitude!=null&&Number.isFinite(Number(v.latitude))&&Math.abs(Number(v.latitude))<=90&&Number.isFinite(Number(v.longitude))&&Math.abs(Number(v.longitude))<=180;
export const locationValid=v=>coordinateValid(v)&&String(v.city||'').trim().length>=2;
export function normaliseResults(data,provider){
 const rows=provider==='geoapify'?data?.results:data;
 if(!Array.isArray(rows))throw new Error('Unexpected geocoder response');
 return rows.map((r,i)=>{
  const a=r.address||r;
  const city=a.city||a.town||a.village||a.municipality||a.hamlet||'';
  return {id:String(r.place_id||i)+'-'+i,address:String(r.formatted||r.display_name||''),city:String(city),
          latitude:r.lat,longitude:r.lon};
 }).filter(r=>r.address&&coordinateValid(r)).slice(0,5).map(r=>({...r,latitude:Number(r.latitude).toFixed(6),longitude:Number(r.longitude).toFixed(6)}));
}
export function resultToLocation(result){
 return {address:result.address.slice(0,300),city:result.city.slice(0,100),
         latitude:result.latitude,longitude:result.longitude};
}
export function searchUrl({provider,url,key,query}){
 if(provider==='geoapify'){
  if(!key)throw new Error('Configure a Geoapify browser API key.');
  const u=new URL('https://api.geoapify.com/v1/geocode/search');
  u.searchParams.set('text',query);u.searchParams.set('format','json');u.searchParams.set('limit','5');u.searchParams.set('apiKey',key);
  return u;
 }
 if(!url)throw new Error('Configure an address search provider.');
 const u=new URL(url);
 if(u.protocol!=='https:')throw new Error('HTTPS geocoder required.');
 u.searchParams.set('q',query);u.searchParams.set('format','jsonv2');u.searchParams.set('addressdetails','1');u.searchParams.set('limit','5');
 return u;
}
