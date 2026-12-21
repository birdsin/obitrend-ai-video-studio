# OBITREND private style training pilot

This is an offline dataset gate, not trained weights. No training service, billing,
application workflow, or production deployment is enabled here.

Start with one self-hosted base, then evaluate separate adapters for African
live-action drama, action, comedy, cartoons, and football. Test live action first
on character continuity, readable movement and camera direction, and realistic
Nigerian locations. For action use safe staged movement and reactions; for
football check ball, kit and player continuity; for cartoons check design and
silhouette consistency; for comedy check readable reactions and timing. Treat
exact dialogue, speaker assignment and lip-sync as a separate controlled step.

The initial training compatibility check is the smallest [documented Wan training
checkpoint](https://github.com/huggingface/finetrainers/blob/684c0db37a97f3900b4dafdb5d21be9e84157c09/docs/models/wan.md#supported-checkpoints),
not a quality recommendation for finished films. Do not train over an unusable
baseline. First get a coherent reference shot on a compatible, authorized GPU.
The prior T4 tests saved playable files but did not pass visual quality.

Keep footage, consent records, manifests, logs and checkpoints outside this public
repository. Use original or licensed footage cleared for model training,
including participant and performer permissions where applicable. Record source
groups at the original scene/session level so related takes don't leak into
holdout. Do not use distorted test renders, unclear third-party clips, broadcast
matches, or scraped videos as training material. Captions should describe visible
action, framing, and location accurately, without adding dialogue.

Copy `manifest.example.csv` to a private directory and replace the examples.
With FFprobe and Python 3.11+:

```sh
python training/prepare_dataset.py /private/manifest.csv /private/source \
  /private/new-drama-pilot --profile african-drama
```

The result includes two ordered file/caption lists and a local config for the
pinned trainer. The script checks layout and clearance markers; it does not
verify legal rights or judge visual quality. Review both groups of clips by hand.

Once a cleared dataset and no-cost compatible GPU are available, verify the
pinned [upstream LoRA example](https://github.com/huggingface/finetrainers/blob/684c0db37a97f3900b4dafdb5d21be9e84157c09/examples/training/sft/wan/crush_smol_lora/train.sh)
against the specific host, adapting its two-GPU example and leaving tracking
offline. Use the local config above and a locally provisioned model; do not
start paid instances or push footage or weights to a hosted service. Compare
base and adapter on the same held-out prompts and seeds before enabling it
in Studio. The first training pass is only a pilot; the production model
and every profile need independent quality checks.
