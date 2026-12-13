"use client";
import {useState,useEffect} from "react";
type Shot={duration_seconds:number;action:string;dialogue:string;camera:string;reference_ids:string[]};
type Ref={asset_id:string;name:string};
export default function SceneEditor({projectId,title,duration,ratio,references=[],accessToken}:{projectId:string;title:string;duration:number;ratio:string;references?:Ref[];accessToken:string}){
 const [shots,setShots]=useState<Shot[]>(()=>Array.from({length:Math.ceil(duration/12)},(_,i)=>({duration_seconds:Math.min(12,duration-i*12),action:"",dialogue:"",camera:"",reference_ids:[]})));
 const [index,setIndex]=useState(0);
 const [scene,setScene]=useState("Scene 001");
 const [notice,setNotice]=useState("");
 const [busy,setBusy]=useState(false);
 const [revision,setRevision]=useState(0);
 const [ready,setReady]=useState(false);
 const endpoint=(process.env.NEXT_PUBLIC_API_URL||"")+"/api/projects/"+projectId+"/screenplay";
 useEffect(()=>{
  const controller=new AbortController();
  setReady(false);
  fetch(endpoint,{headers:{Authorization:"Bearer "+accessToken},signal:controller.signal}).then(async r=>{
   if(r.status===404){setRevision(0);setReady(true);return;}
   if(!r.ok)throw Error();
   const data=await r.json();
   if(data.document.scenes.length!==1)throw Error("Multi-scene editing unavailable");
   setShots(data.document.scenes[0].shots);setScene(data.document.scenes[0].title);setIndex(0);setRevision(data.revision);setReady(true);
  }).catch(()=>{if(!controller.signal.aborted)setNotice("Cannot load screenplay safely.");});
  return ()=>controller.abort();
 },[endpoint,accessToken]);
 async function save(){
  setBusy(true);
  try{
   const r=await fetch(endpoint,{method:"PUT",headers:{Authorization:"Bearer "+accessToken,"Content-Type":"application/json"},body:JSON.stringify({expected_revision:revision,screenplay:{project_id:projectId,title,target_duration_seconds:duration,aspect_ratio:ratio,scenes:[{title:scene,shots}]}})});
   if(r.status===409){setReady(false);setNotice("Revision conflict. Reopen project before saving.");return;}
   if(!r.ok)throw Error();
   setRevision((await r.json()).revision);setNotice("Screenplay saved.");
  }catch{setNotice("Save failed. Check all shot actions.");}finally{setBusy(false);}
 }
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
 <button disabled={busy||!ready} onClick={save}>Save screenplay</button><button disabled={busy} onClick={validate}>Validate screenplay</button><p role="status">{notice}</p>
 </section>;
}
