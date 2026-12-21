"use client";
import {useEffect,useState} from "react";
import ReferencePanel from "./reference-panel";
import SceneEditor from "./scene-editor";
import GenerationPanel from "./generation-panel";
import UsagePanel from "./usage-panel";
import WalletPanel from "./wallet-panel";
import type {Ref} from "./production-plan";

type Project={id:string;title:string;target_duration_seconds:number;aspect_ratio:string};
export default function ProjectWorkspace({accessToken}:{accessToken:string}){
 const [projects,setProjects]=useState<Project[]>([]);
 const [selected,setSelected]=useState("");
 const [title,setTitle]=useState("");
 const [duration,setDuration]=useState(60);
 const [ratio,setRatio]=useState("16:9");
 const [notice,setNotice]=useState("");
 const [busy,setBusy]=useState(false);
 const [refs,setRefs]=useState<Ref[]>([]);
 const active=projects.find(p=>p.id===selected);
 const base=(process.env.NEXT_PUBLIC_API_URL||"")+"/api/projects";
 useEffect(()=>{
  const controller=new AbortController();
  setProjects([]);setSelected("");
  if(accessToken)fetch(base,{headers:{Authorization:"Bearer "+accessToken},signal:controller.signal})
   .then(r=>{if(!r.ok)throw Error();return r.json();})
   .then(setProjects).catch(()=>{if(!controller.signal.aborted)setNotice("Could not load projects.");});
  return ()=>controller.abort();
 },[base,accessToken]);
 useEffect(()=>{
  const controller=new AbortController();
  setRefs([]);
  if(selected&&accessToken)fetch(base+"/"+selected+"/references",{headers:{Authorization:"Bearer "+accessToken},signal:controller.signal})
   .then(r=>{if(!r.ok)throw Error();return r.json();}).then(data=>{if(!controller.signal.aborted)setRefs(data);})
   .catch(()=>{if(!controller.signal.aborted)setNotice("Unable to load screenplay references.");});
  return ()=>controller.abort();
 },[base,selected,accessToken]);
 async function create(){
  if(!title.trim()||!accessToken||busy)return;
  setBusy(true);setNotice("");
  try{
   const r=await fetch(base,{method:"POST",headers:{Authorization:"Bearer "+accessToken,"Content-Type":"application/json"},body:JSON.stringify({title:title.trim(),studio:"african_cinema",target_duration_seconds:duration,aspect_ratio:ratio})});
   if(!r.ok)throw Error();
   const project:Project=await r.json();
   setProjects(old=>[project,...old]);setSelected(project.id);setTitle("");
  }catch{setNotice("Unable to create project.");}finally{setBusy(false);}
 }
 if(!accessToken)return <p>Sign in to access saved productions.</p>;
 return <section className="section"><h2>My productions</h2>
 <WalletPanel accessToken={accessToken}/>
 <label>New movie title<input value={title} maxLength={160} onChange={e=>setTitle(e.target.value)}/></label>
 <label>Movie duration<select value={duration} onChange={e=>setDuration(Number(e.target.value))}>{[5,10,15,20,30,40,50,60,300,600,1800,3600,6000,7200].map(s=><option key={s} value={s}>{s<60?s+" seconds":s/60+" minutes"}</option>)}</select></label>
 <label>Export format<select value={ratio} onChange={e=>setRatio(e.target.value)}>{["16:9","9:16","1:1","4:5"].map(r=><option key={r}>{r}</option>)}</select></label>
 <button disabled={busy||!title.trim()} onClick={create}>Create movie project</button>
 <label>Open production<select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Choose a project</option>{projects.map(p=><option key={p.id} value={p.id}>{p.title}</option>)}</select></label>
 <p role="status">{notice}</p>
 {selected && <ReferencePanel key={selected} projectId={selected} accessToken={accessToken} onSaved={ref=>setRefs(old=>[...old.filter(item=>item.asset_id!==ref.asset_id),ref])}/>}
 {active && <SceneEditor key={"scene-"+active.id} projectId={active.id} title={active.title} duration={active.target_duration_seconds} ratio={active.aspect_ratio} references={refs} accessToken={accessToken}/>}
 {active && <GenerationPanel key={"generation-"+active.id} projectId={active.id} accessToken={accessToken}/>}
 {active && <UsagePanel key={"usage-"+active.id} projectId={active.id} accessToken={accessToken}/>}
 </section>;
}
