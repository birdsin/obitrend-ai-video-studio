"use client";

import { useEffect, useRef, useState } from "react";
import { api, auth, configured, json, loadSession } from "./session";
import { RenderPanel, type CompletedClip } from "./render-panel";

const studios = [
  ["african_cinema", "African Cinema"], ["animation", "Cartoon & Animation"],
  ["international", "International Movies"], ["football", "Football Studio"],
  ["commercial", "Commercial Video"], ["image_to_video", "Image to Video"],
];
const durations = [[5,"5 seconds"],[10,"10 seconds"],[15,"15 seconds"],[20,"20 seconds"],[30,"30 seconds"],
  [40,"40 seconds"],[50,"50 seconds"],[60,"1 minute"],[300,"5 minutes"],[600,"10 minutes"],
  [1800,"30 minutes"],[3600,"1 hour"],[7200,"2 hours"]];
const formats = [["16:9","Landscape"],["9:16","Portrait"],["1:1","Square"],["4:5","Portrait"]];
const kinds = ["character", "location", "wardrobe", "vehicle", "prop"];
type Reference = {id: string; asset_id: string; kind: string; name: string; locked: boolean};
type Shot = {duration_seconds: number; action: string; dialogue: string; camera: string; reference_ids: string[]; clip_id?: string | null};
type Scene = {title: string; location_id: string | null; shots: Shot[]};
type Screenplay = {project_id: string; title: string; language: string; aspect_ratio: string; target_duration_seconds: number; scenes: Scene[]};
type Project = {id: string; title: string; studio: string; aspect_ratio: string; target_duration_seconds: number; prompt?: string; screenplay?: Screenplay};
type Plan = {shots: {duration_seconds: number}[]};
const shot = (duration_seconds = 12): Shot => ({duration_seconds, action: "", dialogue: "", camera: "", reference_ids: []});
const scene = (shots = [shot()]): Scene => ({title: "Scene 1", location_id: null, shots});

