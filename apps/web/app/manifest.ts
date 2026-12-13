import type { MetadataRoute } from "next";
export default function manifest(): MetadataRoute.Manifest {
 return {name:"OBITREND AI Video Studio",short_name:"OBITREND Studio",description:"AI film production workspace",start_url:"/",scope:"/",display:"standalone",background_color:"#050507",theme_color:"#050507",icons:[{src:"/android-icon.png",sizes:"512x512",type:"image/png",purpose:"any"},{src:"/studio-icon.svg",sizes:"any",type:"image/svg+xml",purpose:"any"}]};
}
