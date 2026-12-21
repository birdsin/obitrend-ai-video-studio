export const SHOT_WORKFLOW_DURATIONS: readonly number[] = [5,10,15,20,30,40,50,60,300,600,1800,3600,6000,7200];
export const LONG_MOVIE_DURATIONS: readonly number[] = [1200,1740,1800];

export type Shot = {duration_seconds:number;action:string;dialogue:string;dialogue_start_seconds?:number;camera:string;reference_ids:string[];speaker_id?:string|null;start_state?:string;end_state?:string;timed_direction?:string;speech_language?:string;visual_anchor?:"auto"|"previous_frame"|"independent"};
export type Scene = {title:string;shots:Shot[];weather?:string;location_id?:string|null};
export type Ref = {id?:string;asset_id:string;name:string;kind?:string};
export function blankShot(duration_seconds:number):Shot{
 return {duration_seconds,action:"",dialogue:"",camera:"",reference_ids:[]};
}
export function buildTimeline(scenes:Scene[]){
 let end=0, number=0;
 const timeline=scenes.flatMap((scene,sceneIndex)=>scene.shots.map((shot,shotIndex)=>{
  const start=end;
  end+=shot.duration_seconds;
  return {number:++number,scene,sceneIndex,shot,shotIndex,start,end};
 }));
 return {timeline,total:end};
}

export function directionIssue(shot:Shot):string {
 const offset=shot.dialogue_start_seconds??0;
 if(!Number.isFinite(offset)||offset<0||offset>=shot.duration_seconds)return "Dialogue must start before the end of the shot.";
 if(offset>0&&(!shot.dialogue.trim()||!shot.speaker_id))return "A dialogue cue needs exact words and a named speaker.";
 const directions=shot.timed_direction?.trim()??"";
 if(directions){
  let cursor=0;
  for(const line of directions.split(/\r?\n/)){
   const m=line.match(/^\s*(\d{1,2})\s*-\s*(\d{1,2})\s*\|\s*\S.*$/);
   if(!m)return "Use start-end | action on each timing line.";
   const start=Number(m[1]),end=Number(m[2]);
   if(start!==cursor||end<=start||end>shot.duration_seconds)return "Timed action cannot have gaps or overlaps.";
   cursor=end;
  }
  if(cursor!==shot.duration_seconds)return "The last action must reach the end of the shot.";
 }
 if(shot.dialogue.trim()&&(directions||shot.speech_language?.trim())&&(!shot.speaker_id||!shot.speech_language?.trim()))return "Choose a named speaker and the exact spoken language.";
 return "";
}
