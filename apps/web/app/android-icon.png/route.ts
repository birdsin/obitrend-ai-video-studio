import { ImageResponse } from "next/og";
import { createElement as h } from "react";
export const dynamic = "force-static";
export function GET() {
 return new ImageResponse(
  h("div",{style:{width:"100%",height:"100%",display:"flex",alignItems:"center",justifyContent:"center",background:"#050507"}},
   h("svg",{width:512,height:512,viewBox:"0 0 512 512"},
    h("rect",{x:90,y:150,width:332,height:230,rx:30,fill:"none",stroke:"#d4af37",strokeWidth:18}),
    h("path",{d:"M90 205h332M110 150l55-65h290l-55 65M205 85l-55 65m155-65-55 65m155-65-55 65",fill:"none",stroke:"#d4af37",strokeWidth:16}),
    h("path",{d:"m220 240 100 55-100 55z",fill:"#d4af37"}))),
  {width:512,height:512}
 );
}
