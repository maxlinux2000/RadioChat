/* Agenda: estaciones directas, y colgando de cada una las que se alcanzan por ella. */
"use strict";
const Agenda=(()=>{
const NOTA=60;let caja,o,pend=false;
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const q=n=>caja.querySelector(`[data-a=${n}]`),plano=s=>(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
function ficha(c,padre){const f=el("div","a-fila"),d=el("div","a-datos"),n=el("div","a-nom"),b=el("button","ind",c.indicativo),i=el("input","a-nota");
 b.title=_("Abrir conversación");b.onclick=()=>{cierra();o.abre(c.indicativo)};n.append(b);
 i.value=c.nota||"";i.placeholder=_("Añadir nota");i.maxLength=NOTA;i.setAttribute("aria-label",_("Nota de {e}",{e:c.indicativo}));i.dataset.i=c.indicativo;i.dataset.p=padre||"";
 i.onkeydown=e=>{if(e.key==="Enter")i.blur();if(e.key==="Escape"){e.stopPropagation();i.value=c.nota||"";i.blur()}};
 i.onblur=()=>{const v=i.value.trim();if(v!==(c.nota||"")){if(o.manda({o:"nota",indicativo:c.indicativo,nota:v}))c.nota=v;else i.value=c.nota||""}if(pend)setTimeout(pinta)};
 n.append(i);const t=[o.sitio(c)];
 if(padre){const s=c.vias.find(v=>v[0]===padre)[1],otras=c.vias.filter(v=>v[0]!==padre).map(v=>v[0]);if(s>1)t.push(_("{n} intermediarios",{n:s}));
  if(c.directa)t.push(_("también directa"));if(otras.length)t.push(_("también por {e}",{e:otras.join(", ")}))}
 else if(c.directa){t.push(_("oída {cuando}",{cuando:o.hace(c.oido)}));if(c.snr!=null)t.push(_("señal {n} dB",{n:o.db(c.snr)}));if(o.varios)t.push(o.red(c.red))}
 else{const u=Math.max(c.oido||0,c.sabida||0);t.push(!u?_("añadida a mano"):(c.oido||0)>=(c.sabida||0)?_("oída {cuando}",{cuando:o.hace(u)}):_("por {e}",{e:c.por})+" "+o.hace(u))}
 d.append(n,el("p","",t.join(" · ")));f.append(d);
 if(c.localizador){const m=el("button","a-ac",_("Mapa"));m.setAttribute("aria-label",_("Ver {e} en el mapa",{e:c.indicativo}));m.onclick=()=>o.mapa(c.indicativo);f.append(m)}
 if(!padre&&!c.directa){const m=el("button","a-ac",_("Quitar"));m.setAttribute("aria-label",_("Quitar {e} de la agenda",{e:c.indicativo}));m.onclick=()=>o.manda({o:"olvida",indicativo:c.indicativo});f.append(m)}
 return f}
function pinta(){if(!caja||caja.hidden)return;const act=document.activeElement;if(act?.classList.contains("a-nota")){pend=true;return}pend=false;
 const L=q("lista"),arriba=L.scrollTop,todas=o.estaciones(),t=q("busca").value.trim(),p=plano(t),pasa=c=>!p||plano(c.indicativo).includes(p)||plano(c.nota).includes(p);
 const nom=(a,b)=>a.indicativo.localeCompare(b.indicativo),dir=todas.filter(c=>c.directa).sort((a,b)=>b.snr-a.snr||nom(a,b)),ind=todas.filter(c=>!c.directa&&c.vias.length),sin=todas.filter(c=>!c.directa&&!c.vias.length).sort((a,b)=>Math.max(b.oido||0,b.sabida||0)-Math.max(a.oido||0,a.sabida||0)||nom(a,b));
 q("resumen").textContent=[dir.length===1?_("1 directa"):_("{n} directas",{n:dir.length}),ind.length===1?_("1 indirecta"):_("{n} indirectas",{n:ind.length}),_("{n} sin conexión ahora",{n:sin.length})].join(" · ");L.textContent="";
 const grupos=dir.map(c=>{const h=todas.filter(x=>x.vias.some(v=>v[0]===c.indicativo)).sort((a,b)=>a.vias.find(v=>v[0]===c.indicativo)[1]-b.vias.find(v=>v[0]===c.indicativo)[1]||nom(a,b));return[c,pasa(c)?h:h.filter(pasa)]}).filter(([c,h])=>pasa(c)||h.length);
 if(grupos.length)L.append(el("h2","",_("Conexión directa")));
 for(const[c,h]of grupos){const g=el("section","a-grupo");g.append(ficha(c));if(h.length){const s=el("div","a-hijas");s.append(el("p","a-por",_("A través de {e}",{e:c.indicativo})),...h.map(x=>{const f=ficha(x,c.indicativo);if(x.directa)f.classList.add("a-rep");return f}));g.append(s)}L.append(g)}
 const s=sin.filter(pasa);if(s.length){L.append(el("h2","",_("Sin conexión ahora")));const g=el("section","a-grupo a-sin");g.append(...s.map(c=>ficha(c)));L.append(g)}
 const x=t.toUpperCase(),nueva=o.valida(x)&&!todas.some(c=>c.indicativo===x);q("nueva").hidden=!nueva;q("nueva").textContent=_("Añadir {e}",{e:x});
 if(!L.children.length)L.append(el("p","vacio",nueva?_("No está en la agenda."):t?_("Nada coincide. Escribe un nombre completo para añadirlo."):_("Aún no se ha oído a nadie. Las estaciones aparecerán aquí solas.")));L.scrollTop=arriba}
function monta(){caja=el("div");caja.id="agenda";caja.hidden=true;caja.setAttribute("role","dialog");caja.setAttribute("aria-label",_("Agenda"));
 caja.innerHTML=`<header><div><h1>Agenda</h1><p data-a="resumen"></p></div><button data-a="mapa">Ver en el mapa</button><button data-a="cierra">Cerrar</button></header>
 <div class="a-bus"><input data-a="busca" type="search" placeholder="Buscar por nombre o nota, o añadir una estación" aria-label="Buscar por nombre o nota, o añadir una estación" autocomplete="off" spellcheck="false"><button data-a="nueva" class="fuerte" hidden></button></div>
 <div data-a="lista" class="a-lista"></div><p class="a-pie">Las notas se quedan en este ordenador: no se transmiten.</p>`;Idioma.html(caja);document.body.append(caja);
 q("cierra").onclick=cierra;q("mapa").onclick=()=>o.mapa();q("busca").oninput=pinta;
 q("busca").onkeydown=e=>{if(e.key==="Enter"&&!q("nueva").hidden)q("nueva").click()};
 q("nueva").onclick=()=>{o.manda({o:"nota",indicativo:q("busca").value,nota:""})};
 caja.onkeydown=e=>{if(e.key==="Escape")cierra()}}
function cierra(){if(!caja||caja.hidden)return;const a=document.activeElement;if(caja.contains(a))a.blur();caja.hidden=true;document.getElementById("ver-agenda").focus()}
/* op: estaciones(), manda(orden), abre(nombre), mapa(nombre?), hace(t), km(c), red(clave), varios, valida(nombre) */
function abre(op){if(!caja)monta();o=op;caja.hidden=false;pinta();if(innerWidth>620)q("busca").focus()}
return{abre,cierra,pinta}})();
