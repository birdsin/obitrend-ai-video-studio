import { Workspace } from "./workspace";
import { InstallStudio } from "./install";

const studios = [
  ["African Cinema", "Build realistic African stories, scenes and films.", "🎬"],
  ["Cartoon & Animation", "Create 2D, 3D and family animation.", "🎨"],
  ["International Movies", "Develop original global cinematic stories.", "🌍"],
  ["Football Studio", "Create sports stories, explainers and authorized-footage edits.", "⚽"],
  ["Commercial Video", "Produce adverts, fashion films and product videos.", "✨"],
  ["Image to Video", "Animate your own approved reference images.", "🖼️"],
];

export default function Home() {
  return (
    <main className="shell">
      <header className="topbar">
        <a className="brand" href="#"><span className="brandMark">O</span><span>OBITREND <small>AI VIDEO STUDIO</small></span></a>
        <div className="headerActions"><InstallStudio /><span className="privateLabel">CREATOR STUDIO</span></div>
      </header>

      <section className="hero">
        <p className="eyebrow">YOUR INDEPENDENT FILMMAKING STUDIO</p>
        <h1>Create worlds.<br /><em>Tell bigger stories.</em></h1>
        <p className="intro">Plan African cinema, animation, football stories and original videos in one production workspace.</p>
        <Workspace />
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
      <footer>OBITREND AI VIDEO STUDIO <span>Independent platform · Preview workspace</span></footer>
    </main>
  );
}