export function Workspace() {
  const [session, setSession] = useState<boolean | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [active, setActive] = useState<Project | null>(null);
  const [revision, setRevision] = useState(0);
  const [title, setTitle] = useState("");
  const [prompt, setPrompt] = useState("");
  const [duration, setDuration] = useState(60);
  const [ratio, setRatio] = useState("16:9");
  const [studio, setStudio] = useState("african_cinema");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [screenplayDirty, setDirty] = useState(false);
  const [cutDirty, setCutDirty] = useState(false);
  const dirty = screenplayDirty || cutDirty;
  const editor = useRef<HTMLElement>(null);

  async function action(fn: () => Promise<void>) {
    setBusy(true); setNotice("");
    try { await fn(); } catch (err) { setNotice(err instanceof Error ? err.message : "Something went wrong."); }
    finally { setBusy(false); }
  }
  useEffect(() => {
    let live = true;
    (async () => {
      try {
        const signedIn = await loadSession();
        if (!live) return;
        setSession(signedIn);
        if (signedIn) {
          const rows = await api("/projects");
          if (live) setProjects(rows);
        }
        } catch (err) {
        if (live) { setSession(s => s ?? false); setNotice(err instanceof Error ? err.message : "Could not start your session."); }
      }
    })();
    return () => {live = false;};
  }, []);
  useEffect(() => {
    if (!dirty) return;
    function warn(event: BeforeUnloadEvent) { event.preventDefault(); }
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);
  function select(row: Project) {
    setDirty(false);
    setCutDirty(false);
    setActive(row);
    setRevision(n => n + 1);
    requestAnimationFrame(() => editor.current?.scrollIntoView({block: "start"}));
  }
  function allowSwitch() { return !dirty || window.confirm("Leave your unsaved project edits?"); }

  return <>
    <form className="composer workform" onSubmit={e => {
      e.preventDefault();
      if (!allowSwitch()) return;
      void action(async () => {
        const row = await api("/projects", json("POST", {title: title.trim(), prompt: prompt.trim(), studio,
          target_duration_seconds: duration, aspect_ratio: ratio}));
        setProjects(old => [row, ...old]); select(row); setNotice("Private draft created.");
        setTitle(""); setPrompt("");
      });
    }}>
      <div className="workheading"><h2>Start a project</h2>
        {configured && session !== null && <button type="button" disabled={busy} onClick={() => {
          if (session && !allowSwitch()) return;
          void action(async () => {
            if (!session) await auth().signinRedirect();
            else { await auth().removeUser(); setSession(false); setProjects([]); setActive(null); setDirty(false); setCutDirty(false); }
          });
        }}>{session ? "Sign out of Studio" : "Sign in"}</button>}
      </div>
      <label>Project title<input required maxLength={160} value={title} onChange={e => setTitle(e.target.value)} /></label>
      <label>Story or video idea<textarea maxLength={12000} value={prompt} onChange={e => setPrompt(e.target.value)} placeholder="Describe your characters, locations and visual style." /></label>
      <div className="controls">
        <label>Studio<select value={studio} onChange={e => setStudio(e.target.value)}>{studios.map(([id,name]) => <option key={id} value={id}>{name}</option>)}</select></label>
        <label>Duration<select value={duration} onChange={e => setDuration(Number(e.target.value))}>{durations.map(([id,name]) => <option key={id} value={id}>{name}</option>)}</select></label>
        <label>Format<select value={ratio} onChange={e => setRatio(e.target.value)}>{formats.map(([id,name]) => <option key={id} value={id}>{id} {name}</option>)}</select></label>
        <button disabled={!session || busy || !title.trim()}>Create private draft</button>
      </div>
      {!configured && <p className="fineprint">Sign-in isn’t configured for this deployment yet.</p>}
      {configured && session === false && <p className="fineprint">Sign in to save and reopen private drafts.</p>}
      <p className="fineprint">Creating a draft does not start a render or charge credits. Other studios share the draft workspace; their specialised generation is not available yet.</p>
      {notice && <p className="notice" role="status">{notice}</p>}
    </form>
    {session && <section className="composer workform workspacePanel" aria-label="Saved projects">
      <div className="workheading"><h2>Saved projects</h2><button type="button" disabled={busy} onClick={() => void action(async () => setProjects(await api("/projects")))}>Refresh</button></div>
      {!projects.length && <p>No saved projects yet.</p>}
      {projects.map(row => <button className="secondary projectRow" type="button" key={row.id} disabled={busy} onClick={() => {
        if (allowSwitch()) void action(async () => select(await api("/projects/" + row.id)));
      }}><strong>{row.title}</strong><span>{row.target_duration_seconds}s · {row.aspect_ratio}</span></button>)}
    </section>}
    {active && session && <section ref={editor} className="composer workform workspacePanel" aria-label="Production workspace">
      <Editor key={active.id + ":" + revision} project={active} setDirty={setDirty} setCutDirty={setCutDirty} />
    </section>}
  </>;
}

function Editor({project, setDirty, setCutDirty}: {project: Project; setDirty: (dirty: boolean) => void; setCutDirty: (dirty: boolean) => void}) {
  const prefix = "/projects/" + project.id;
  const [scenes, setScenes] = useState<Scene[]>(project.screenplay?.scenes ?? [scene()]);
  const [hasSavedScreenplay, setHasSavedScreenplay] = useState(Boolean(project.screenplay));
  const [language, setLanguage] = useState(project.screenplay?.language ?? (project.studio === "african_cinema" ? "Nigerian English and Pidgin" : "English"));
  const [refs, setRefs] = useState<Reference[]>([]);
  const [completedClips, setCompletedClips] = useState<CompletedClip[]>([]);
  const [kind, setKind] = useState("character");
  const [name, setName] = useState("");
  const [file, setFile] = useState<File | null>(null);
  const [pendingAsset, setPendingAsset] = useState<string | null>(null);
  const [preview, setPreview] = useState<{url: string; name: string} | null>(null);
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const status = useRef<HTMLParagraphElement>(null);
  const shotCount = scenes.reduce((n, s) => n + s.shots.length, 0);
  const total = scenes.reduce((sum, s) => sum + s.shots.reduce((a,b) => a + b.duration_seconds, 0), 0);

  async function action(fn: () => Promise<void>) {
    setBusy(true); setNotice("");
    try { await fn(); } catch (err) { setNotice(err instanceof Error ? err.message : "Workspace request failed."); }
    finally { setBusy(false); status.current?.focus({preventScroll: true}); }
  }
  useEffect(() => {
    let live = true;
    api(prefix + "/references").then(r => { if (live) setRefs(r); }).catch(err => { if (live) setNotice(err.message); });
    return () => {live = false;};
  }, [prefix]);
  useEffect(() => () => { if (preview) URL.revokeObjectURL(preview.url); }, [preview]);
  function updateScene(index: number, value: Scene) {
    setScenes(old => old.map((s,i) => i === index ? value : s)); setDirty(true);
  }

  return <><h2>{project.title}</h2>
    <p className="fineprint">{project.target_duration_seconds}s · {project.aspect_ratio} · Draft workspace</p>
    {project.prompt && <p className="story">{project.prompt}</p>}
    <h3>Reference library</h3>
    <form onSubmit={e => {
      e.preventDefault();
      if ((!file && !pendingAsset) || !name.trim()) return;
      void action(async () => {
        let assetId = pendingAsset;
        if (!assetId && file) {
          if (file.size > 10 * 1024 * 1024) throw new Error("Use a PNG or JPEG up to 10 MB.");
          const uploaded = await api(prefix + "/media", {method: "POST", headers: {"Content-Type": "application/octet-stream"}, body: file});
          assetId = uploaded.id;
          setPendingAsset(assetId);
        }
        const ref = await api(prefix + "/references", json("POST", {asset_id: assetId, kind, name: name.trim(), locked: true}));
        setRefs(old => [...old, ref]); setFile(null); setPendingAsset(null); setName("");
        if (input.current) input.current.value = "";
        setNotice("Reference saved and locked in this project.");
      });
    }}>
      <div className="controls">
        <label>Type<select value={kind} onChange={e => setKind(e.target.value)}>{kinds.map(x => <option key={x}>{x}</option>)}</select></label>
        <label>Reference name<input required maxLength={120} value={name} onChange={e => setName(e.target.value)} /></label>
        <label>PNG or JPEG<input ref={input} required={!pendingAsset} type="file" accept="image/png,image/jpeg" onChange={e => {setFile(e.target.files?.[0] ?? null); setPendingAsset(null);}} /></label>
        <button disabled={busy}>{pendingAsset ? "Retry reference save" : "Upload & lock"}</button>
      </div>
    </form>
    <ul className="referenceList">{refs.map(ref => <li key={ref.id}>
      <button type="button" className="secondary" disabled={busy} onClick={() => void action(async () => {
        const blob = await api(prefix + "/media/" + ref.asset_id, {}, true);
        setPreview({url: URL.createObjectURL(blob), name: ref.name});
      })}>{ref.name} · {ref.kind}{ref.locked ? " · locked" : ""}</button>
    </li>)}</ul>
    {preview && <figure><img className="referencePreview" src={preview.url} alt={preview.name} /><figcaption>{preview.name} <button className="secondary" onClick={() => setPreview(null)}>Close image</button></figcaption></figure>}
    <h3>Screenplay and shot list</h3>
    <p>Planned runtime: {total}s / {project.target_duration_seconds}s</p>
    <div className="controls">
      <label>Dialogue language<input maxLength={120} value={language} onChange={e => {setLanguage(e.target.value); setDirty(true);}} /></label>
      <button type="button" className="secondary" disabled={busy} onClick={() => {
        if (scenes.some(s => s.shots.some(x => x.action.trim() || x.dialogue.trim() || x.camera.trim() || x.reference_ids.length || x.clip_id)) &&
            !window.confirm("Replace your current shot list with a blank 12-second plan?")) return;
        void action(async () => {
          const p: Plan = await api("/projects/plan", json("POST", {duration_seconds: project.target_duration_seconds, shot_seconds: 12}));
          setScenes([scene(p.shots.map(x => shot(x.duration_seconds)))]); setDirty(true);
          setNotice("Timing planned. Add the action for each shot before saving.");
        });
      }}>Plan 12-second shots</button>
    </div>
    <form onSubmit={e => {
      e.preventDefault();
      void action(async () => {
        if (total !== project.target_duration_seconds) throw new Error("Shot durations must add up to the project runtime.");
        if (scenes.some(s => !s.title.trim() || s.shots.some(x => !x.action.trim())))
          throw new Error("Give every scene a title and every shot an action.");
        await api(prefix + "/screenplay", json("PUT", {project_id: project.id, title: project.title,
          language, aspect_ratio: project.aspect_ratio, target_duration_seconds: project.target_duration_seconds, scenes}));
        setHasSavedScreenplay(true);
        setDirty(false); setNotice("Screenplay saved. Reopening this project restores the shot order and references.");
      });
    }}>
      <fieldset disabled={busy} className="shotEditor">
      {scenes.map((s, si) => {
        function updateShot(index: number, value: Shot) {
          updateScene(si, {...s, shots: s.shots.map((x,i) => i === index ? value : x)});
        }
        return <details key={si} className="sceneCard" open={si === 0}>
          <summary>Scene {si + 1}: {s.title} ({s.shots.length} shots)</summary>
          <div className="controls">
            <label>Scene title<input required maxLength={160} value={s.title} onChange={e => updateScene(si, {...s, title: e.target.value})} /></label>
            <label>Location<select value={s.location_id ?? ""} onChange={e => updateScene(si, {...s, location_id: e.target.value || null})}>
              <option value="">None assigned</option>{refs.filter(r => r.kind === "location").map(r => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select></label>
            {scenes.length > 1 && <button type="button" className="secondary" onClick={() => {
              if (window.confirm("Remove this scene and its shots?")) {setScenes(old => old.filter((_,i) => i !== si)); setDirty(true);}
            }}>Remove scene</button>}
          </div>
          {s.shots.map((x, xi) => <details className="shotCard" key={xi} open={xi === 0}>
            <summary>Shot {xi + 1} · {x.duration_seconds}s</summary>
            <label>Duration (seconds)<input type="number" min={1} max={60} value={x.duration_seconds} onChange={e => updateShot(xi, {...x, duration_seconds: Number(e.target.value)})} /></label>
            <label>Action<textarea maxLength={8000} value={x.action} onChange={e => updateShot(xi, {...x, action: e.target.value})} /></label>
            <label>Dialogue<textarea maxLength={4000} value={x.dialogue} onChange={e => updateShot(xi, {...x, dialogue: e.target.value})} /></label>
            <label>Camera<input maxLength={1000} value={x.camera} onChange={e => updateShot(xi, {...x, camera: e.target.value})} /></label>
            <label>Selected preview clip<select aria-label={`Scene ${si + 1}, shot ${xi + 1} preview clip`}
              value={x.clip_id ?? ""} onChange={e => updateShot(xi, {...x, clip_id: e.target.value || null})}>
              <option value="">No preview assigned</option>
              {x.clip_id && !completedClips.some(c => c.id === x.clip_id) &&
                <option value={x.clip_id}>Saved preview · {x.clip_id.slice(0, 8)}</option>}
              {completedClips.map(c => <option key={c.id} value={c.id}>
                {c.model_id === "imported-mp4" ? "Imported MP4" : "AI preview"} · {new Date(c.created_at).toLocaleString()} · {c.duration_seconds}s · {c.id.slice(0, 8)}
              </option>)}
            </select></label>
            <div className="refChecks">{refs.map(r => <label key={r.id}><input type="checkbox" checked={x.reference_ids.includes(r.id)} onChange={e => updateShot(xi, {...x, reference_ids: e.target.checked ? [...x.reference_ids, r.id] : x.reference_ids.filter(id => id !== r.id)})} />{r.name}</label>)}</div>
            {s.shots.length > 1 && <button type="button" className="secondary" onClick={() => updateScene(si, {...s, shots: s.shots.filter((_,i) => i !== xi)})}>Remove shot</button>}
          </details>)}
          <button type="button" className="secondary" disabled={shotCount >= 600} onClick={() => updateScene(si, {...s, shots: [...s.shots, shot()]})}>Add shot</button>
        </details>;
      })}
      <div className="controls">
        <button type="button" className="secondary" disabled={shotCount >= 600} onClick={() => {setScenes([...scenes, {...scene(), title: "Scene " + (scenes.length + 1)}]); setDirty(true);}}>Add scene</button>
        <button>Save screenplay</button>
      </div></fieldset>
    </form>
    <section aria-label="Subtitle downloads">
      <h3>Subtitles</h3>
      <p className="fineprint">Download the dialogue from the last saved screenplay without translation.
        Screenplay timing uses planned shot lengths. Preview timing follows the saved shot order using the actual length of each available clip.
        Neither option syncs to recorded speech.</p>
      <div className="controls">
        {(["screenplay", "preview"] as const).map(timeline => (
          <button type="button" className="secondary" key={timeline} disabled={busy || !hasSavedScreenplay}
            onClick={() => void action(async () => {
              const blob = await api(prefix + "/subtitles.srt?timeline=" + timeline, {}, true);
              const url = URL.createObjectURL(blob);
              const link = document.createElement("a");
              link.href = url;
              link.download = "obitrend-" + timeline + ".srt";
              link.click();
              setTimeout(() => URL.revokeObjectURL(url), 60000);
              setNotice("Subtitle download started.");
            })}>
            {timeline === "screenplay" ? "Download screenplay SRT" : "Download saved preview SRT"}
          </button>
        ))}
      </div>
    </section>
    <p ref={status} className="notice" tabIndex={-1} role="status">{notice}</p>
    <p className="fineprint">Clips run five or ten seconds. Assigning one does not change the planned shot length. Save the screenplay to keep the selections.</p>
    <p className="fineprint">Locked references are saved with the shot plan. Visual consistency still depends on the rendering model.</p>
    <RenderPanel projectId={project.id} ratio={project.aspect_ratio} idea={project.prompt ?? ""} refs={refs} onCompletedChange={setCompletedClips} onDraftDirty={setCutDirty} />
  </>;
}
