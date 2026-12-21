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
