/* Barra de la derecha con lo que pasa en JS8Call sin que nadie escriba: quién contesta al heartbeat, quién pregunta algo y qué se le ha contestado.
   Plegada es solo una tira con la cuenta de lo nuevo. Los mensajes escritos a mano van a las conversaciones, como siempre */
const Actividad=(()=>{
let o={},v=[],abierta=false,hay=false,todo=false,visto=0;
const $=i=>document.getElementById(i),lee=k=>{try{return localStorage[k+location.pathname]}catch{}},pon=(k,x)=>{try{localStorage[k+location.pathname]=x}catch{}};
const suena=m=>["teoye","pide","responde"].includes(m.tipo),mia=m=>m.tipo!=="latido"&&!(m.tipo==="contestas"&&m.texto.startsWith("HEARTBEAT"));
const db=n=>(n>0?"+":"")+n;
function frase(m){switch(m.tipo){
 case"heartbeat":return _("Has enviado un heartbeat");
 case"cq":return _("Has enviado un CQ");
 case"latido":return _("Heartbeat")+(m.texto?" · "+m.texto:"");
 case"teoye":return _("Contesta a tu heartbeat: te recibe a {n} dB",{n:db(m.num)});
 case"pide":return _("Te pide {t}",{t:m.texto});
 case"responde":return _("Responde {t}",{t:m.texto});
 default:return m.texto.startsWith("HEARTBEAT")?_("Contestas a su heartbeat: lo recibes a {n} dB",{n:(/SNR ([+-]\d+)/.exec(m.texto)||[])[1]||"?"}):_("Le has contestado {t}",{t:m.texto})}}
const nuevas=()=>v.filter(m=>suena(m)&&m.n>visto).length;
function leido(){const n=v.length?v[v.length-1].n:0;if(n!==visto){visto=n;pon("act-visto",n)}}
function linea(m){const propia=m.tipo==="heartbeat"||m.tipo==="cq",b=document.createElement(propia?"div":"button"),c=document.createElement("span"),t=document.createElement("span"),p=document.createElement("p");
 b.className="act-l "+m.tipo;c.className="act-h";c.textContent=o.cuando(m.hora);if(!propia){t.className="ind";t.textContent=m.de;b.type="button";b.dataset.i=m.de;b.title=_("Abrir la conversación con {e}",{e:m.de})}else{t.textContent=frase(m)}
 b.append(t,c);if(!propia){p.textContent=frase(m);b.append(p)}if(m.snr!=null&&m.tipo!=="contestas"){const s=document.createElement("small");s.textContent=_("tú recibes su señal a {n} dB",{n:db(Math.round(m.snr))});b.append(s)}return b}
function pinta(){const b=document.body;b.classList.toggle("con-act",hay);b.classList.toggle("act-abierta",hay&&abierta);$("act").hidden=!hay;$("ver-act").hidden=!hay;$("act-c").hidden=!abierta;
 if(!hay)return;if(abierta&&!document.hidden)leido();const n=nuevas(),x=$("act-tira");x.setAttribute("aria-expanded",abierta);x.title=abierta?_("Plegar la actividad"):_("Ver la actividad de JS8Call");x.setAttribute("aria-label",x.title+(n?" ("+n+")":""));
 for(const g of document.querySelectorAll(".act-n")){g.textContent=n>99?"99+":n;g.hidden=!n}
 if(!abierta)return;document.querySelectorAll("[data-act]").forEach(b=>b.setAttribute("aria-checked",(b.dataset.act==="todo")===todo));
 const l=$("act-lista"),y=l.scrollTop,foco=l.contains(document.activeElement)&&[...l.children].indexOf(document.activeElement),w=v.filter(m=>todo||mia(m)).reverse();
 l.replaceChildren(...w.map(linea));if(!w.length){const p=document.createElement("p");p.className="vacio";p.textContent=_("Aquí saldrá quién contesta a tu heartbeat y quién te pregunta algo.");l.append(p)}
 l.scrollTop=y;if(foco!==false&&foco>=0)l.children[foco]?.focus()}
function abre(x){abierta=x;pon("act-abierta",x?1:"");if(x)o.alAbrir();pinta();if(!x)$("act-tira").focus()}
function empieza(x){o=x;abierta=lee("act-abierta")==="1"&&innerWidth>1020;visto=+lee("act-visto")||0;$("act-tira").onclick=()=>abre(!abierta);$("ver-act").onclick=()=>abre(!abierta);$("act-cierra").onclick=()=>abre(false);
 $("act-filtro").onclick=e=>{const t=e.target.dataset.act;if(t){todo=t==="todo";$("act-lista").scrollTop=0;pinta()}};
 $("act-lista").onclick=e=>{const i=e.target.closest("[data-i]")?.dataset.i;if(!i)return;if(innerWidth<=1020)abre(false);o.abre(i)};
 $("act").onkeydown=e=>{if(e.key==="Escape"&&abierta)abre(false)};document.addEventListener("visibilitychange",()=>{if(abierta)pinta()})}
return{empieza,carga(x){v=x||[];if(v.length&&visto>v[v.length-1].n)visto=0;pinta()},llega(m){v.push(m);if(v.length>300)v.shift();pinta()},hay(x){if(x!==hay){hay=x;pinta()}},pliega(){if(abierta){abierta=false;pinta()}}}})();
