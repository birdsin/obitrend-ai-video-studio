"use client";
import {useEffect,useState} from "react";
type Usage={submitted_jobs:number;completed_jobs:number;failed_jobs:number;cancelled_jobs:number;active_jobs:number;requested_shots:number;recorded_completed_shots:number;render_elapsed_ms:number;render_attempts:number;estimated_compute_cost_ngn:string|null};
const fields:[Exclude<keyof Usage,"estimated_compute_cost_ngn">,string][]=[["submitted_jobs","Submitted generations"],["completed_jobs","Completed movies"],["failed_jobs","Failed generations"],["cancelled_jobs","Cancelled generations"],["active_jobs","Active generations"],["requested_shots","Requested shots"],["recorded_completed_shots","Recorded completed shots"],["render_attempts","Rendering attempts"]];
export default function UsagePanel({projectId,accessToken}:{projectId:string;accessToken:string}){
 const [usage,setUsage]=useState<Usage|null>(null);
 const [error,setError]=useState("");
 const [refresh,setRefresh]=useState(0);
 useEffect(()=>{
  const controller=new AbortController();
  setUsage(null);setError("");
  fetch((process.env.NEXT_PUBLIC_API_URL||"")+"/api/projects/"+encodeURIComponent(projectId)+"/usage",{headers:{Authorization:"Bearer "+accessToken},cache:"no-store",signal:controller.signal})
   .then(r=>{if(!r.ok)throw Error();return r.json();})
   .then(data=>{if(!controller.signal.aborted)setUsage(data);})
   .catch(()=>{if(!controller.signal.aborted)setError("Unable to load usage. Please retry.");});
  return ()=>controller.abort();
 },[projectId,accessToken,refresh]);
 return <section className="section"><h2>Production usage</h2>
 <button onClick={()=>setRefresh(v=>v+1)}>Refresh usage</button>
 <p role="status">{error||(!usage?"Loading usage…":"")}</p>
 {usage&&<div style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(130px,1fr))",gap:12}}>{fields.map(([key,label])=><div key={key} style={{border:"1px solid #66552f",borderRadius:12,padding:12}}><div>{label}</div><strong style={{fontSize:24}}>{usage[key].toLocaleString()}</strong></div>)}</div>}
 {usage&&<p>Recorded rendering time: {(Number(usage.render_elapsed_ms)/3600000).toFixed(3)} hours</p>}
 {usage&&<div><strong>Estimated computing cost: </strong>{usage.estimated_compute_cost_ngn==null?"Rate not configured":new Intl.NumberFormat("en-NG",{style:"currency",currency:"NGN"}).format(Number(usage.estimated_compute_cost_ngn))}</div>}
 <p>Estimate excludes storage, network, audio and other operating expenses. No customer charge is applied.</p>
 <p>Elapsed renderer time includes model loading and retries. This is not a bill or a measurement of GPU utilization.</p></section>;
}
