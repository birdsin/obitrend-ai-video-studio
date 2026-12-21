"use client";
import type {Ref} from "./production-plan";
import {useState, useEffect} from "react";

type Reference = {id:string; asset_id:string; name:string; kind:string; locked:boolean};
export default function ReferencePanel({projectId,accessToken,onSaved}:{projectId:string;accessToken:string;onSaved?:(ref:Ref)=>void}) {
 const [items,setItems]=useState<Reference[]>([]);
 const [name,setName]=useState("");
 const [kind,setKind]=useState("character");
 const [file,setFile]=useState<File|null>(null);
 const [preview,setPreview]=useState("");
 const [notice,setNotice]=useState("");
 const [busy,setBusy]=useState(false);
 const base=(process.env.NEXT_PUBLIC_API_URL || "")+"/api/projects/"+encodeURIComponent(projectId);
 useEffect(()=>{
   if(!file){setPreview("");return;}
   const url=URL.createObjectURL(file);setPreview(url);
   return ()=>URL.revokeObjectURL(url);
 },[file]);
 useEffect(()=>{
   const controller=new AbortController();
   setItems([]);
   if(accessToken && projectId) fetch(base+"/references",{headers:{Authorization:"Bearer "+accessToken},signal:controller.signal})
   .then(r=>{if(!r.ok)throw Error();return r.json();}).then(setItems)
   .catch(()=>{if(!controller.signal.aborted)setNotice("Could not load references.");});
   return ()=>controller.abort();
 },[base,accessToken,projectId]);
 async function save(){
   if(!file || !name.trim() || !accessToken || !projectId)return;
   if(file.size>10*1024*1024 || !["image/png","image/jpeg"].includes(file.type)){setNotice("Choose a PNG or JPEG under 10 MB.");return;}
   setBusy(true);setNotice("");
   try{
     const headers={Authorization:"Bearer "+accessToken};
     const upload=await fetch(base+"/media",{method:"POST",headers:{...headers,"Content-Type":file.type},body:file});
     if(!upload.ok)throw Error("Upload failed");
     const asset=await upload.json();
     const result=await fetch(base+"/references",{method:"POST",headers:{...headers,"Content-Type":"application/json"},body:JSON.stringify({asset_id:asset.id,name:name.trim(),kind,locked:true})});
     if(!result.ok)throw Error("Image uploaded but reference registration failed");
     const item=await result.json();setItems(old=>[...old,item]);onSaved?.(item);setFile(null);setName("");setNotice("Reference saved.");
   }catch(e){setNotice(e instanceof Error?e.message:"Unable to save reference");}finally{setBusy(false);}
 }
 return <section className="composer"><h2>Production references</h2>
 <label>Reference name<input value={name} maxLength={120} onChange={e=>setName(e.target.value)}/></label>
 <label>Category<select value={kind} onChange={e=>setKind(e.target.value)}>{["character","location","wardrobe","vehicle","prop"].map(k=><option key={k}>{k}</option>)}</select></label>
 <label>Approved image<input type="file" accept="image/png,image/jpeg" onChange={e=>setFile(e.target.files?.[0]||null)}/></label>
 {preview && <img src={preview} alt="Selected reference preview" style={{maxWidth:"100%",maxHeight:240,objectFit:"contain"}}/>}
 <button disabled={busy||!file||!name.trim()||!accessToken||!projectId} onClick={save}>{busy?"Saving…":"Save locked reference"}</button>
 <p role="status">{notice}</p>
 {items.map(item=><div key={item.id}>{item.name} · {item.kind} · {item.locked?"Locked":"Unlocked"}</div>)}
 </section>;
}
