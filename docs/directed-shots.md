# Timed directions and language lock

Enter a timed action as one range per line, such as `0-4 | Ebuka walks
towards the door`, then `4-8 | Ebuka stops short of the door`. Cover the
entire shot without any overlaps or gaps. Use the character name in the
action and keep dialogue in its separate field. For directed speaking shots,
select a named character and enter the exact spoken language.

A trusted local voice registry can assign a JSON object to a character
under its project UUID: `{"model":"actor.onnx","languages":["Nigerian Pidgin"]}`.
The label must reflect a tested local voice approved for that language; it
does not change how any model speaks. Missing or mismatched assignments halt
that shot before visual generation. Legacy path entries still work on shots
without a language lock. No fall-back provider is added.

Review the finished shot: check face and wardrobe, steps and direction,
start and end positions, audible words, pronunciation, and silent listeners.
Instructions and registry checks do not guarantee a model's output.

For an uninterrupted walk or drive, mark the follow-on shot **Continue from actual previous ending frame** and specify the starting route and ending position. A new angle can instead be an **Intentional cut**. Mark it and supply the matching approved framing rather than forcing the previous frame. The renderer supports one visual image at a time: a new image that would replace an explicitly required previous frame is rejected before rendering, not silently substituted. Existing shots default to Automatic. This guards input selection; real route and identity continuity still requires reviewing the movie.

Set **Dialogue starts at** to the approved time relative to the start of the shot (for example, 8 seconds). A timed cue requires a named speaker. The worker preserves the submitted words and shifts the local voice to the cue. If it cannot finish within the shot, the mix fails instead of cutting the line. Older saved shots still start at zero. Local audio tests do not verify delivery, pronunciation, or lip-sync of a real scene.
