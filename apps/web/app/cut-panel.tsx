"use client";

import {useEffect, useState} from "react";
import {api, json} from "./session";
import {SoundtrackPicker, type SoundtrackSelection} from "./soundtrack-picker";

type Cut = {id: string; status: string; duration_seconds: number; error?: string; soundtrack_id?: string; audio_start_ms?: number; audio_volume_percent?: number};
type Clip = {id: string; created_at: string};
type PreviewOrder = {clip_ids: string[]; missing_shots: number; planned_seconds: number; preview_seconds: number};
export function CutPanel({projectId, clips}: {projectId: string; clips: Clip[]}) {
  const [picked, setPicked] = useState<string[]>([]);
  const [clip, setClip] = useState("");
  const [cuts, setCuts] = useState<Cut[]>([]);
  const [soundtrack, setSoundtrack] = useState<SoundtrackSelection>({id:"",start:"0",volume:100});
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const path = "/exports?project_id=" + projectId;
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
  function label(id: string) {
    const c = clips.find(row => row.id === id);
    return c ? "Clip from " + new Date(c.created_at).toLocaleString() + " · " + id.slice(0, 5) : "Clip " + id.slice(0, 5);
  }

  return <section aria-label="Assemble clips"><h3>Assemble a cut</h3>
    <p className="fineprint">Join up to 24 completed Studio clips in order. Export a single MP4, with or without a soundtrack, without starting a new AI render.</p>
    <button type="button" className="secondary" disabled={busy} onClick={() => {
      if (picked.length && !window.confirm("Replace this cut list with the saved screenplay’s preview order?")) return;
      void action(async () => {
        const order: PreviewOrder = await api("/projects/" + projectId + "/preview-order");
        if (!order.clip_ids.length) throw new Error("Assign at least one completed preview to a shot, then save the screenplay.");
        if (order.clip_ids.length > 24) throw new Error("This screenplay has more than 24 previews. Choose a smaller set for this cut.");
        setPicked(order.clip_ids);
        const missing = order.missing_shots ? ` ${order.missing_shots} unassigned shot(s) were skipped.` : "";
        setNotice(`Loaded the saved shot order: ${order.preview_seconds}s of preview footage for a ${order.planned_seconds}s plan.${missing}`);
      });
    }}>Use saved shot order</button>
    {!clips.length && !picked.length && <p>No completed clips yet.</p>}
    {(clips.length > 0 || picked.length > 0) && <>
      {clips.length > 0 && <div className="controls">
        <label>Completed clip<select value={clip} onChange={e => setClip(e.target.value)}>
          <option value="">Choose a clip</option>{clips.map(c => <option key={c.id} value={c.id}>{label(c.id)}</option>)}
        </select></label>
        <button type="button" className="secondary" disabled={!clip || picked.length >= 24 || busy} onClick={() => setPicked(old => [...old, clip])}>Add to cut</button>
      </div>}
      <ol>{picked.map((id,i) => <li key={id+":"+i} className="shotCard">{label(id)}
        <div className="controls">
          <button type="button" className="secondary" disabled={!i || busy} onClick={() => move(i, -1)}>Move up</button>
          <button type="button" className="secondary" disabled={i === picked.length-1 || busy} onClick={() => move(i, 1)}>Move down</button>
          <button type="button" className="secondary" disabled={busy} onClick={() => setPicked(old => old.filter((_,index) => index !== i))}>Remove</button>
        </div>
      </li>)}</ol>
      <SoundtrackPicker projectId={projectId} value={soundtrack} onChange={setSoundtrack} />
      <button type="button" disabled={!picked.length || busy} onClick={() => void action(async () => {
        const start = soundtrack.id ? Math.round(Number(soundtrack.start) * 1000) : 0;
        if (soundtrack.id && (!soundtrack.start.trim() || !Number.isFinite(start) || start < 0 || start >= picked.length*5000))
          throw new Error("Enter a soundtrack start time before the cut ends.");
        const row = await api("/exports", json("POST", {project_id:projectId, clip_ids:picked,
          soundtrack_id:soundtrack.id || null, audio_start_ms:start, audio_volume_percent:soundtrack.id ? soundtrack.volume : 100}));
        setCuts(old => [row,...old.filter(c => c.id !== row.id)]);
        setNotice("Cut queued for export.");
      })}>Export {picked.length*5}-second MP4</button>
    </>}
    <p className="notice" role="status">{notice}</p>
    <details className="sceneCard" open>
      <summary>Export history ({cuts.length})</summary>
      <button type="button" className="secondary" disabled={busy} onClick={() => void action(async () => setCuts(await api(path)))}>Refresh exports</button>
      <ul className="referenceList">{cuts.map(c => <li className="shotCard" key={c.id}>
        {c.duration_seconds}s · {c.status}{c.soundtrack_id ? ` · Soundtrack at ${(c.audio_start_ms ?? 0)/1000}s · ${c.audio_volume_percent}%` : ""}{c.error ? " · " + c.error : ""}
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
