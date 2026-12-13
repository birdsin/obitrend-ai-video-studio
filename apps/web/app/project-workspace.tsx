"use client";
import {useEffect,useState} from "react";
import ReferencePanel from "./reference-panel";

type Project={id:string;title:string;target_duration_seconds:number;aspect_ratio:string};
export default function ProjectWorkspace({accessToken}:{accessToken:string}){
 const [projects,setProjects]=useState<Project[]>([]);
 const [selected,setSelected]=useState("");
 const [title,setTitle]=useState("");
 const [notice,setNotice]=useState("");
 const [busy,setBusy]=useState(false);
 const base=(process.env.NEXT_PUBLIC_API_URL||"")+"/api/projects";
 useEffect(()=>{
  const controller=new AbortController();
  setProjects([]);setSelected("");
  if(accessToken)fetch(base,{headers:{Authorization:"Bearer "+accessToken},signal:controller.signal})
   .then(r=>{if(!r.ok)throw Error();return r.json();})
   .then(setProjects).catch(()=>{if(!controller.signal.aborted)setNotice("Could not load projects.");});
  return ()=>controller.abort();
 },[base,accessToken]);
 async function create(){
  if(!title.trim()||!accessToken||busy)return;
  setBusy(true);setNotice("");
  try{
   const r=await fetch(base,{method:"POST",headers:{Authorization:"Bearer "+accessToken,"Content-Type":"application/json"},body:JSON.stringify({title:title.trim(),studio:"african_cinema",target_duration_seconds:60,aspect_ratio:"16:9"})});
   if(!r.ok)throw Error();
   const project:Project=await r.json();
   setProjects(old=>[project,...old]);setSelected(project.id);setTitle("");
  }catch{setNotice("Unable to create project.");}finally{setBusy(false);}
 }
 if(!accessToken)return <p>Sign in to access saved productions.</p>;
 return <section className="section"><h2>My productions</h2>
 <label>New movie title<input value={title} maxLength={160} onChange={e=>setTitle(e.target.value)}/></label>
 <button disabled={busy||!title.trim()} onClick={create}>Create movie project</button>
 <label>Open production<select value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Choose a project</option>{projects.map(p=><option key={p.id} value={p.id}>{p.title}</option>)}</select></label>
 <p role="status">{notice}</p>
 {selected && <ReferencePanel key={selected} projectId={selected} accessToken={accessToken}/>}
 </section>;
}
