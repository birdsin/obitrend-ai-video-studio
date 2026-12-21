export type Shot = {duration_seconds:number;action:string;dialogue:string;camera:string;reference_ids:string[];speaker_id?:string|null;start_state?:string;end_state?:string};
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
