import test from "node:test";
import assert from "node:assert/strict";
import {blankShot, buildTimeline, directionIssue} from "../app/production-plan.ts";

test("numbers shots continuously and respects variable timing across scenes", () => {
  const result = buildTimeline([
    {title:"Exterior",weather:"Light rain",shots:[blankShot(4),blankShot(6)]},
    {title:"Interior",weather:"Rain heard through the window",shots:[blankShot(3)]},
  ]);
  assert.equal(result.total,13);
  assert.deepEqual(result.timeline.map(x=>[x.number,x.start,x.end]),[[1,0,4],[2,4,10],[3,10,13]]);
  assert.equal(result.timeline[2].scene.weather,"Rain heard through the window");
});

test("review preserves dialogue and actor identity verbatim", () => {
  const shot={...blankShot(6),speaker_id:"ebuka",dialogue:"  No be so.\nI go wait.  "};
  const {timeline}=buildTimeline([{title:"Exterior",shots:[shot]}]);
  assert.equal(timeline[0].shot.dialogue,shot.dialogue);
  assert.equal(timeline[0].shot.speaker_id,"ebuka");
});

test("flags missing speech language and a skipped second", ()=>{
 const shot={...blankShot(4), dialogue:"No be so.", speaker_id:"ebuka",timed_direction:"0-2 | Walk.\n2-4 | Stop."};
 assert.match(directionIssue(shot),/language/);
 assert.equal(directionIssue({...shot,speech_language:"Nigerian Pidgin"}),"");
 assert.match(directionIssue({...shot,speech_language:"Nigerian Pidgin",timed_direction:"0-1 | Walk.\n2-4 | Stop."}),/gaps/);
});
