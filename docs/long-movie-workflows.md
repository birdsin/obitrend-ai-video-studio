# Long Movie and Shot-by-shot

Shot-by-shot keeps the existing manual controls. Long Movie adds exact 20:00, 29:00 and 30:00 targets for a single queued movie from the saved screenplay. Both views use the same saved project and job history. This change does not automatically convert unstructured scripts into a shot plan or certify a live model render.

## Release criteria

- Treat the user's approved screenplay and reference assignments as inputs, not suggestions. A planner may organize coverage and cuts, but may not rewrite, omit, duplicate, retime destructively, or reassign lines. Preserve speaker, language, and line order.
- Keep each supplied character, vehicle, and location reference tied to its original identity. Reject missing or incompatible required references instead of silently using a substitute. In the same scene, keep positions, wardrobe, relevant props, and walking paths consistent across angles. Use the actual ending frame to bridge continuous action where appropriate; distinguish that from an intentional new camera angle.
- Distinct visible extras should have distinct faces. A returning extra should retain their face, position and clothing where continuity calls for it. No duplicate named character or fake crowd reset across cameras. Visual checks require actual rendered playback; passing a plan or decoding an MP4 is not sufficient.
- Preserve replies, pauses, voices, ambience, and intelligibility across edits. Evaluate dialogue placement and lip-sync against the approved scene at playback speed.
- Return one complete MP4 with the full scripted ending and exactly the chosen editorial runtime; no content truncation or silent footage padding simply to meet duration.

First quality gate: a roughly one-minute controlled scene using cleared references, dialogue and multiple angles. Then test the full runtimes with no-cost infrastructure when available. Do not present the queue or the duration control as proof of generation quality.
