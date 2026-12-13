import type { MetadataRoute } from "next";

export default function manifest(): MetadataRoute.Manifest {
  return {
    id: "/", name: "OBITREND AI Video Studio", short_name: "OBITREND Studio",
    description: "Plan films and manage private OBITREND projects.",
    start_url: "/", scope: "/", display: "standalone",
    orientation: "any", background_color: "#09090b", theme_color: "#09090b",
    icons: [
      {src: "/studio-192.png", sizes: "192x192", type: "image/png", purpose: "any"},
      {src: "/studio-512.png", sizes: "512x512", type: "image/png", purpose: "any"},
      {src: "/studio-512.png", sizes: "512x512", type: "image/png", purpose: "maskable"},
    ],
  };
}
