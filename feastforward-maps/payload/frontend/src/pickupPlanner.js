// Exact subset DP for up to 10 selected claimed pickups. A fixed speed and
// straight-line distances are a planning heuristic, NOT road navigation.
import {distanceKm} from './workflow.js';

export const MAX_STOPS=10;
export const coordinatesOk=p=>p?.latitude!=null&&p?.longitude!=null&&p.latitude!==''&&p.longitude!==''&&Number.isFinite(Number(p.latitude))&&Number.isFinite(Number(p.longitude))&&Math.abs(Number(p.latitude))<=90&&Math.abs(Number(p.longitude))<=180;
const minutes=(km,speed)=>km/speed*60;
const limitFor=d=>new Date(d.pickup_deadline).getTime();

export function planPickups({base,donations,capacity,speed=25,service=5,now=Date.now(),availableUntil=null}){
  if(!coordinatesOk(base))throw Error('Set valid organisation coordinates first.');
  if(!Number.isFinite(capacity)||capacity<1||!Number.isInteger(capacity))throw Error('Enter remaining vehicle capacity in servings.');
  if(!Number.isFinite(speed)||speed<5||speed>80||!Number.isFinite(service)||service<0||service>30)throw Error('Check speed and handoff time.');
  if(donations.length>MAX_STOPS)throw Error('Select at most '+MAX_STOPS+' claimed pickups.');
  const cutoff=availableUntil?new Date(availableUntil).getTime():Infinity;
  if(Number.isNaN(cutoff))throw Error("Invalid NGO availability window.");
  const excluded=[];
  const seen=new Set();
  const rows=donations.filter(d=>{
    if(seen.has(d.donation_id))return false;
    seen.add(d.donation_id);
    const reason=d.status!=='CLAIMED'?'Not awaiting collection':!coordinatesOk(d)?'Missing valid coordinates':!Number.isFinite(limitFor(d))||limitFor(d)<=now?'Deadline already passed or invalid':!Number.isInteger(d.servings)||d.servings<1?'Invalid servings':d.servings>capacity?'Exceeds remaining load capacity':null;
    if(reason)excluded.push({donation:d,reason});
    return !reason;
  });
  const n=rows.length, full=1<<n, totals=Array(full).fill(0), count=Array(full).fill(0), dp=Array.from({length:full},()=>Array(n).fill(null));
  for(let m=1;m<full;m++){const bit=m&-m, i=Math.log2(bit);totals[m]=totals[m^bit]+rows[i].servings;count[m]=count[m^bit]+1;}
  function extend(previous,mask,i){
    const d=rows[i], distance=distanceKm(previous?rows[previous.last]:base,d);
    const arrival=(previous?.finish??now)+minutes(distance,speed)*60000;
    const finish=arrival+service*60000;
    if(finish>limitFor(d)||finish>cutoff)return;
    const next=mask|(1<<i), candidate={last:i,finish,arrival,km:(previous?.km??0)+distance,prev:previous,mask:next,distance};
    if(totals[next]>capacity)return;
    if(!dp[next][i]||candidate.finish<dp[next][i].finish)dp[next][i]=candidate;
  }
  for(let i=0;i<n;i++)extend(null,0,i);
  let best=null;
  function better(c,b){
    if(!b)return true;
    return totals[c.mask]>totals[b.mask] ||
      (totals[c.mask]===totals[b.mask]&& (count[c.mask]>count[b.mask] ||
      (count[c.mask]===count[b.mask]&&c.finish<b.finish)));
  }
  for(let m=1;m<full;m++)for(let i=0;i<n;i++){
    const cur=dp[m][i]; if(!cur)continue;
    if(better(cur,best))best=cur;
    for(let j=0;j<n;j++)if(!(m&(1<<j)))extend(cur,m,j);
  }
  const stops=[];
  for(let p=best;p;p=p.prev)stops.unshift({donation:rows[p.last],arrival:p.arrival,finish:p.finish,legKm:p.distance,slackMinutes:Math.floor((limitFor(rows[p.last])-p.finish)/60000)});
  rows.forEach((d,i)=>{if(!best||!(best.mask&(1<<i)))excluded.push({donation:d,reason:'Not selected in this capacity/deadline-feasible plan'});});
  return {stops,excluded,servings:best?totals[best.mask]:0,distance:best?.km??0,durationMinutes:best?(best.finish-now)/60000:0,returnKm:best?distanceKm(rows[best.last],base):0,startedAt:now};
}
