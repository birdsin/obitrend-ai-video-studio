"use client";
import {useState,useEffect} from "react";
import {buildTimeline, blankShot, directionIssue, type Scene, type Shot, type Ref} from "./production-plan";

export default function SceneEditor({projectId,title,duration,ratio,references=[],accessToken}:{projectId:string;title:string;duration:number;ratio:string;references?:Ref[];accessToken:string}){
 const [scenes,setScenes]=useState<Scene[]>(()=>[{title:"Scene 001",shots:Array.from({length:Math.ceil(duration/12)},(_,i)=>blankShot(Math.min(12,duration-i*12)))}]);
 const [sceneIndex,setSceneIndex]=useState(0);
 const [shotIndex,setShotIndex]=useState(0);
 const [language,setLanguage]=useState("Nigerian English and Pidgin");
 const [notice,setNotice]=useState("");
 const [busy,setBusy]=useState(false);
 const [revision,setRevision]=useState(0);
 const [ready,setReady]=useState(false);
 const endpoint=(process.env.NEXT_PUBLIC_API_URL||"")+"/api/projects/"+projectId+"/screenplay";
 useEffect(()=>{
  const controller=new AbortController();
  setReady(false);
  fetch(endpoint,{headers:{Authorization:"Bearer "+accessToken},signal:controller.signal}).then(async r=>{
   if(controller.signal.aborted)return;
   if(r.status===404){setRevision(0);setReady(true);return;}
   if(!r.ok)throw Error();
   const data=await r.json();
   if(controller.signal.aborted)return;
   if(!data.document.scenes?.length || data.document.scenes.some((s:Scene)=>!s.shots.length))throw Error();
   setScenes(data.document.scenes);setLanguage(data.document.language);setSceneIndex(0);setShotIndex(0);setRevision(data.revision);setReady(true);
  }).catch(()=>{if(!controller.signal.aborted)setNotice("Cannot load screenplay safely.");});
  return ()=>controller.abort();
 },[endpoint,accessToken]);

 const scene=scenes[sceneIndex];
 const shot=scene.shots[shotIndex];
 const {timeline,total}=buildTimeline(scenes);
 const current=timeline.find(s=>s.sceneIndex===sceneIndex&&s.shotIndex===shotIndex)!;
 const voices=references.filter(r=>r.kind==="character"&&r.id);
 const locations=references.filter(r=>r.kind==="location");
 const missingSpeaker=timeline.filter(s=>s.shot.dialogue.trim()&&!s.shot.speaker_id).map(s=>s.number);
 const missingAction=timeline.filter(s=>!s.shot.action.trim()).map(s=>s.number);
 const invalidAnchor=timeline.some(({shot,shotIndex})=>shot.visual_anchor==="previous_frame"&&(shotIndex===0||shot.reference_ids.length>0||!shot.start_state?.trim()||!shot.end_state?.trim()));
 const canSave=total===duration && missingAction.length===0 && !invalidAnchor && timeline.every(s=>!directionIssue(s.shot));
 const screenplay={project_id:projectId,title,language,target_duration_seconds:duration,aspect_ratio:ratio,scenes};

 async function save(){
  if(!canSave||busy||!ready)return;
  setBusy(true);
  try{
   const r=await fetch(endpoint,{method:"PUT",headers:{Authorization:"Bearer "+accessToken,"Content-Type":"application/json"},body:JSON.stringify({expected_revision:revision,screenplay})});
   if(r.status===409){setReady(false);setNotice("Revision conflict. Reopen project before saving.");return;}
   if(!r.ok)throw Error();
   setRevision((await r.json()).revision);setNotice("Screenplay saved. No render started.");
  }catch{setNotice("Save failed. Check the scene fields and references.");}finally{setBusy(false);}
 }
 function editScene(patch:Partial<Scene>){setScenes(old=>old.map((s,i)=>i===sceneIndex?{...s,...patch}:s));}
 function editShot(patch:Partial<Shot>){setScenes(old=>old.map((s,i)=>i===sceneIndex?{...s,shots:s.shots.map((q,j)=>j===shotIndex?{...q,...patch}:q)}:s));}
 function split(){
  if(shotIndex===0||scenes.length>=600)return;
  const a={...scene,shots:scene.shots.slice(0,shotIndex)};
  const b={title:"New scene",weather:"",location_id:null,shots:scene.shots.slice(shotIndex)};
  setScenes(old=>[...old.slice(0,sceneIndex),a,b,...old.slice(sceneIndex+1)]);
  setSceneIndex(sceneIndex+1);setShotIndex(0);
 }
 async function validate(){
  setBusy(true);setNotice("");
  try{
   const r=await fetch((process.env.NEXT_PUBLIC_API_URL||"")+"/api/projects/screenplay/validate",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(screenplay)});
   setNotice(r.ok?"Screenplay validated. Not yet saved or rendered.":"Check scene names, shot actions, and total duration.");
  }catch{setNotice("Validation service unavailable.");}finally{setBusy(false);}
 }
 return <section className="composer"><h2>Scene production</h2>
 <p>Each shot keeps the words you enter. Write one named speaker per shot. Leave dialogue blank for a silent shot.</p>
 <fieldset disabled={busy||!ready}>
 <label>Dialogue language<input value={language} maxLength={120} onChange={e=>setLanguage(e.target.value)}/></label>
 <label>Scene<select value={sceneIndex} onChange={e=>{setSceneIndex(Number(e.target.value));setShotIndex(0);}}>{scenes.map((s,i)=><option key={i} value={i}>{i+1}. {s.title}</option>)}</select></label>
 <label>Scene title<input value={scene.title} onChange={e=>editScene({title:e.target.value})} maxLength={160}/></label>
 <label>Scene weather<textarea value={scene.weather??""} maxLength={500} onChange={e=>editScene({weather:e.target.value})} placeholder="For example: light rain continues; pavement stays wet"/></label>
 <label>Location reference<select value={scene.location_id??""} onChange={e=>editScene({location_id:e.target.value||null})}><option value="">No separate location reference</option>
 {scene.location_id&&!locations.some(r=>r.asset_id===scene.location_id)&&<option value={scene.location_id}>Saved location reference</option>}
 {locations.map(r=><option key={r.asset_id} value={r.asset_id}>{r.name}</option>)}</select></label>
 <label>Shot<select value={shotIndex} onChange={e=>setShotIndex(Number(e.target.value))}>{timeline.filter(s=>s.sceneIndex===sceneIndex).map(s=><option key={s.number} value={s.shotIndex}>Shot {s.number} · {s.shot.duration_seconds}s</option>)}</select></label>
 <p>{current.start}s – {current.end}s · Project timing {total}/{duration}s</p>
 <button type="button" disabled={shotIndex===0||scenes.length>=600} onClick={split}>Start a new scene at this shot</button>
 <label>Shot length (seconds)<input type="number" min={1} max={60} value={shot.duration_seconds} onChange={e=>{const n=Number(e.target.value);if(Number.isInteger(n)&&n>=1&&n<=60)editShot({duration_seconds:n});}}/></label>
 <label>Action<textarea value={shot.action} maxLength={8000} onChange={e=>editShot({action:e.target.value})}/></label>
 <label>Spoken by<select value={shot.speaker_id??""} onChange={e=>editShot({speaker_id:e.target.value||null})}><option value="">No speaker selected</option>
 {shot.speaker_id&&!voices.some(r=>r.id===shot.speaker_id)&&<option value={shot.speaker_id}>Saved speaker</option>}
 {voices.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}</select></label>
 <label>Exact dialogue<textarea value={shot.dialogue} maxLength={4000} onChange={e=>editShot({dialogue:e.target.value})}/></label>
 <label>Dialogue starts at (seconds into shot)<input type="number" min={0} step={0.01} value={shot.dialogue_start_seconds??0} onChange={event=>editShot({dialogue_start_seconds:Number(event.target.value)})}/></label>
 <label>Exact spoken language<input value={shot.speech_language??""} maxLength={120} onChange={e=>editShot({speech_language:e.target.value})} placeholder="For example: Nigerian Pidgin"/></label>
 <label>Timed action, in seconds<textarea value={shot.timed_direction??""} maxLength={6000} onChange={e=>editShot({timed_direction:e.target.value})} placeholder={"0-4 | Ebuka walks to the door.\n4-12 | Ebuka stops beside it."}/></label>
 <p>Use one action per line. Begin at zero, leave no gaps, and end at this shot’s length.</p>
 {directionIssue(shot)&&<p role="alert">{directionIssue(shot)}</p>}
 <label>How this shot starts<select value={shot.visual_anchor??"auto"} onChange={event=>editShot({visual_anchor:event.target.value as Shot["visual_anchor"]})}>
 <option value="auto">Automatic (existing behavior)</option>
 <option value="previous_frame" disabled={shotIndex===0}>Continue from actual previous ending frame</option>
 <option value="independent">Intentional cut (do not force the previous frame)</option>
 </select></label>
 {invalidAnchor&&<p role="alert">A previous-frame shot needs a starting route and ending position. Remove any image selected for that shot, or choose an intentional cut.</p>}
 <label>Camera direction<textarea value={shot.camera} maxLength={1000} onChange={e=>editShot({camera:e.target.value})}/></label>
 <label>Starting position and walkway<textarea value={shot.start_state??""} maxLength={1000} onChange={e=>editShot({start_state:e.target.value})}/></label>
 <label>Ending position<textarea value={shot.end_state??""} maxLength={1000} onChange={e=>editShot({end_state:e.target.value})}/></label>
 {references.map(ref=><label key={ref.asset_id}><input type="checkbox" checked={shot.reference_ids.includes(ref.asset_id)} onChange={e=>editShot({reference_ids:e.target.checked?[...shot.reference_ids,ref.asset_id]:shot.reference_ids.filter(id=>id!==ref.asset_id)})}/>{ref.name}</label>)}
 <button disabled={!canSave} onClick={save}>Save screenplay</button><button onClick={validate}>Validate screenplay</button>
 </fieldset>
 <details><summary>Review shot order</summary>
 {missingSpeaker.length>0&&<p>Dialogue without a named speaker: shot {missingSpeaker.join(", ")}.</p>}
 {timeline.map(s=><article key={s.number}><h3>Shot {s.number} · {s.start}s–{s.end}s · {s.scene.title}</h3>
 {s.scene.weather&&<p>Weather: {s.scene.weather}</p>}<p>{s.shot.action||"Action not set."}</p>
 {s.shot.dialogue&&<p style={{whiteSpace:"pre-wrap"}}>{voices.find(r=>r.id===s.shot.speaker_id)?.name??"Speaker not assigned"}: {s.shot.dialogue}</p>}
 {directionIssue(s.shot)&&<p>{directionIssue(s.shot)}</p>}
 {s.shot.timed_direction&&<p style={{whiteSpace:"pre-wrap"}}>{s.shot.timed_direction}</p>}
 {s.shot.speech_language&&<p>Spoken language: {s.shot.speech_language}</p>}
 {s.shot.start_state&&<p>Start: {s.shot.start_state}</p>}{s.shot.end_state&&<p>End: {s.shot.end_state}</p>}
 </article>)}</details><p role="status">{notice}</p>
 </section>;
}
