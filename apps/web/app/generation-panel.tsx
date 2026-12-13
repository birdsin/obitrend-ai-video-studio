"use client";
import {useEffect,useState} from "react";
type Job={id:string;status:string;total_shots:number;completed_shots?:number;cancel_requested?:boolean};
export default function GenerationPanel({projectId,accessToken}:{projectId:string;accessToken:string}){
 const [job,setJob]=useState<Job|null>(null);
 const [busy,setBusy]=useState(false);
 const [notice,setNotice]=useState("");
 const base=(process.env.NEXT_PUBLIC_API_URL||"")+"/api/projects/"+projectId+"/jobs";
 const active=job?.status==="queued"||job?.status==="running";
 const id=job?.id;
 useEffect(()=>{
  if(!id||!active)return;
  const controller=new AbortController();
  async function poll(){
   try{const r=await fetch(base+"/"+id,{headers:{Authorization:"Bearer "+accessToken},signal:controller.signal});
   if(!r.ok)throw Error();const data=await r.json();if(!controller.signal.aborted)setJob(data);}
   catch{if(!controller.signal.aborted)setNotice("Progress unavailable; retrying.");}
  }
  const timer=setInterval(poll,3000);void poll();
  return ()=>{controller.abort();clearInterval(timer);};
 },[id,active,base,accessToken]);
 async function submit(cancel=false){
  setBusy(true);setNotice("");
  try{
   const r=await fetch(base+(cancel?"/"+id+"/cancel":""),{method:"POST",headers:{Authorization:"Bearer "+accessToken}});
   if(!r.ok){const data=await r.json();throw Error(typeof data.detail==="string"?data.detail:"Request failed");}
   const data=await r.json();setJob(old=>cancel&&old?{...old,...data}:data);
  }catch(e){setNotice(e instanceof Error?e.message:"Request failed");}finally{setBusy(false);}
 }
 return <section className="composer"><h2>Movie generation</h2>
 <p>Generation uses the last saved screenplay. Save changes before starting.</p>
 <button disabled={busy||active} onClick={()=>submit()}>Generate Movie</button>
 {job&&<><p>Status: {job.status} · {job.completed_shots||0}/{job.total_shots} shots</p><progress max={job.total_shots} value={job.completed_shots||0}/>
 {active&&<button disabled={busy||job.cancel_requested} onClick={()=>submit(true)}>Cancel generation</button>}</>}
 <p role="status">{notice}</p></section>;
}
