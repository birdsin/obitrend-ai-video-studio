"use client";
import {useEffect} from "react";
export default function RegisterWorker(){
 useEffect(()=>{
  if(process.env.NODE_ENV==="production"&&window.isSecureContext&&"serviceWorker" in navigator){
   navigator.serviceWorker.register("/sw.js",{scope:"/"}).catch(()=>console.warn("Studio service worker registration failed"));
  }
 },[]);
 return null;
}
