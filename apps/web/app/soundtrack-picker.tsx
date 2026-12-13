"use client";

import {useEffect, useState, type Dispatch, type SetStateAction} from "react";
import {MAX_CUT_SECONDS} from "./cut-limits";
import {api} from "./session";

type Soundtrack = {id: string; name: string; duration_ms: number};
export type AudioKind = "music" | "dialogue" | "effect";
export type AudioLayerSelection = {key: string; id: string; kind: AudioKind; start: string; volume: number};
const maxBytes = 8 * 1024 * 1024;
const maxLayers = 4;

function newLayer(id: string): AudioLayerSelection {
  return {key:crypto.randomUUID(),id,kind:"music",start:"0",volume:100};
}

export function SoundtrackPicker({projectId, layers, setLayers, onBusy}: {
  projectId: string; layers: AudioLayerSelection[]; setLayers: Dispatch<SetStateAction<AudioLayerSelection[]>>; onBusy: (busy: boolean) => void;
}) {
  const [tracks, setTracks] = useState<Soundtrack[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [name, setName] = useState("");
  const [rights, setRights] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const [preview, setPreview] = useState<{url:string; name:string} | null>(null);
  const path = "/projects/" + projectId + "/soundtracks";
  useEffect(() => {
    let mounted = true;
    api(path).then((items: Soundtrack[]) => {
      if (mounted) setTracks(old => [...old,...items.filter(item => !old.some(value => value.id === item.id))]);
    }).catch(err => {
      if (mounted) setNotice(err instanceof Error ? err.message : "Could not load audio.");
    });
    return () => {mounted = false;};
  }, [path]);
  useEffect(() => () => {if (preview) URL.revokeObjectURL(preview.url);}, [preview]);

  async function request(fn: () => Promise<void>) {
    setBusy(true); onBusy(true); setNotice("");
    try {await fn();} catch (err) {setNotice(err instanceof Error ? err.message : "Audio request failed.");}
    finally {setBusy(false); onBusy(false);}
  }
  function update(key: string, change: Partial<AudioLayerSelection>) {
    setLayers(old => old.map(layer => layer.key === key ? {...layer,...change} : layer));
  }

  return <details className="sceneCard"><summary>Audio timeline</summary>
    <p className="fineprint">Layer up to four private WAV clips. Each has its own start time and volume. Upload 16-bit PCM WAV files up to 8 MB and 60 seconds.</p>
    <form onSubmit={e => {
      e.preventDefault();
      if (!file || !rights) return;
      const form = e.currentTarget;
      void request(async () => {
        if (file.size > maxBytes) throw new Error("Choose a WAV file up to 8 MB.");
        const track: Soundtrack = await api(path + "?name=" + encodeURIComponent(name.trim()), {
          method: "POST", headers:{"Content-Type":"application/octet-stream"}, body:file,
        });
        setTracks(old => [track,...old.filter(row => row.id !== track.id)]);
        const layer = newLayer(track.id);
        setLayers(old => old.length < maxLayers ? [...old,layer] : old);
        setFile(null); setName(""); setRights(false); form.reset();
        setNotice("Audio uploaded to this project.");
      });
    }}>
      <div className="controls">
        <label>Audio name<input required maxLength={120} value={name} onChange={e=>setName(e.target.value)} /></label>
        <label>WAV file<input required type="file" accept=".wav,audio/wav,audio/x-wav" onChange={e=>setFile(e.target.files?.[0] ?? null)} /></label>
      </div>
      <p><label><span><input type="checkbox" checked={rights} onChange={e=>setRights(e.target.checked)} /> I have permission to use this audio.</span></label></p>
      <button type="submit" className="secondary" disabled={!name.trim() || !file || !rights || busy}>Upload audio</button>
    </form>
    {layers.map((layer,index) => {
      const label = "Layer " + (index + 1);
      return <fieldset className="shotCard" key={layer.key}>
        <legend>{label}</legend>
        <div className="controls">
          <label>Audio file<select aria-label={label + " audio file"} value={layer.id} onChange={e=>update(layer.key,{id:e.target.value})}>
            {!tracks.some(track => track.id === layer.id) && <option value={layer.id}>Saved audio (not in library)</option>}
            {tracks.map(track => <option key={track.id} value={track.id}>{track.name} ({(track.duration_ms/1000).toFixed(2)}s)</option>)}
          </select></label>
          <label>Type<select aria-label={label + " type"} value={layer.kind} onChange={e=>update(layer.key,{kind:e.target.value as AudioKind})}>
            <option value="music">Music</option><option value="dialogue">Dialogue</option><option value="effect">Sound effect</option>
          </select></label>
          <label>Start time (seconds)<input aria-label={label + " start time"} type="number" min={0} max={MAX_CUT_SECONDS - 0.001}
            step={0.001} value={layer.start} onChange={e=>update(layer.key,{start:e.target.value})} /></label>
          <label>Volume ({layer.volume}%)<input aria-label={label + " volume"} type="range" min={0} max={100}
            step={1} value={layer.volume} onChange={e=>update(layer.key,{volume:Number(e.target.value)})} /></label>
        </div>
        <div className="controls">
          <button type="button" className="secondary" disabled={busy || !layer.id} onClick={()=>void request(async()=>{
            const blob = await api(path + "/" + layer.id, {}, true);
            setPreview({url:URL.createObjectURL(blob),name:tracks.find(track => track.id === layer.id)?.name ?? "Audio"});
          })}>Open source preview</button>
          <button type="button" className="secondary" onClick={()=>setLayers(old=>old.filter(item=>item.key!==layer.key))}>Remove {label.toLowerCase()}</button>
        </div>
      </fieldset>;
    })}
    <button type="button" className="secondary" disabled={busy || layers.length>=maxLayers || !tracks.length}
      onClick={()=>{const layer = newLayer(tracks[0].id); setLayers(old=>old.length<maxLayers?[...old,layer]:old);}}>Add audio layer</button>
    {preview && <div><p>{preview.name} (source audio)</p><audio controls src={preview.url} /></div>}
    <p className="notice" role="status">{notice}</p>
  </details>;
}
