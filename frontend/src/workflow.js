// These calculations assist the interface only. The API remains authoritative.
export const FOOD=['VEGETARIAN','NON_VEGETARIAN','VEGAN','OTHER'];
export const foodLabel=v=>({VEGETARIAN:'Vegetarian',NON_VEGETARIAN:'Non-vegetarian',VEGAN:'Vegan',OTHER:'Other'}[v]||v);
export const label=v=>({NGO:'NGO',DONOR:'Donor'}[v]||String(v||'').toLowerCase().replaceAll('_',' ').replace(/^./,m=>m.toUpperCase()));
export function deadlineText(value,now=Date.now()){
  const minutes=Math.ceil((new Date(value).getTime()-now)/60000);
  if(!Number.isFinite(minutes))return 'Deadline unavailable';
  if(minutes<=0)return 'Deadline passed';
  if(minutes<60)return minutes+'m remaining';
  const hours=Math.floor(minutes/60), remainder=minutes%60;
  return hours+'h'+(remainder?' '+remainder+'m':'')+' remaining';
}
export function visualStatus(d,now=Date.now()){
  return d.status==='AVAILABLE'&&new Date(d.pickup_deadline).getTime()<=now?'EXPIRED':d.status;
}
export function distanceKm(a,b){
  if([a.latitude,a.longitude,b.latitude,b.longitude].some(v=>v==null||!Number.isFinite(Number(v))))return null;
  const r=x=>Number(x)*Math.PI/180;
  const dp=r(b.latitude-a.latitude),dl=r(b.longitude-a.longitude);
  const h=Math.sin(dp/2)**2+Math.cos(r(a.latitude))*Math.cos(r(b.latitude))*Math.sin(dl/2)**2;
  return 6371*2*Math.asin(Math.sqrt(Math.min(1,Math.max(0,h))));
}
export function likelyCompatible(d,p,now=Date.now()){
  const km=distanceKm(d,p);
  return visualStatus(d,now)==='AVAILABLE'&&Number(p.capacity)>=d.servings&&
    (p.accepted_food_types||[]).map(x=>x.toUpperCase()).includes(d.food_type)&&
    km!==null&&km<=Number(p.collection_radius)&&
    (!p.available_until||new Date(p.available_until).getTime()>now);
}
// Local, conservative text extraction. Does not infer times or safety.
// A future Bedrock endpoint can return a draft using the same field names.
export function quickDraft(text){
  const output={};
  const qty=text.match(/\b(\d{1,6})\s*(?:servings?|portions?|meals?|plates?)\b/i);
  if(qty && Number(qty[1])>0)output.servings=qty[1];
  const name=text.match(/\b\d{1,6}\s*(?:servings?|portions?|meals?|plates?)\s+of\s+(.+?)(?=\s+(?:left|from|at|in|prepared|cooked|for pickup|available|ready|needs?|pick(?:ed)?\s+up)\b|[.;\n]|$)/i);
  if(name){
    const cleaned=name[1].trim().replace(/^(?:non[- ]?vegetarian|non[- ]?veg|vegetarian|vegan|veg)\s+/i,'');
    if(cleaned.length>=2)output.food_name=cleaned.slice(0,100);
  }
  if(/\b(?:non[- ]?vegetarian|non[- ]?veg)\b/i.test(text))output.food_type='NON_VEGETARIAN';
  else if(/\bvegan\b/i.test(text))output.food_type='VEGAN';
  else if(/\b(?:vegetarian|veg)\b/i.test(text))output.food_type='VEGETARIAN';
  return output;
}
// Explain which local eligibility criteria are not met.
export function compatibilityReasons(d,p,now=Date.now()){
  const reasons=[],km=distanceKm(d,p);
  if(Number(p.capacity)<Number(d.servings))reasons.push('Requires '+d.servings+' servings capacity; your limit is '+(p.capacity??'not set')+'.');
  if(!(p.accepted_food_types||[]).map(x=>x.toUpperCase()).includes(d.food_type))reasons.push(foodLabel(d.food_type)+' is not an accepted food category.');
  if(km===null||km>Number(p.collection_radius))reasons.push('Pickup is outside your '+(p.collection_radius??'saved')+' km collection radius.');
  if(p.available_until&&new Date(p.available_until).getTime()<=now)reasons.push('Your availability has ended.');
  return reasons;
}
