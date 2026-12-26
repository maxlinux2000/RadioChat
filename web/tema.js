/* Tema claro u oscuro. Se carga antes de pintar para que la página no parpadee. */
"use strict";
const Tema=(()=>{const mq=matchMedia("(prefers-color-scheme:dark)"),R=document.documentElement;let t="auto";
const lee=()=>{try{t=localStorage.tema}catch{}if(!["claro","oscuro"].includes(t))t="auto"};
const pon=()=>{const n=t==="auto"?(mq.matches?"oscuro":"claro"):t;if(R.dataset.tema!==n){R.dataset.tema=n;dispatchEvent(new Event("tema"))}};
lee();pon();mq.addEventListener("change",pon);addEventListener("storage",e=>{if(e.key==="tema"||e.key===null){lee();pon();dispatchEvent(new Event("tema"))}});
return{elegido:()=>t,oscuro:()=>R.dataset.tema==="oscuro",elige(x){t=x;try{localStorage.tema=x}catch{}pon();dispatchEvent(new Event("tema"))}}})();
