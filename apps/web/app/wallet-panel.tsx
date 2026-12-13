"use client";
import {useEffect,useState} from "react";
type Wallet={granted_seconds:number;available_seconds:number;reserved_seconds:number;consumed_seconds:number};
type Payment={id:string;amount_kobo:number;status:string;created_at:string};
export default function WalletPanel({accessToken}:{accessToken:string}){
 const [wallet,setWallet]=useState<Wallet|null>(null);
 const [history,setHistory]=useState<Payment[]>([]);
 const [notice,setNotice]=useState("");
 const [refresh,setRefresh]=useState(0);
 useEffect(()=>{
  const c=new AbortController();
  setWallet(null);setHistory([]);setNotice("Loading wallet...");
  const base=(process.env.NEXT_PUBLIC_API_URL||"")+"/api/payments/";
  const get=async(path:string)=>{const r=await fetch(base+path,{headers:{Authorization:"Bearer "+accessToken},cache:"no-store",signal:c.signal});if(!r.ok)throw Error();return r.json();};
  Promise.all([get("wallet"),get("history")]).then(([w,h])=>{if(!c.signal.aborted){setWallet(w);setHistory(h);setNotice("");}}).catch(()=>{if(!c.signal.aborted)setNotice("Wallet unavailable. Please retry.");});
  return ()=>c.abort();
 },[accessToken,refresh]);
 return <section className="section"><h2>Generation wallet</h2>
 <button onClick={()=>setRefresh(v=>v+1)}>Refresh wallet</button><p role="status">{notice}</p>
 {wallet&&<><h3>{Number(wallet.available_seconds).toLocaleString()} seconds available</h3>
 <p>Allocated: {Number(wallet.granted_seconds).toLocaleString()} seconds</p>
 <p>Reserved: {Number(wallet.reserved_seconds).toLocaleString()} seconds</p>
 <p>Consumed: {Number(wallet.consumed_seconds).toLocaleString()} seconds</p>
 <h3>Recent payments</h3>{history.length===0?<p>No payment records.</p>:<ul>{history.map(p=><li key={p.id}>{new Intl.NumberFormat("en-NG",{style:"currency",currency:"NGN"}).format(Number(p.amount_kobo)/100)} — {p.status} — {new Date(p.created_at).toLocaleDateString()}</li>)}</ul>}</>}
 <p>Generation seconds are not a withdrawable cash balance.</p></section>;
}
