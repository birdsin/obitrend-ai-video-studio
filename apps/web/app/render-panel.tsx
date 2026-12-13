"use client";

import {useEffect, useRef, useState} from "react";
import {api, json} from "./session";
import {CutPanel} from "./cut-panel";

type Job = {id: string; status: "queued" | "running" | "completed" | "failed"; error?: string; created_at: string; model_id: string};
export type CompletedClip = Pick<Job, "id" | "created_at" | "model_id">;
type Asset = {id: string; asset_id: string; name: string};
export function RenderPanel({projectId, ratio, idea, refs, onCompletedChange, onDraftDirty}: {projectId: string; ratio: string; idea: string; refs: Asset[]; onCompletedChange: (clips: CompletedClip[]) => void; onDraftDirty: (dirty: boolean) => void}) {
  const [prompt, setPrompt] = useState(idea);
  const [asset, setAsset] = useState("");
  const [footage, setFootage] = useState<File | null>(null);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const request = useRef<{signature: string; key: string} | null>(null);
  const listUrl = "/generations?project_id=" + projectId;
  const running = jobs.some(j => j.status === "queued" || j.status === "running");
  const supported = ratio === "16:9" || ratio === "9:16";

  useEffect(() => {
    let live = true;
    let timer: ReturnType<typeof setTimeout>;
    async function refresh() {
      try {
        const result: Job[] = await api(listUrl);
        if (live) {setJobs(result); setNotice(n => n === "Could not refresh render history." ? "" : n);}
      } catch {
        if (live) setNotice(n => n || "Could not refresh render history.");
      }
      if (live && running) timer = setTimeout(refresh, 10000);
    }
    void refresh();
    return () => {live = false; clearTimeout(timer);};
  }, [listUrl, running]);
  useEffect(() => {onCompletedChange(jobs.filter(j => j.status === "completed"));}, [jobs, onCompletedChange]);
  useEffect(() => () => {if (preview) URL.revokeObjectURL(preview);}, [preview]);

  async function run(fn: () => Promise<void>) {
    setBusy(true); setNotice("");
    try { await fn(); } catch (err) {setNotice(err instanceof Error ? err.message : "Render request failed.");}
    finally {setBusy(false);}
  }
  return <section aria-label="Preview rendering">
    <h3>Five-second preview render</h3>
    <p className="fineprint">This creates one silent clip on your self-hosted worker. It does not render the full film or add dialogue.</p>
    {!supported && <p>Preview rendering needs a 16:9 or 9:16 project.</p>}
    {supported && <form onSubmit={e => {
      e.preventDefault();
      void run(async () => {
        const value = {project_id: projectId, prompt: prompt.trim(), aspect_ratio: ratio, image_asset_id: asset || null};
        const signature = JSON.stringify(value);
        const key = request.current?.signature === signature ? request.current.key : crypto.randomUUID();
        request.current = {signature, key};
        const options = json("POST", value);
        const headers = new Headers(options.headers);
        headers.set("Idempotency-Key", key);
        const job: Job = await api("/generations", {...options, headers});
        request.current = null;
        setJobs(old => [job, ...old.filter(j => j.id !== job.id)]);
        setNotice("Preview was accepted. Follow its status here.");
      });
    }}>
      <label>Render prompt<textarea required maxLength={12000} value={prompt} onChange={e => setPrompt(e.target.value)} /></label>
      <div className="controls">
        <label>Optional starting image<select value={asset} onChange={e => setAsset(e.target.value)}>
          <option value="">Text only</option>{refs.map(r => <option value={r.asset_id} key={r.id}>{r.name}</option>)}
        </select></label>
        <button disabled={busy || !prompt.trim()}>Queue 5-second render</button>
      </div>
    </form>}
    {supported && <form className="sceneCard" onSubmit={e => {
      e.preventDefault();
      const form = e.currentTarget;
      const file = footage;
      if (!file || busy) return;
      void run(async () => {
        if (file.size > 20 * 1024 * 1024) throw new Error("Choose an MP4 up to 20 MiB.");
        const job: Job = await api("/generations/import?project_id=" + projectId, {
          method: "POST", headers: {"Content-Type": "video/mp4"}, body: file,
        });
        setJobs(old => [job, ...old.filter(j => j.id !== job.id)]);
        form.reset();
        setFootage(null);
        setNotice("MP4 imported. The five-second clip is ready to assign or add to your cut.");
      });
    }}>
      <h3>Import your own MP4</h3>
      <p className="fineprint">H.264 MP4, 5–30 seconds, up to 20 MiB and 1080p. Studio keeps the first five seconds, removes source audio, and fits the clip to your project without cropping. Add audio in the timeline below.</p>
      <div className="controls">
        <label>MP4 footage<input type="file" accept="video/mp4,.mp4" disabled={busy} required
          onChange={e => setFootage(e.target.files?.[0] ?? null)} /></label>
        <button disabled={busy || !footage}>Import MP4</button>
      </div>
    </form>}
    <p className="notice" role="status">{notice}</p>
    <details className="sceneCard" open>
      <summary>Clip history ({jobs.length})</summary>
      <button type="button" className="secondary" disabled={busy} onClick={() => void run(async () => setJobs(await api(listUrl)))}>Refresh clips</button>
      <ul className="referenceList">{jobs.map(j => <li key={j.id} className="shotCard">
        <p>{j.model_id === "imported-mp4" ? "Imported MP4" : "AI preview"} · {new Date(j.created_at).toLocaleString()} · {j.status}</p>
        {j.error && <p>{j.error}</p>}
        {j.status === "completed" && <div className="controls">
          <button className="secondary" disabled={busy} onClick={() => void run(async () => setPreview(URL.createObjectURL(await api("/generations/" + j.id + "/download", {}, true))))}>Play</button>
          <button className="secondary" disabled={busy} onClick={() => void run(async () => {
            const blob = await api("/generations/" + j.id + "/download", {}, true);
            const url = URL.createObjectURL(blob);
            const link = document.createElement("a");
            link.href = url;
            link.download = "obitrend-" + j.id + ".mp4";
            link.click();
            setTimeout(() => URL.revokeObjectURL(url), 60000);
          })}>Download MP4</button>
        </div>}
      </li>)}</ul>
    </details>
    {preview && <div><video className="referencePreview" playsInline controls src={preview} />
      <button className="secondary" onClick={() => setPreview(null)}>Close preview</button></div>}
    <CutPanel onDraftDirty={onDraftDirty} projectId={projectId} clips={jobs.filter(j => j.status === "completed")} />
  </section>;
}
