"use client";

import {useEffect, useState} from "react";
import {api} from "./session";

type Soundtrack = {id: string; name: string; duration_ms: number};
export type SoundtrackSelection = {id: string; start: string; volume: number};
const maxBytes = 8 * 1024 * 1024;

export function SoundtrackPicker({projectId, value, onChange}: {
  projectId: string; value: SoundtrackSelection; onChange: (value: SoundtrackSelection) => void;
}) {
  const [tracks, setTracks] = useState<Soundtrack[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [rights, setRights] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [preview, setPreview] = useState<string | null>(null);
  const path = "/projects/" + projectId + "/soundtracks";
  useEffect(() => {
    let mounted = true;
    api(path).then((items: Soundtrack[]) => {
      if (mounted) setTracks(old => [...old, ...items.filter(item => !old.some(value => value.id === item.id))]);
    }).catch(err => {
      if (mounted) setNotice(err instanceof Error ? err.message : "Could not load soundtracks.");
    });
    return () => {mounted = false;};
  }, [path]);
  useEffect(() => () => {if (preview) URL.revokeObjectURL(preview);}, [preview]);

  async function request(fn: () => Promise<void>) {
    setBusy(true); setNotice("");
    try {await fn();} catch (err) {setNotice(err instanceof Error ? err.message : "Soundtrack request failed.");}
    finally {setBusy(false);}
  }
  return <details className="sceneCard"><summary>Optional soundtrack</summary>
    <p className="fineprint">Upload one 16-bit PCM WAV, up to 8 MB and 60 seconds. Add it to the preview cut without starting an AI render.</p>
    <form onSubmit={e => {
      e.preventDefault();
      if (!file || !rights) return;
      const input = e.currentTarget;
      void request(async () => {
        if (file.size > maxBytes) throw new Error("Choose a WAV file up to 8 MB.");
        const track: Soundtrack = await api(path + "?name=" + encodeURIComponent(name.trim()), {
          method: "POST", headers:{"Content-Type":"application/octet-stream"}, body:file,
        });
        setTracks(old => [track,...old.filter(row => row.id !== track.id)]);
        onChange({...value,id:track.id}); setPreview(null);
        setFile(null); setName(""); setRights(false); input.reset();
        setNotice("Soundtrack uploaded and selected.");
      });
    }}>
      <div className="controls">
        <label>Soundtrack name<input required maxLength={120} value={name} onChange={e=>setName(e.target.value)} /></label>
        <label>WAV file<input required type="file" accept=".wav,audio/wav,audio/x-wav" onChange={e=>setFile(e.target.files?.[0] ?? null)} /></label>
      </div>
      <p><label><span><input type="checkbox" checked={rights} onChange={e=>setRights(e.target.checked)} /> I have permission to use this audio.</span></label></p>
      <button type="submit" className="secondary" disabled={!name.trim() || !file || !rights || busy}>Upload soundtrack</button>
    </form>
    <div className="controls">
      <label>Soundtrack<select aria-label="Soundtrack" disabled={busy} value={value.id} onChange={e=>{
        onChange({...value,id:e.target.value}); setPreview(null);
      }}>
        <option value="">No soundtrack</option>
        {tracks.map(track => <option key={track.id} value={track.id}>{track.name} ({(track.duration_ms/1000).toFixed(2)}s)</option>)}
      </select></label>
      {value.id && <>
        <label>Start time (seconds)<input type="number" min={0} max={119.999} step={0.001} value={value.start}
          onChange={e=>onChange({...value,start:e.target.value})} /></label>
        <label>Volume ({value.volume}%)<input aria-label="Soundtrack volume" type="range" min={0} max={100} step={1}
          value={value.volume} onChange={e=>onChange({...value,volume:Number(e.target.value)})} /></label>
        <button type="button" className="secondary" disabled={busy} onClick={()=>void request(async()=>{
          const blob = await api(path + "/" + value.id, {}, true);
          setPreview(URL.createObjectURL(blob));
        })}>Open audio preview</button>
      </>}
    </div>
    {preview && <audio controls src={preview} />}
    <p className="notice" role="status">{notice}</p>
  </details>;
}
