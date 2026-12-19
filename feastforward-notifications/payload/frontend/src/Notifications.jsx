import React,{useCallback,useEffect,useRef,useState} from 'react';
import './notifications.css';
const icons={published:'＋',match:'◎',claimed:'↗',collected:'✓',distributed:'♥',deadline:'◷'};
const when=value=>new Date(value).toLocaleString([],{dateStyle:'medium',timeStyle:'short'});
export function useNotifications(call,active){
  const [data,setData]=useState({items:[],unread:null,has_more:false}),[loading,setLoading]=useState(false),[error,setError]=useState('');
  const inFlight=useRef(false),alive=useRef(true);
  useEffect(()=>{alive.current=true;return()=>{alive.current=false}},[]);
  const refresh=useCallback(async()=>{
    if(inFlight.current)return;
    inFlight.current=true;setLoading(true);setError('');
    try{const res=await call('/notifications?limit=50');if(alive.current)setData(res)}
    catch(e){if(alive.current)setError(e.message||'Notifications unavailable')}
    finally{inFlight.current=false;if(alive.current)setLoading(false)}
  },[call]);
  useEffect(()=>{refresh();const timer=setInterval(()=>{if(document.visibilityState==='visible')refresh()},60000);return()=>clearInterval(timer)},[refresh]);
  useEffect(()=>{if(active)refresh()},[active,refresh]);
  async function read(id){
    try{await call('/notifications/'+encodeURIComponent(id)+'/read','POST');if(alive.current)setData(old=>({...old,items:old.items.map(n=>n.notification_id===id?{...n,read:true}:n),unread:Math.max(0,(old.unread||0)-(old.items.some(n=>n.notification_id===id&&!n.read)?1:0))}));return true}
    catch(e){setError(e.message||'Unable to mark read');return false}
  }
  return {data,loading,error,refresh,read};
}
export function NotificationBell({state,onClick}){
  return <button className="notificationBell" type="button" onClick={onClick} aria-label={state.data.unread==null?'Notifications':`Notifications, ${state.data.unread} unread`}><span aria-hidden="true">🔔</span><span className="bellText">Notifications</span>{state.data.unread>0&&<b>{state.data.unread}</b>}</button>;
}
export function NotificationCenter({state,navigate,profile}){
  const [onlyUnread,setOnlyUnread]=useState(false),[busy,setBusy]=useState(null);
  const items=state.data.items.filter(n=>!onlyUnread||!n.read);
  async function mark(n,go=false){setBusy(n.notification_id);const ok=n.read||await state.read(n.notification_id);setBusy(null);if(ok&&go){const allowed=profile.role==='DONOR'?['mine']:['available','pickups'];if(allowed.includes(n.action))navigate(n.action)}}
  return <section className="panel notificationsPanel"><div className="notifyHeader"><div><h2>Activity inbox</h2><p className="muted small">Your latest 50 alerts · checks for updates every minute while visible</p></div><div className="notifyControls"><label className="check"><input type="checkbox" checked={onlyUnread} onChange={e=>setOnlyUnread(e.target.checked)}/> Unread only</label><button className="secondary" disabled={state.loading} onClick={state.refresh}>{state.loading?'Refreshing…':'↻ Refresh'}</button></div></div>
    {state.error&&<div className="alert error" role="alert">{state.error}</div>}
    {!items.length?<div className="empty"><strong>{state.loading?'Loading alerts…':state.error?'Unable to load alerts':onlyUnread?'No unread notifications':'No notifications yet'}</strong><p>New matching donations, claims, collections and deadline reminders will appear here.</p></div>:<div className="notificationList">{items.map(n=><article key={n.notification_id} className={'notificationItem '+(!n.read?'unread':'')}><div className={'notificationIcon '+(n.kind==='deadline'?'deadlineIcon':'')}>{icons[n.kind]||'•'}</div><div className="notificationText"><div className="notificationTitle"><h3>{n.title}</h3>{!n.read&&<span className="unreadDot" aria-label="Unread"/>}</div><p>{n.message}</p><small>{when(n.created_at)}</small><div className="notifyActions"><button className="secondary" disabled={busy===n.notification_id} onClick={()=>mark(n,true)}>View listings →</button>{!n.read&&<button className="textButton" disabled={busy===n.notification_id} onClick={()=>mark(n)}>Mark as read</button>}</div></div></article>)}</div>}
    {state.data.has_more&&<p className="muted small">Older alerts are not shown in this demo inbox.</p>}
    <p className="muted small">Alerts are asynchronous and may be delayed. Refresh your donation status before collection.</p>
  </section>;
}
