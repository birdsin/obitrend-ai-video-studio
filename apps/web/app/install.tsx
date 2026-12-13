"use client";

import {useEffect, useState} from "react";

type InstallEvent = Event & {
  prompt: () => Promise<void>;
  userChoice: Promise<{outcome: "accepted" | "dismissed"}>;
};

export function InstallStudio() {
  const [ready, setReady] = useState<InstallEvent | null>(null);
  useEffect(() => {
    if ("serviceWorker" in navigator && window.isSecureContext && process.env.NODE_ENV === "production") {
      navigator.serviceWorker.register("/studio-sw.js").catch(() => { /* Install remains browser-controlled. */ });
    }
    const onPrompt = (event: Event) => {event.preventDefault(); setReady(event as InstallEvent);};
    window.addEventListener("beforeinstallprompt", onPrompt);
    return () => window.removeEventListener("beforeinstallprompt", onPrompt);
  }, []);
  if (!ready) return null;
  return <button className="secondary" onClick={() => {
    const event = ready;
    setReady(null);
    void event.prompt().then(() => event.userChoice).catch(() => {});
  }}>Install Studio</button>;
}
