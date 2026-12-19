import React,{useState} from 'react';
import './pickup-contact.css';

export default function PickupContact({donationId,call}){
 const [opened,setOpened]=useState(false),[data,setData]=useState(null),[busy,setBusy]=useState(false),[error,setError]=useState('');
 async function load(share){
  setBusy(true);setError('');setData(null);
  try{setData(await call('/contacts/'+donationId,share===undefined?'GET':'POST',share===undefined?undefined:{share}))}
  catch(e){setError(e.message||'Could not load contact details.')}
  finally{setBusy(false)}
 }
 if(!opened)return <button type="button" className="secondary wide contactOpen" onClick={()=>{setOpened(true);load()}}>Contact pickup partner →</button>
 return <section className="pickupContact" aria-label="Private pickup contact">
 <div className="contactHeader"><h4>Private pickup contact</h4><button type="button" className="contactTextButton" disabled={busy} onClick={()=>{setOpened(false);setData(null);setError('')}}>Close</button></div>
 {busy&&<p className="muted small" role="status">Loading contact details…</p>}
 {error&&<p role="alert" className="contactError">{error}</p>}
 {data&&<>
    <strong className="contactPartner">{data.peer_name}</strong>
    {data.peer_email?<><p className="muted small">Both partners agreed to share their verified account email.</p><div className="contactEmail">{data.peer_email}</div><a className="primary wide contactMail" href={'mailto:'+encodeURIComponent(data.peer_email).replace('%40','@')}>Send email ↗</a></>:<p className="muted small">{data.sharing?'Waiting for your pickup partner to opt in.':data.peer_sharing?'Your pickup partner has opted in. Share your email to unlock contact details.':'Neither partner has shared an email for this pickup.'}</p>}
    {data.sharing?<><button type="button" className="secondary wide" onClick={()=>load(false)}>Stop sharing my email</button><p className="hint">Sharing expires after 7 days or when distribution is completed. Previously viewed emails cannot be recalled.</p></>:<><p className="hint">Share your verified sign-in email only with this pickup partner if they also agree. Valid during claim/collection, for up to 7 days.</p><button type="button" className="primary wide" onClick={()=>load(true)}>Agree &amp; share my email</button></>}
 </>}
 {!busy&&<button type="button" className="contactTextButton" onClick={()=>load()}>↻ Refresh contact status</button>}
 </section>
}
