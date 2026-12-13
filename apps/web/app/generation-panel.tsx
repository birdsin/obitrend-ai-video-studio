"use client";
import {useEffect,useState} from "react";
type Job={id:string;status:string;total_shots:number;completed_shots?:number;cancel_requested?:boolean};
export default function GenerationPanel({projectId,accessToken}:{projectId:string;accessToken:string}){
 const [job,setJob]=useState<Job|null>(null);
 const [busy,setBusy]=useState(false);
 const [notice,setNotice]=useState("");
 const [movie,setMovie]=useState("");
 useEffect(()=>()=>{if(movie)URL.revokeObjectURL(movie);},[movie]);
 const base=(process.env.NEXT_PUBLIC_API_URL||"")+"/api/projects/"+projectId+"/jobs";
 const active=job?.status==="queued"||job?.status==="running";
 const id=job?.id;
 const [history,setHistory]=useState<Job[]>([]);
 const [loaded,setLoaded]=useState(false);
 useEffect(()=>{
  const controller=new AbortController();
  setLoaded(false);
  fetch(base,{headers:{Authorization:"Bearer "+accessToken},signal:controller.signal})
   .then(r=>{if(!r.ok)throw Error();return r.json();})
   .then((items:Job[])=>{if(controller.signal.aborted)return;setHistory(items);setJob(items.find(j=>j.status==="queued"||j.status==="running")||items[0]||null);setLoaded(true);})
   .catch(()=>{if(!controller.signal.aborted)setNotice("Unable to recover generation history. Reopen project to retry.");});
  return ()=>controller.abort();
 },[base,accessToken]);
 useEffect(()=>{if(job)setHistory(old=>[job,...old.filter(j=>j.id!==job.id)]);},[job]);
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
 async function loadMovie(){
  if(job?.status!=="succeeded")return;
  setBusy(true);setNotice("");
  try{const r=await fetch(base+"/"+job.id+"/download",{headers:{Authorization:"Bearer "+accessToken}});
   if(!r.ok)throw Error("Movie unavailable");
   setMovie(URL.createObjectURL(await r.blob()));
  }catch{setNotice("Unable to load completed movie.");}finally{setBusy(false);}
 }
 async function submit(cancel=false){
  if(!cancel)setMovie("");
  setBusy(true);setNotice("");
  try{
   const r=await fetch(base+(cancel?"/"+id+"/cancel":""),{method:"POST",headers:{Authorization:"Bearer "+accessToken}});
   if(!r.ok){const data=await r.json();throw Error(typeof data.detail==="string"?data.detail:"Request failed");}
   const data=await r.json();setJob(old=>cancel&&old?{...old,...data}:data);
  }catch(e){setNotice(e instanceof Error?e.message:"Request failed");}finally{setBusy(false);}
 }
 return <section className="composer"><h2>Movie generation</h2>
 <p>Generation uses the last saved screenplay. Save changes before starting.</p>
 <button disabled={busy||active||!loaded} onClick={()=>submit()}>Generate Movie</button>
 {history.length>0&&<label>Generation history<select value={job?.id||""} disabled={busy||active} onChange={e=>{setMovie("");setJob(history.find(j=>j.id===e.target.value)||null);}}>{history.map(j=><option key={j.id} value={j.id}>{j.status} · {j.id.slice(0,8)}</option>)}</select></label>}
 {job&&<><p>Status: {job.status} · {job.completed_shots||0}/{job.total_shots} shots</p><progress max={job.total_shots} value={job.completed_shots||0}/>
 {active&&<button disabled={busy||job.cancel_requested} onClick={()=>submit(true)}>Cancel generation</button>}</>}
 {job?.status==="succeeded"&&<button disabled={busy} onClick={loadMovie}>Load completed movie</button>}
 {movie&&job?.status==="succeeded"&&<><video controls playsInline preload="metadata" src={movie} style={{width:"100%"}}/><a href={movie} download="obitrend-movie.mp4">Download MP4</a></>}
 <p role="status">{notice}</p></section>;
}
