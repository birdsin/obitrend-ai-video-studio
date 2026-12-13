"use client";

import { useState } from "react";
import AuthWorkspace from "./auth-workspace";

const studios = [
  ["African Cinema", "Build realistic African stories, scenes and films.", "🎬"],
  ["Cartoon & Animation", "Create 2D, 3D and family animation.", "🎨"],
  ["International Movies", "Develop original global cinematic stories.", "🌍"],
  ["Football Studio", "Create sports stories, explainers and authorized-footage edits.", "⚽"],
  ["Commercial Video", "Produce adverts, fashion films and product videos.", "✨"],
  ["Image to Video", "Animate your own approved reference images.", "🖼️"],
];

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [duration, setDuration] = useState("10 seconds");
  const [ratio, setRatio] = useState("16:9 Landscape");
  const [notice, setNotice] = useState("");

  const [shots, setShots] = useState<{number:number; start_seconds:number; duration_seconds:number}[]>([]);
  const [busy, setBusy] = useState(false);

  async function createProject() {
    if (!prompt.trim()) {
      setNotice("Describe your story or video idea first.");
      return;
    }
    setBusy(true);
    setShots([]);
    try {
      const base = process.env.NEXT_PUBLIC_API_URL || "";
      const seconds = parseInt(duration, 10) * (duration.includes("minute") ? 60 : 1);
      const response = await fetch(base + "/api/projects/plan", {
        method: "POST",
        headers: {"Content-Type": "application/json"},
        body: JSON.stringify({duration_seconds: seconds, shot_seconds: 12})
      });
      if (!response.ok) throw new Error("Planning service unavailable");
      const data = await response.json();
      setShots(data.shots);
      setNotice("Timing plan ready. Sign-in and project saving are not connected yet. No video generation started.");
    } catch {
      setNotice("Unable to reach the planning service. Check the API configuration.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="#"><span className="brandMark">O</span><span>OBITREND <small>AI VIDEO STUDIO</small></span></a>
        <span className="privateLabel">CREATOR STUDIO</span>
      </header>

      <section className="hero">
        <p className="eyebrow">YOUR INDEPENDENT FILMMAKING STUDIO</p>
        <h1>Create worlds.<br /><em>Tell bigger stories.</em></h1>
        <p className="intro">Plan African cinema, animation, football stories and original videos in one production workspace.</p>
        <div className="composer">
          <label htmlFor="idea">What do you want to create?</label>
          <textarea id="idea" value={prompt} onChange={e => setPrompt(e.target.value)}
            placeholder="Describe your story, characters, location, action and visual style..." />
          <div className="controls">
            <label>Duration<select value={duration} onChange={e => setDuration(e.target.value)}>
              {["5 seconds","10 seconds","15 seconds","20 seconds","30 seconds","40 seconds","50 seconds","60 seconds","1 minute","5 minutes","10 minutes","30 minutes","60 minutes","120 minutes"].map(x => <option key={x}>{x}</option>)}
            </select></label>
            <label>Format<select value={ratio} onChange={e => setRatio(e.target.value)}>
              {["16:9 Landscape","9:16 Portrait","1:1 Square","4:5 Portrait"].map(x => <option key={x}>{x}</option>)}
            </select></label>
            <button disabled={busy} onClick={createProject}>{busy ? "Planning…" : "Plan shots ↗"}</button>
          </div>
          {notice && <p className="notice" role="status">{notice}</p>}
          {shots.length > 0 && <section aria-label="Shot timing plan"><h3>{shots.length} planned shots · {ratio}</h3><div style={{maxHeight: 320, overflowY: "auto"}}>{shots.map(s => <p key={s.number}>Shot {String(s.number).padStart(3,"0")} · {s.start_seconds}s–{s.start_seconds+s.duration_seconds}s · {s.duration_seconds}s</p>)}</div></section>}
          <p className="fineprint">Duration is a target final length. Long films will be planned and rendered as scenes and shots.</p>
        </div>
      </section>

      <section className="section">
        <div className="sectionHead"><div><p className="eyebrow">ONE PLATFORM · MANY POSSIBILITIES</p><h2>Choose your studio</h2></div><span className="tag">African Cinema first</span></div>
        <div className="studioGrid">
          {studios.map(([name, desc, icon], i) => <article className={`studioCard ${i === 0 ? "featured" : ""}`} key={name}>
            <span className="studioIcon">{icon}</span><h3>{name}</h3><p>{desc}</p>
            <span className="cardFoot">{i === 0 ? "FIRST RELEASE" : "PLANNED STUDIO"} ↗</span>
          </article>)}
        </div>
      </section>

      <section className="section lower">
        <p className="eyebrow">THE PRODUCTION WORKSPACE</p>
        <h2>From screenplay to final cut.</h2>
        <div className="steps">
          {["Story & screenplay","Cast & locations","Scenes & shot list","AI generation","Continuity review","Edit & export"].map((s, i) => <div key={s}><b>0{i+1}</b><span>{s}</span></div>)}
        </div>
      </section>
      <AuthWorkspace/>
      <footer>OBITREND AI VIDEO STUDIO <span>Independent platform · Foundation release</span></footer>
    </main>
  );
}
