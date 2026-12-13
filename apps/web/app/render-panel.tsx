"use client";

import {useEffect, useRef, useState} from "react";
import {api, json} from "./session";
import {CutPanel} from "./cut-panel";

type Job = {id: string; status: "queued" | "running" | "completed" | "failed"; error?: string; created_at: string; model_id: string; duration_seconds: number; has_source_audio: boolean};
export type CompletedClip = Pick<Job, "id" | "created_at" | "model_id" | "duration_seconds">;
type Asset = {id: string; asset_id: string; name: string};
export function RenderPanel({projectId, ratio, idea, refs, onCompletedChange, onDraftDirty}: {projectId: string; ratio: string; idea: string; refs: Asset[]; onCompletedChange: (clips: CompletedClip[]) => void; onDraftDirty: (dirty: boolean) => void}) {
  const [prompt, setPrompt] = useState(idea);
  const [asset, setAsset] = useState("");
  const [footage, setFootage] = useState<{file: File; url: string} | null>(null);
  const [trimStart, setTrimStart] = useState("0");
  const [clipLength, setClipLength] = useState(5);
  const [keepSourceAudio, setKeepSourceAudio] = useState(false);
  const [sourceDuration, setSourceDuration] = useState<number | null>(null);
  const sourceVideo = useRef<HTMLVideoElement>(null);
  const maxStart = Math.max(0, Math.floor(Math.min(sourceDuration ?? 30, 30) * 1000) / 1000 - clipLength);
  const trimMs = Math.round(Number(trimStart) * 1000);
  const validTrim = Boolean(trimStart.trim()) && Number.isFinite(trimMs) && trimMs >= 0 &&
    trimMs <= Math.round(maxStart * 1000) && (sourceDuration === null || sourceDuration >= clipLength);
  useEffect(() => () => {if (footage) URL.revokeObjectURL(footage.url);}, [footage]);
  const [jobs, setJobs] = useState<Job[]>([]);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const [audioPreview, setAudioPreview] = useState<string | null>(null);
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
  useEffect(() => () => {if (audioPreview) URL.revokeObjectURL(audioPreview);}, [audioPreview]);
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
      const file = footage?.file;
      if (!file || busy || !validTrim) return;
      void run(async () => {
        if (file.size > 20 * 1024 * 1024) throw new Error("Choose an MP4 up to 20 MiB.");
        const query = new URLSearchParams({project_id: projectId, trim_start_ms: String(trimMs), duration_seconds: String(clipLength), keep_source_audio: String(keepSourceAudio)});
        const job: Job = await api("/generations/import?" + query, {
          method: "POST", headers: {"Content-Type": "video/mp4"}, body: file,
        });
        setJobs(old => [job, ...old.filter(j => j.id !== job.id)]);
        form.reset();
        setFootage(null);
        setTrimStart("0");
        setClipLength(5);
        setKeepSourceAudio(false);
        setSourceDuration(null);
        setNotice(`MP4 imported from ${(trimMs/1000).toFixed(3)}s to ${(trimMs/1000+clipLength).toFixed(3)}s. ${job.has_source_audio ? "Original sound will play in exported cuts." : "Your clip is ready to assign or add to a cut."}`);
      });
    }}>
      <h3>Import your own MP4</h3>
      <p className="fineprint">H.264 MP4, 5–30 seconds, up to 20 MiB and 1080p. Pick a five- or ten-second range that fits in the source. Studio fits the clip to your project without cropping. Imports are silent unless you choose to keep the original sound in cuts.</p>
      <div className="controls">
        <label>MP4 footage<input type="file" accept="video/mp4,.mp4" disabled={busy} required
          onChange={e => {
            const file = e.target.files?.[0];
            setFootage(file ? {file, url: URL.createObjectURL(file)} : null);
            setSourceDuration(null);
            setTrimStart("0");
          }} /></label>
        <label>Clip length<select value={clipLength} disabled={!footage || busy}
          onChange={e => setClipLength(Number(e.target.value))}>
          <option value={5}>5 seconds</option><option value={10}>10 seconds</option>
        </select></label>
        <label>Trim start (seconds)<input type="number" inputMode="decimal" min={0}
          max={maxStart.toFixed(3)} step={0.001} value={trimStart} required disabled={!footage || busy}
          onChange={e => setTrimStart(e.target.value)} /></label>
      </div>
      <label><span><input type="checkbox" checked={keepSourceAudio} disabled={!footage || busy}
        onChange={e => setKeepSourceAudio(e.target.checked)} /> Keep original sound in cuts</span></label>
      {keepSourceAudio && <p className="fineprint">Supports mono or stereo AAC. The clip MP4 stays silent; you can listen to its retained audio separately.</p>}
      {footage && <div>
        <video key={footage.url} ref={sourceVideo} className="referencePreview" src={footage.url}
          aria-label="Local source preview" controls muted playsInline preload="metadata" onLoadedMetadata={e => {
            if (Number.isFinite(e.currentTarget.duration)) setSourceDuration(e.currentTarget.duration);
          }} />
        {sourceDuration !== null && <div className="controls">
          <button type="button" className="secondary" disabled={!validTrim || busy} onClick={() => {
            if (sourceVideo.current) sourceVideo.current.currentTime = trimMs / 1000;
          }}>Go to trim start</button>
          <button type="button" className="secondary" disabled={sourceDuration < clipLength || busy} onClick={() => {
            if (sourceVideo.current) setTrimStart(Math.min(maxStart, sourceVideo.current.currentTime).toFixed(3));
          }}>Use playhead as trim start</button>
        </div>}
        <p className="fineprint">{validTrim ? `Import range: ${(trimMs/1000).toFixed(3)}s to ${(trimMs/1000+clipLength).toFixed(3)}s`
          : `Choose a start with at least ${clipLength} seconds of video left.`}</p>
      </div>}
      <button disabled={busy || !footage || !validTrim}>Import MP4</button>
    </form>}
    <p className="notice" role="status">{notice}</p>
    <details className="sceneCard" open>
      <summary>Clip history ({jobs.length})</summary>
      <button type="button" className="secondary" disabled={busy} onClick={() => void run(async () => setJobs(await api(listUrl)))}>Refresh clips</button>
      <ul className="referenceList">{jobs.map(j => <li key={j.id} className="shotCard">
        <p>{j.model_id === "imported-mp4" ? "Imported MP4" : "AI preview"} · {new Date(j.created_at).toLocaleString()} · {j.duration_seconds}s · {j.status}{j.has_source_audio ? " · Original sound retained" : ""}</p>
        {j.error && <p>{j.error}</p>}
        {j.status === "completed" && <div className="controls">
          {j.has_source_audio && <button className="secondary" disabled={busy}
            onClick={() => void run(async () => setAudioPreview(URL.createObjectURL(
              await api("/generations/" + j.id + "/source-audio", {}, true)
            )))}>Listen to original sound</button>}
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
    {audioPreview && <div><audio aria-label="Retained original sound" controls src={audioPreview} />
      <button className="secondary" onClick={() => setAudioPreview(null)}>Close audio preview</button></div>}
    {preview && <div><video className="referencePreview" playsInline controls src={preview} />
      <button className="secondary" onClick={() => setPreview(null)}>Close preview</button></div>}
    <CutPanel onDraftDirty={onDraftDirty} projectId={projectId} clips={jobs.filter(j => j.status === "completed")} />
  </section>;
}
