"use client";

import {useEffect, useState} from "react";
import {MAX_CUT_CLIPS, MAX_CUT_SECONDS} from "./cut-limits";
import {api, json} from "./session";
import {SoundtrackPicker, type AudioKind, type AudioLayerSelection} from "./soundtrack-picker";

type Cut = {id: string; status: string; duration_seconds: number; error?: string; has_source_audio?: boolean; soundtrack_id?: string; audio_start_ms?: number; audio_volume_percent?: number; audio_layers?: {kind:string; start_ms:number; volume_percent:number}[]};
type Clip = {id: string; created_at: string; model_id: string; duration_seconds: number};
type PreviewOrder = {clip_ids: string[]; clip_lengths: Record<string,number>; missing_shots: number; planned_seconds: number; preview_seconds: number};
type CutAudio = {soundtrack_id: string; kind: AudioKind; start_ms: number; volume_percent: number};
type Draft = {revision: number; clip_ids: string[]; audio_layers: CutAudio[]; updated_at: string | null; clip_lengths: Record<string,number>; warning: string | null};
const signature = (ids: string[], layers: AudioLayerSelection[]) =>
  JSON.stringify([ids, layers.map(l => [l.id, l.kind, l.start.trim() ? Number(l.start) : "", l.volume])]);

export function CutPanel({projectId, clips, onDraftDirty}: {projectId: string; clips: Clip[]; onDraftDirty: (dirty: boolean) => void}) {
  const [picked, setPicked] = useState<string[]>([]);
  const [savedLengths, setSavedLengths] = useState<Record<string,number>>({});
  const [clip, setClip] = useState("");
  const [cuts, setCuts] = useState<Cut[]>([]);
  const [audioLayers, setAudioLayers] = useState<AudioLayerSelection[]>([]);
  const [revision, setRevision] = useState(0);
  const [baseline, setBaseline] = useState(() => signature([], []));
  const [audioBusy, setAudioBusy] = useState(false);
  const dirty = signature(picked, audioLayers) !== baseline;
  useEffect(() => {onDraftDirty(dirty);}, [dirty, onDraftDirty]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const path = "/exports?project_id=" + projectId;
  const draftPath = "/exports/draft?project_id=" + projectId;
  const lengths: Record<string,number> = {...savedLengths, ...Object.fromEntries(clips.map(c => [c.id,c.duration_seconds]))};
  const duration = picked.reduce((sum,id) => sum + (lengths[id] ?? 0), 0);
  const missingClip = picked.some(id => !lengths[id]);
  const invalidCut = missingClip || duration > MAX_CUT_SECONDS;
  const active = cuts.some(c => c.status === "queued" || c.status === "running");

  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const rows = await api(path);
        if (live) setCuts(rows);
      } catch {
        if (live) setNotice(n => n || "Could not refresh export history.");
      }
      if (live && active) timer = setTimeout(refresh, 10000);
    }
    void refresh();
    return () => {live = false; clearTimeout(timer);};
  }, [path, active]);

  function move(index: number, delta: number) {
    const order = [...picked];
    [order[index], order[index + delta]] = [order[index + delta], order[index]];
    setPicked(order);
  }
  async function action(fn: () => Promise<void>) {
    setBusy(true); setNotice("");
    try {await fn();} catch (err) {setNotice(err instanceof Error ? err.message : "Export request failed.");}
    finally {setBusy(false);}
  }
  function audioPayload(): CutAudio[] {
    return audioLayers.map((layer,index) => {
      const start = Math.round(Number(layer.start) * 1000);
      if (!layer.id || !layer.start.trim() || !Number.isFinite(start) || start < 0 || start >= duration*1000)
        throw new Error("Layer " + (index+1) + " needs an audio file and a start time before the cut ends.");
      return {soundtrack_id:layer.id,kind:layer.kind,start_ms:start,volume_percent:layer.volume};
    });
  }
  function restore(draft: Draft) {
    const layers = draft.audio_layers.map(value => ({
      key:crypto.randomUUID(), id:value.soundtrack_id, kind:value.kind, start:String(value.start_ms/1000),
      volume:value.volume_percent,
    }));
    setPicked(draft.clip_ids);
    setSavedLengths(draft.clip_lengths);
    setAudioLayers(layers);
    setClip("");
    setRevision(draft.revision);
    setBaseline(signature(draft.clip_ids, layers));
  }
  function label(id: string) {
    const c = clips.find(row => row.id === id);
    const suffix = (lengths[id] ? " · " + lengths[id] + "s" : " · unavailable");
    return c ? (c.model_id === "imported-mp4" ? "Imported MP4 · " : "AI preview · ") + new Date(c.created_at).toLocaleString() + " · " + id.slice(0, 5) + suffix : "Clip " + id.slice(0, 5) + suffix;
  }

  return <section aria-label="Assemble clips"><h3>Assemble a cut</h3>
    <p className="fineprint">Join up to {MAX_CUT_CLIPS} completed Studio clips in order, for up to five minutes and 192 MiB. Export a single MP4 without starting a new AI render. Retained original sound plays in the cut alongside any added audio layers.</p>
    <p className="fineprint">Save this cut separately from your screenplay. When you reopen the project, use Load saved cut to pick up where you left off.</p>
    <div className="controls">
      <button type="button" disabled={busy || audioBusy || !dirty || invalidCut} onClick={() => void action(async () => {
        const saved: Draft = await api(draftPath, json("PUT", {revision, clip_ids:picked, audio_layers:audioPayload()}));
        restore(saved);
        setNotice("Cut draft saved.");
      })}>Save cut draft</button>
      <button type="button" className="secondary" disabled={busy || audioBusy} onClick={() => {
        if (dirty && !window.confirm("Replace your unsaved cut edits with the saved cut?")) return;
        void action(async () => {
          const saved: Draft = await api(draftPath);
          if (!saved.revision) {setNotice("No cut draft has been saved yet. Your current cut is unchanged."); return;}
          restore(saved);
          setNotice(saved.warning || "Saved cut loaded.");
        });
      }}>Load saved cut</button>
    </div>
    {dirty && <p className="fineprint">Unsaved cut edits</p>}
    <button type="button" className="secondary" disabled={busy} onClick={() => {
      if (picked.length && !window.confirm("Replace this cut list with the saved screenplay’s preview order?")) return;
      void action(async () => {
        const order: PreviewOrder = await api("/projects/" + projectId + "/preview-order");
        if (!order.clip_ids.length) throw new Error("Assign at least one completed preview to a shot, then save the screenplay.");
        if (order.clip_ids.length > MAX_CUT_CLIPS) throw new Error(`This screenplay has more than ${MAX_CUT_CLIPS} previews. Choose a smaller set for this cut.`);
        if (order.preview_seconds > MAX_CUT_SECONDS) throw new Error("This preview order exceeds five minutes. Choose a smaller set for this cut.");
        setPicked(order.clip_ids);
        setSavedLengths(order.clip_lengths);
        const missing = order.missing_shots ? ` ${order.missing_shots} shot(s) without an available clip were skipped.` : "";
        setNotice(`Loaded the saved shot order: ${order.preview_seconds}s of preview footage for a ${order.planned_seconds}s plan.${missing}`);
      });
    }}>Use saved shot order</button>
    {!clips.length && !picked.length && <p>No completed clips yet.</p>}
    {(clips.length > 0 || picked.length > 0 || audioLayers.length > 0) && <fieldset disabled={busy} className="cutControls">
      {clips.length > 0 && <div className="controls">
        <label>Completed clip<select value={clip} onChange={e => setClip(e.target.value)}>
          <option value="">Choose a clip</option>{clips.map(c => <option key={c.id} value={c.id}>{label(c.id)}</option>)}
        </select></label>
        <button type="button" className="secondary" disabled={!clip || picked.length >= MAX_CUT_CLIPS || duration + (lengths[clip] ?? 0) > MAX_CUT_SECONDS || busy} onClick={() => setPicked(old => [...old, clip])}>Add to cut</button>
      </div>}
      {picked.length > 0 && <p className="fineprint">{missingClip ? "Remove unavailable clips to save or export." : `Cut length: ${duration}s / ${MAX_CUT_SECONDS}s`}</p>}
      <ol>{picked.map((id,i) => <li key={id+":"+i} className="shotCard">{label(id)}
        <div className="controls">
          <button type="button" className="secondary" disabled={!i || busy} onClick={() => move(i, -1)}>Move up</button>
          <button type="button" className="secondary" disabled={i === picked.length-1 || busy} onClick={() => move(i, 1)}>Move down</button>
          <button type="button" className="secondary" disabled={busy} onClick={() => setPicked(old => old.filter((_,index) => index !== i))}>Remove</button>
        </div>
      </li>)}</ol>
      <SoundtrackPicker projectId={projectId} layers={audioLayers} setLayers={setAudioLayers} onBusy={setAudioBusy} />
      <button type="button" disabled={!picked.length || busy || invalidCut || audioBusy} onClick={() => void action(async () => {
        const row = await api("/exports", json("POST", {project_id:projectId,clip_ids:picked,audio_layers:audioPayload()}));
        setCuts(old => [row,...old.filter(c => c.id !== row.id)]);
        setNotice("Cut queued for export.");
      })}>Export {duration}-second MP4</button>
    </fieldset>}
    <p className="notice" role="status">{notice}</p>
    <details className="sceneCard" open>
      <summary>Export history ({cuts.length})</summary>
      <button type="button" className="secondary" disabled={busy} onClick={() => void action(async () => setCuts(await api(path)))}>Refresh exports</button>
      <ul className="referenceList">{cuts.map(c => <li className="shotCard" key={c.id}>
        {c.duration_seconds}s · {c.status}{c.has_source_audio ? " · Includes original sound" : ""}{c.soundtrack_id ? ` · Soundtrack at ${(c.audio_start_ms ?? 0)/1000}s · ${c.audio_volume_percent}%` : ""}{c.error ? " · " + c.error : ""}
        {!!c.audio_layers?.length && <ul>{c.audio_layers.map((layer,i) => <li key={i}>
          {layer.kind === "effect" ? "sound effect" : layer.kind} at {layer.start_ms/1000}s · {layer.volume_percent}%
        </li>)}</ul>}
        {c.status === "completed" && <button className="secondary" disabled={busy} onClick={() => void action(async () => {
          const blob = await api("/exports/"+c.id+"/download", {}, true);
          const url = URL.createObjectURL(blob);
          const link = document.createElement("a"); link.href=url; link.download="obitrend-cut-"+c.id+".mp4";
          link.click(); setTimeout(() => URL.revokeObjectURL(url), 60000);
        })}>Download cut</button>}
      </li>)}</ul>
    </details>
  </section>;
}
