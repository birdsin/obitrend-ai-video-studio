"use client";
import {useEffect,useState} from "react";
import ProjectWorkspace from "./project-workspace";
const issuer=process.env.NEXT_PUBLIC_AUTH_ISSUER||"";
const client=process.env.NEXT_PUBLIC_AUTH_CLIENT_ID||"";
const encode=(b:Uint8Array)=>btoa(String.fromCharCode(...Array.from(b))).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"");
async function discovery(){
 const url=new URL(issuer);
 if(url.protocol!=="https:")throw Error("HTTPS identity provider required");
 const r=await fetch(issuer.replace(/\/$/,"")+"/.well-known/openid-configuration");
 if(!r.ok)throw Error("Identity provider unavailable");
 const d=await r.json();
 if(d.issuer!==issuer||new URL(d.authorization_endpoint).protocol!=="https:"||new URL(d.token_endpoint).protocol!=="https:")throw Error("Invalid identity configuration");
 return d;
}
export default function AuthWorkspace(){
 const [token,setToken]=useState("");
 const [notice,setNotice]=useState("");
 const [busy,setBusy]=useState(false);
 useEffect(()=>{
  const q=new URLSearchParams(location.search);
  if(!q.has("code")&&!q.has("error"))return;
  const saved=sessionStorage.getItem("obitrend-oidc");
  sessionStorage.removeItem("obitrend-oidc");
  history.replaceState(null,"",location.pathname);
  if(!saved){setNotice("Sign-in session expired.");return;}
  setBusy(true);
  (async()=>{
   const s=JSON.parse(saved);
   if(q.get("state")!==s.state||!q.get("code"))throw Error("Invalid sign-in response");
   const d=await discovery();
   const r=await fetch(d.token_endpoint,{method:"POST",body:new URLSearchParams({grant_type:"authorization_code",client_id:client,code:q.get("code")!,redirect_uri:s.redirect,code_verifier:s.verifier})});
   if(!r.ok)throw Error("Sign-in failed");
   const data=await r.json();
   if(typeof data.access_token!=="string")throw Error("Missing access token");
   setToken(data.access_token);
  })().catch(()=>setNotice("Sign-in failed. Please try again.")).finally(()=>setBusy(false));
 },[]);
 async function login(){
  setBusy(true);
  try{
   const d=await discovery(), verifier=encode(crypto.getRandomValues(new Uint8Array(32))),state=encode(crypto.getRandomValues(new Uint8Array(32)));
   const challenge=encode(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(verifier))));
   const redirect=location.origin+location.pathname;
   sessionStorage.setItem("obitrend-oidc",JSON.stringify({verifier,state,redirect}));
   const u=new URL(d.authorization_endpoint);
   u.search=new URLSearchParams({client_id:client,response_type:"code",scope:"openid profile",redirect_uri:redirect,state,code_challenge:challenge,code_challenge_method:"S256"}).toString();
   location.assign(u.toString());
  }catch{setNotice("Identity provider not available.");setBusy(false);}
 }
 return <section className="section"><h2>Private production workspace</h2>
 {!issuer||!client?<p>Account provider not configured.</p>:token?<><button onClick={()=>setToken("")}>Clear local session</button><ProjectWorkspace accessToken={token}/></>:<button disabled={busy} onClick={login}>Sign in</button>}
 <p role="status">{notice}</p></section>;
}
