/* Barra de la derecha: el mando a distancia. Arriba, los aparatos a los que se manda; abajo, quién puede mandar a este. */
"use strict";
const Mando=(()=>{
let caja,o,d={mando:"",parado:0,llaves:[]},qr=null,propio=false,borra=null,otros=false;
const el=(t,c,x)=>{const e=document.createElement(t);if(c)e.className=c;if(x!=null)e.textContent=x;return e};
const B=(t,f,c)=>{const b=el("button",c||"",t);b.type="button";b.onclick=f;return b},P=(t,c)=>el("p",c||"nota",t),fila=(...x)=>{const e=el("div","linea");e.append(...x);return e};
const abierto=()=>!!caja&&!caja.hidden;
function crea(){caja=document.getElementById("mando");caja.innerHTML=`<header><h1>Mando a distancia</h1><button type="button" id="mando-cierra">Cerrar</button></header><div class="mando-c"><section id="mando-est"></section>
<form id="mando-nueva" class="tarj"><h2>Añadir un aparato</h2><label><span>Nombre del aparato</span><input name="otro" class="ind" maxlength="9" placeholder="30XYZ123" autocomplete="off" spellcheck="false"><em>El que tiene puesto en su RadioChat.</em></label><div class="linea"><button class="fuerte">Crear clave y QR</button></div><p id="mando-mal" class="mando-p" role="alert" hidden></p>
<details><summary>Ya tengo su clave</summary><label><span>Clave</span><input name="clave" class="ind" maxlength="24" placeholder="ABCD-EFGH-JKLM-NPQR" autocomplete="off" spellcheck="false"></label><div class="linea"><button name="escrita">Usar esta clave</button></div></details></form>
<section id="mando-yo"></section></div>`;Idioma.html(caja);
 caja.querySelector("#mando-cierra").onclick=cierra;caja.onkeydown=e=>{if(e.key==="Escape")cierra()};
 caja.querySelector("form").onsubmit=e=>{e.preventDefault();const f=e.target,i=f.otro.value.trim().toUpperCase(),c=f.clave.value.trim();error("");if(!i)return f.otro.focus();if(e.submitter?.name==="escrita"&&!c)return f.clave.focus();if(i===o.yo())return error(_("{i} es el nombre de este ordenador. Escribe el del aparato que quieres controlar.",{i}));if(o.manda({o:"llave",otro:i,clave:c,crea:!c})){qr=c?null:{i};f.dataset.espera=i}}}
/* aquí mismo, y no sobre la conversación, que está en la otra punta */
function error(t){const p=caja.querySelector("#mando-mal");p.textContent=t;p.hidden=!t;if(t){delete caja.querySelector("form#mando-nueva").dataset.espera;qr=null}}
function codigo(i,c){const e=el("div","mando-qr");e.append(QR.dibuja(Ordenes.enlace(i,c)),el("p","ind",Ordenes.bonita(c)));return e}
function tarjeta(i){const t=el("article","tarj"),h=el("div","mando-n"),s=Ordenes.sabe(o.mensajes(),i),n=o.nota(i),pide=s.pide,di=x=>()=>o.manda({o:"ordena",otro:i,orden:x});h.append(B(i,()=>{if(innerWidth<=1020)cierra();o.abre(i)},"ind"));if(n)h.append(el("span","nt",n));t.append(h);
 t.append(P(s.dice?`${s.dice} (${o.hace(s.hora)})`:_("Aún no se sabe cómo está."),"mando-e"));
 if(pide){const x=Ordenes.lee(pide).texto;t.append(P(["fallo","cancelado"].includes(pide.estado)?_("{orden}: no ha llegado.",{orden:x}):pide.estado==="entregado"?Date.now()/1000-pide.hora>180?_("{orden}: ha llegado, pero no contesta. Comprueba que tenga la misma clave.",{orden:x}):_("{orden}: ha llegado, esperando respuesta…",{orden:x}):_("{orden}: enviando…",{orden:x}),"mando-p"))}
 const l=el("select");l.setAttribute("aria-label",_("Apagar durante"));l.append(new Option(_("Apagar durante…"),""),...Ordenes.HORAS.map(n=>new Option(_("{n} h",{n}),n)));l.onchange=()=>{if(l.value)di(`RPT OFF ${l.value}H`)();l.value=""};
 t.append(fila(B(_("Encender"),di("RPT ON")),B(_("Apagar"),di("RPT OFF")),l,B(_("Cómo está"),di("ESTADO"))));
 if(s.estado?.puente!=null)t.append(fila(B(s.estado.puente?_("Cerrar el puente"):_("Abrir el puente"),di(s.estado.puente?"BRG OFF":"BRG ON"))));
 const ve=qr?.i===i&&qr.c;t.append(fila(B(ve?_("Ocultar el QR"):_("Enseñar el QR"),()=>{if(ve){qr=null;pinta()}else{qr={i};o.manda({o:"clave",otro:i})}},"m-t"),borra===i?B(_("Sí, olvidar la clave"),()=>{borra=null;o.manda({o:"llave",otro:i,clave:""})},"m-t mal"):B(_("Olvidar"),()=>{borra=i;pinta()},"m-t")));
 if(ve)t.append(codigo(i,qr.c),P(_("Escanéalo con RadioChat en el móvil: Radio → Mando a distancia → Escanear QR. Ese móvil adoptará la clave y aceptará tus órdenes. No enseñes este código a nadie más.")));return t}
function pinta(){if(!abierto()||caja.querySelector("select:focus"))return;const a=caja.querySelector(".mando-c").scrollTop;
 caja.querySelector("#mando-est").replaceChildren(...(d.llaves.length?[el("h2","",_("Aparatos controlados")),...d.llaves.map(tarjeta)]:[P(_("Enciende y apaga por radio los repetidores tuyos que estén lejos. Las órdenes van en claro, con un código que solo vale una vez."))]));
 const y=caja.querySelector("#mando-yo"),t=el("details","tarj"),l=el("label","si"),c=el("input");c.type="checkbox";c.checked=!!d.mando;c.onchange=()=>{propio=c.checked;o.manda({o:"mando",si:c.checked})};l.append(c,el("span","",_("Obedecer órdenes a distancia")),el("em","",_("Quien tenga la clave podrá parar y reanudar el repetidor de esta estación.")));t.open=otros||!!d.parado;t.ontoggle=()=>{otros=t.open};t.append(el("summary","",_("Dejar que controlen este ordenador")));
 if(d.parado)t.append(P(d.parado<0?_("Parada desde el mando: no repite ni reenvía."):_("Parada desde el mando hasta {h}: no repite ni reenvía.",{h:o.cuando(d.parado)}),"mando-p"),fila(B(_("Reanudar ahora"),()=>o.manda({o:"reanuda"}),"fuerte")));
 t.append(l);if(d.mando){t.append(fila(B(propio?_("Ocultar la clave"):_("Enseñar la clave y el QR"),()=>{propio=!propio;pinta()}),B(_("Cambiar la clave"),()=>{if(confirm(_("La clave de ahora dejará de valer. ¿Cambiarla?"))){propio=true;o.manda({o:"mando",si:true})}})));if(propio)t.append(codigo(o.yo(),d.mando),P(_("Escanéalo con el móvil desde el que quieras mandar, o escribe la clave en otro ordenador.")))}
 const f=el("form","linea"),k=el("input","ind");k.placeholder=_("Clave de otro ordenador");k.maxLength=24;k.setAttribute("aria-label",_("Clave de otro ordenador"));f.append(k,B(_("Usar"),()=>f.requestSubmit()));f.onsubmit=e=>{e.preventDefault();if(k.value.trim()){propio=false;o.manda({o:"mando",si:true,clave:k.value})}};
 const antes=y.querySelector("form input");if(antes&&document.activeElement===antes){k.value=antes.value;setTimeout(()=>k.focus())}else if(antes)k.value=antes.value;if(d.mando&&antes&&d.usada!==d.mando){k.value="";d.usada=d.mando}t.append(f);y.replaceChildren(t);caja.querySelector(".mando-c").scrollTop=a}
/* del programa: cambió algo, o la clave que se pidió */
function llega(x){let nuevo=false;if(x.t==="mando"){d=x;const f=caja?.querySelector("form#mando-nueva");if(f?.dataset.espera&&d.llaves.includes(f.dataset.espera)){delete f.dataset.espera;f.reset();f.querySelector("details").open=false;if(qr)o.manda({o:"clave",otro:qr.i})}}else if(qr?.i===x.otro){qr={i:x.otro,c:x.clave};nuevo=true}aviso();pinta();if(nuevo)caja.querySelector(".mando-qr")?.scrollIntoView({block:"center"})}
function aviso(){document.getElementById("ver-mando").classList.toggle("parada",!!d.parado)}
function abre(x){o=x;if(!caja)crea();caja.hidden=false;document.body.classList.add("con-mando");pinta();caja.querySelector("#mando-cierra").focus()}
function cierra(){if(!abierto())return;caja.hidden=true;qr=null;propio=false;borra=null;document.body.classList.remove("con-mando");document.getElementById("ver-mando").focus()}
return{abre,cierra,abierto,error,pinta,llega,puede:i=>d.llaves.includes(i)}})();
