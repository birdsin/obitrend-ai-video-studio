# Long Movie and Shot-by-shot

Shot-by-shot keeps the existing manual controls. Long Movie adds exact 20:00, 29:00 and 30:00 targets for a single queued movie from the saved screenplay. Both views use the same saved project and job history. This change does not automatically convert unstructured scripts into a shot plan or certify a live model render.

## Release criteria

- Treat the user's approved screenplay and reference assignments as inputs, not suggestions. A planner may organize coverage and cuts, but may not rewrite, omit, duplicate, retime destructively, or reassign lines. Preserve speaker, language, and line order.
- Keep each supplied character, vehicle, and location reference tied to its original identity. Reject missing or incompatible required references instead of silently using a substitute. In the same scene, keep positions, wardrobe, relevant props, and walking paths consistent across angles. Use the actual ending frame to bridge continuous action where appropriate; distinguish that from an intentional new camera angle.
- Distinct visible extras should have distinct faces. A returning extra should retain their face, position and clothing where continuity calls for it. No duplicate named character or fake crowd reset across cameras. Visual checks require actual rendered playback; passing a plan or decoding an MP4 is not sufficient.
- Preserve replies, pauses, voices, ambience, and intelligibility across edits. Evaluate dialogue placement and lip-sync against the approved scene at playback speed.
- Return one complete MP4 with the full scripted ending and exactly the chosen editorial runtime; no content truncation or silent footage padding simply to meet duration.

First quality gate: a roughly one-minute controlled scene using cleared references, dialogue and multiple angles. Then test the full runtimes with no-cost infrastructure when available. Do not present the queue or the duration control as proof of generation quality.

## Driving and walking continuity acceptance test

- Lock each approved route to its actual source reference, starting position, destination (place, doorway, vehicle, or named person), travel direction, and ordered visible landmarks. Preserve the same road and junction order for a car; preserve the same walkway, stairs, turns, and door for a pedestrian. A shot may cover part of the route but may not substitute a route or jump over an action the screenplay requires on screen.
- For uninterrupted movement, anchor each continuation to the actual previous ending frame and preserve position, heading, travel progress, and speed across camera angles. Do not mirror the route, restart an entrance, move the destination, duplicate a doorway crossing, or cut to an arrival that the approved route has not reached. If an approved screenplay calls for an intentional time or location cut, distinguish it from continuous movement.
- Check with two separate playback cases: the approved car reaches its approved destination in the correct route order; the approved actor walks along the approved layout and stops at the correct person or place. Compare the render to the reference at each transition and at arrival. Review physical contact, foot placement, and vehicle motion at playback speed. Reject visible jumps, changed geography or swapped references; don't pass a route from timestamps or stills alone.
