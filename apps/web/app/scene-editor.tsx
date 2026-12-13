"use client";
import {useState} from "react";
type Shot={duration_seconds:number;action:string;dialogue:string;camera:string;reference_ids:string[]};
type Ref={asset_id:string;name:string};
export default function SceneEditor({projectId,title,duration,ratio,references=[]}:{projectId:string;title:string;duration:number;ratio:string;references?:Ref[]}){
 const [shots,setShots]=useState<Shot[]>(()=>Array.from({length:Math.ceil(duration/12)},(_,i)=>({duration_seconds:Math.min(12,duration-i*12),action:"",dialogue:"",camera:"",reference_ids:[]})));
 const [index,setIndex]=useState(0);
 const [scene,setScene]=useState("Scene 001");
 const [notice,setNotice]=useState("");
 const [busy,setBusy]=useState(false);
 const shot=shots[index];
 function edit(patch:Partial<Shot>){setShots(old=>old.map((s,i)=>i===index?{...s,...patch}:s));}
 async function validate(){
  setBusy(true);setNotice("");
  try{
   const r=await fetch((process.env.NEXT_PUBLIC_API_URL||"")+"/api/projects/screenplay/validate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({project_id:projectId,title,target_duration_seconds:duration,aspect_ratio:ratio,scenes:[{title:scene,shots}]})});
   setNotice(r.ok?"Screenplay validated. Not yet saved or rendered.":"Complete every shot action and check screenplay settings.");
  }catch{setNotice("Validation service unavailable.");}finally{setBusy(false);}
 }
 return <section className="composer"><h2>Scene production</h2>
 <label>Scene title<input value={scene} onChange={e=>setScene(e.target.value)} maxLength={160}/></label>
 <label>Shot<select value={index} onChange={e=>setIndex(Number(e.target.value))}>{shots.map((s,i)=><option key={i} value={i}>Shot {i+1} · {s.duration_seconds}s</option>)}</select></label>
 <p>{index*12}s – {index*12+shot.duration_seconds}s</p>
 <label>Action<textarea value={shot.action} maxLength={8000} onChange={e=>edit({action:e.target.value})}/></label>
 <label>Dialogue<textarea value={shot.dialogue} maxLength={4000} onChange={e=>edit({dialogue:e.target.value})}/></label>
 <label>Camera direction<textarea value={shot.camera} maxLength={1000} onChange={e=>edit({camera:e.target.value})}/></label>
 {references.map(ref=><label key={ref.asset_id}><input type="checkbox" checked={shot.reference_ids.includes(ref.asset_id)} onChange={e=>edit({reference_ids:e.target.checked?[...shot.reference_ids,ref.asset_id]:shot.reference_ids.filter(id=>id!==ref.asset_id)})}/>{ref.name}</label>)}
 <button disabled={busy} onClick={validate}>Validate screenplay</button><p role="status">{notice}</p>
 </section>;
}
