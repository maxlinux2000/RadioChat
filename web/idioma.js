/* Idioma de la página. El español es el original y la clave de cada traducción (TEXTOS llega de /web/textos.js). */
"use strict";
const Idioma=(()=>{const N={es:["Español","es-ES"],en:["English","en-GB"],fr:["Français","fr-FR"],it:["Italiano","it-IT"],de:["Deutsch","de-DE"]};let i;
try{i=localStorage.idioma}catch{}
if(!N[i])i=(navigator.languages||[navigator.language||"es"]).map(x=>x.slice(0,2).toLowerCase()).find(x=>N[x])||"en";
const T=TEXTOS[i]||{},loc=N[i][1];document.documentElement.lang=loc;
const t=(k,d)=>{const s=T[k]??k;return d?s.replace(/\{(\w+)\}/g,(m,n)=>{const v=d[n];return v==null?m:typeof v==="number"&&!Number.isInteger(v)?v.toLocaleString(loc):v}):s};
/* Traduce lo que ya está escrito en el HTML */
function html(r){const w=document.createTreeWalker(r,NodeFilter.SHOW_TEXT);for(let n;n=w.nextNode();){const x=n.data.trim();if(T[x]&&!/^(SCRIPT|STYLE)$/.test(n.parentNode.nodeName))n.data=n.data.replace(x,()=>T[x])}
 for(const e of[r,...r.querySelectorAll("*")])for(const a of["title","placeholder","aria-label"]){const x=e.getAttribute(a);if(x&&T[x])e.setAttribute(a,T[x])}}
return{t,html,loc,es:()=>i,nombres:Object.entries(N).map(([k,v])=>[k,v[0]]),indice:Object.keys(N).indexOf(i),
 elige(x){try{localStorage.idioma=x}catch{}location.reload()}}})();
const _=Idioma.t;
