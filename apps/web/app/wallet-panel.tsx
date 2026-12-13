"use client";
import {useEffect,useState} from "react";
type Wallet={granted_seconds:number;available_seconds:number;reserved_seconds:number;consumed_seconds:number};
type Payment={id:string;amount_kobo:number;status:string;created_at:string};
export default function WalletPanel({accessToken}:{accessToken:string}){
 const [wallet,setWallet]=useState<Wallet|null>(null);
 const [history,setHistory]=useState<Payment[]>([]);
 const [notice,setNotice]=useState("");
 const [refresh,setRefresh]=useState(0);
 const [email,setEmail]=useState("");
 const [busy,setBusy]=useState(false);
 const [paymentNotice,setPaymentNotice]=useState("");
 const base=(process.env.NEXT_PUBLIC_API_URL||"")+"/api/payments/";
 async function paymentAction(path:string,body?:object){
  if(busy)return;setBusy(true);setPaymentNotice("");
  try{const r=await fetch(base+path,{method:"POST",headers:{Authorization:"Bearer "+accessToken,"Content-Type":"application/json"},body:body?JSON.stringify(body):undefined});if(!r.ok)throw Error(r.status===503?"Payments are not enabled yet.":"Payment could not be confirmed. Check history before retrying.");const data=await r.json();if(path==="checkout"){const url=new URL(data.authorization_url);if(url.origin!=="https://checkout.paystack.com")throw Error("Invalid checkout destination");window.location.assign(url.href);}else{setPaymentNotice("Payment verified.");setRefresh(v=>v+1);}}catch(e){setPaymentNotice(e instanceof Error?e.message:"Payment unavailable.");}finally{setBusy(false);}
 }
 useEffect(()=>{
  const c=new AbortController();
  setWallet(null);setHistory([]);setNotice("Loading wallet...");
  const base=(process.env.NEXT_PUBLIC_API_URL||"")+"/api/payments/";
  const get=async(path:string)=>{const r=await fetch(base+path,{headers:{Authorization:"Bearer "+accessToken},cache:"no-store",signal:c.signal});if(!r.ok)throw Error();return r.json();};
  Promise.all([get("wallet"),get("history")]).then(([w,h])=>{if(!c.signal.aborted){setWallet(w);setHistory(h);setNotice("");}}).catch(()=>{if(!c.signal.aborted)setNotice("Wallet unavailable. Please retry.");});
  return ()=>c.abort();
 },[accessToken,refresh]);
 return <section className="section"><h2>Generation wallet</h2>
 <button onClick={()=>setRefresh(v=>v+1)}>Refresh wallet</button>
 <label>Payment email<input type="email" value={email} maxLength={254} onChange={e=>setEmail(e.target.value)}/></label>
 <button disabled={busy||!email.includes("@")} onClick={()=>paymentAction("checkout",{email})}>Open secure checkout</button>
 <p>Review the price on Paystack before paying. Return here and verify your pending payment.</p><p role="status">{paymentNotice}</p><p role="status">{notice}</p>
 {wallet&&<><h3>{Number(wallet.available_seconds).toLocaleString()} seconds available</h3>
 <p>Allocated: {Number(wallet.granted_seconds).toLocaleString()} seconds</p>
 <p>Reserved: {Number(wallet.reserved_seconds).toLocaleString()} seconds</p>
 <p>Consumed: {Number(wallet.consumed_seconds).toLocaleString()} seconds</p>
 <h3>Recent payments</h3>{history.length===0?<p>No payment records.</p>:<ul>{history.map(p=><li key={p.id}>{new Intl.NumberFormat("en-NG",{style:"currency",currency:"NGN"}).format(Number(p.amount_kobo)/100)} — {p.status} — {new Date(p.created_at).toLocaleDateString()} {p.status==="pending"&&<button disabled={busy} onClick={()=>paymentAction(p.id+"/verify")}>Verify payment</button>}</li>)}</ul>}</>}
 <p>Generation seconds are not a withdrawable cash balance.</p></section>;
}
