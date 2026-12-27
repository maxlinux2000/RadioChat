/* Línea de visión, sobre el mapa: dos puntos, el perfil del terreno entre ellos y el envío del sitio al móvil de quien va. */
"use strict";
const Vision=(()=>{
let caja,o,abierta=false,P={A:null,B:null},activa="A",r=null,perfil=null,pide=0,espera=null,est={celdas:[],mb:0,cola:0},sombras=new Map(),marca=null,aviso="",vez=0,zonas=null,zPide=0,zFaltan=[],zReloj=0,zEstado="";
const COL={clear:"#1d7f4c",marginal:"#b06a00",blocked:"#c0392b",nada:"#51706b"},$v=n=>(n==="cv"?Mapa.caja():caja).querySelector(`[data-v=${n}]`);
const N=(v,d=0)=>v.toLocaleString(Idioma.loc,{minimumFractionDigits:d,maximumFractionDigits:d}),km=m=>m<1000?_("{n} m",{n:N(m)}):_("{n} km",{n:N(m/1000,m<10000?2:1)});
const web=(q,x={},f)=>fetch(`/relieve/${q}?`+new URLSearchParams({idioma:Idioma.es(),clave:o.clave(),...x}),f).then(async a=>{const d=await a.json();if(d.error&&!a.ok)throw Error(d.error);return d});
/* se guarda el centro de la casilla de 10 caracteres: así se calcula justo el sitio que luego se manda */
function sitio(lat,lon,de=""){const z=Mapa.loc(lat,lon,10),c=Mapa.centro(z);return{lat:c[0],lon:c[1],zona:z,de}}
function guarda(){try{localStorage.vision=JSON.stringify({P,zd:$v("zd").value,zk:$v("zk").value,ha:$v("hA").value,hb:$v("hB").value,f:$v("f").value,fx:$v("fx").value})}catch{}}
function monta(){caja=document.createElement("section");caja.className="vision";caja.setAttribute("aria-label",_("Línea de visión"));const punto=l=>`<div class="v-p" data-l="${l}"><button type="button" data-v="p${l}" class="v-l" aria-label="${_("Señalar {l} en el mapa",{l})}">${l}</button><input data-v="t${l}" list="v-est" autocomplete="off" spellcheck="false" placeholder="${_("Toca el mapa, o escribe")}" aria-label="${_("Punto {l}: localizador, coordenadas o estación",{l})}"><label class="v-h"><input data-v="h${l}" type="number" min="0" max="300" step="0.5" value="${l==="A"?10:1.5}"> m</label><p data-v="i${l}"></p><div class="v-b"><button type="button" data-v="c${l}">${_("Subir al alto más cercano")}</button><select data-v="e${l}" aria-label="${_("Enviar {l} a una estación",{l})}"></select></div></div>`;
 caja.innerHTML=`<header><h2>${_("Línea de visión")}</h2><button type="button" data-v="x">${_("Cerrar")}</button></header><div class="v-c"><p class="v-n">${_("Pon los dos sitios y la altura de cada antena sobre el suelo.")}</p>${punto("A")}${punto("B")}<datalist id="v-est"></datalist>
 <label class="v-f">${_("Frecuencia")}<select data-v="f"><option value="446">PMR446</option><option value="27.2">CB, 27 MHz</option><option value="145">VHF, 145 MHz</option><option value="433">UHF, 433 MHz</option><option value="x">${_("Otra…")}</option></select><input data-v="fx" type="number" min="1" max="10000" value="868" aria-label="MHz" hidden></label>
 <div class="v-f v-z"><label>${_("Zonas vistas desde")}<select data-v="zd"><option value="A">A</option><option value="B">B</option><option value="no">${_("No pintar")}</option></select></label><label>${_("hasta")}<select data-v="zk"><option value="10">10 km</option><option value="25" selected>25 km</option><option value="50">50 km</option><option value="100">100 km</option></select></label></div>
 <div data-v="zl" class="v-ley" hidden><span><i style="background:#14963c"></i>${_("Se ve bien")}</span><span><i style="background:#fabe00"></i>${_("Se ve justo")}</span><span><i style="background:#cd2319"></i>${_("Tapado")}</span></div><p data-v="ze" class="v-n" role="status"></p><div class="v-b"><button type="button" data-v="zb" class="fuerte" hidden></button></div>
 <div data-v="res" class="v-r" role="status"><b data-v="tit"></b><p data-v="txt"></p></div><div data-v="hueco"></div><dl data-v="d"></dl><div data-v="baja" class="v-r" hidden></div>
 <details><summary>${_("Relieve descargado")}</summary><p data-v="hay" class="v-n"></p><div class="v-b"><button type="button" data-v="zona">${_("Descargar lo que se ve en el mapa")}</button><button type="button" data-v="borra">${_("Borrar todo")}</button></div><p class="v-n">${_("Es lo único que RadioChat pide a Internet, y solo cuando lo pulsas. Datos: Terrain Tiles, de Mapzen. No ve edificios ni árboles.")}</p></details></div>`;
 const tira=document.createElement("div");tira.className="v-perfil";tira.hidden=true;tira.innerHTML=`<canvas data-v="cv"></canvas>`;Mapa.caja().append(caja,tira);let g={};try{g=JSON.parse(localStorage.vision||"{}")}catch{}
 if(g.P)P=g.P;for(const[k,x]of[["hA",g.ha],["hB",g.hb],["f",g.f],["fx",g.fx],["zd",g.zd],["zk",g.zk]])if(x)$v(k).value=x;
 $v("x").onclick=cierra;$v("f").onchange=$v("fx").oninput=()=>{aviso="";guarda();calcula()};
 for(const l of"AB"){$v("p"+l).onclick=()=>{activa=activa===l?null:l;pinta()};$v("h"+l).oninput=()=>{aviso="";guarda();calcula()};$v("t"+l).onchange=e=>escrito(l,e.target.value);$v("t"+l).onfocus=e=>e.target.select();
  $v("c"+l).onclick=async()=>{const p=P[l];if(!p)return;try{const[a,b,h]=await web("cima",{p:p.lat+","+p.lon});const s=sitio(a,b);aviso=s.zona===p.zona?_("{l} ya está en lo más alto a 500 m a la redonda",{l}):_("{l} sube a {h} m, a {d} de donde estaba",{l,h:N(h),d:km(Mapa.rumbo([p.lat,p.lon],[s.lat,s.lon])[0]*1000)});pon(l,s)}catch(e){aviso=e.message;pinta()}};
  $v("e"+l).onchange=e=>{const i=e.target.value;e.target.value="";if(i)manda(l,i)}}
 $v("zona").onclick=()=>{const v=visibles();if(!v.length)return;v.length>12?(aviso=_("Son demasiadas zonas de una vez: acércate más en el mapa"),pinta()):baja(v)};
 $v("borra").onclick=async()=>{if(confirm(_("¿Borrar todo el relieve descargado?"))){est=await web("borra",{},{method:"POST"});sombras.clear();calcula()}};
 $v("cv").onpointermove=e=>{if(!perfil)return;const b=e.target.getBoundingClientRect(),f=Math.max(0,Math.min(1,(e.clientX-b.left-M)/(b.width-M-14)));marca=f;grafico();Mapa.repinta()};$v("cv").onpointerleave=()=>{marca=null;grafico();Mapa.repinta()};
 new ResizeObserver(()=>{coloca();grafico()}).observe(Mapa.caja());$v("zd").onchange=$v("zk").onchange=()=>{guarda();cubre()};$v("zb").onclick=()=>baja(zFaltan);addEventListener("tema",()=>setTimeout(grafico))}
/* qué han escrito: localizador, «41.39, 2.15» o el nombre de una estación */
function escrito(l,t){t=t.trim();if(!t){pon(l,null);return}const e=o.sitios().find(x=>x.nombre===t.toUpperCase()),m=/^(-?\d+(?:\.\d+)?)[\s,;]+(-?\d+(?:\.\d+)?)$/.exec(t),z=e?.zona||t.toUpperCase(),c=Mapa.casilla(z)&&z.length>=6?Mapa.centro(z):null;
 if(m&&Math.abs(+m[1])<=85&&Math.abs(+m[2])<=180)pon(l,sitio(+m[1],+m[2]),1);else if(c){pon(l,{...sitio(c[0],c[1],e?.nombre||""),vaga:z.length<8},1)}else{aviso=_("No se entiende «{t}». Vale un localizador de 6 a 10 caracteres, «41.3947, 2.1553» o una estación",{t});pinta()}}
function pon(l,s,ve){P[l]=s;activa=!P.A?"A":!P.B?"B":null;guarda();if(ve&&s)P.A&&P.B?encuadra():Mapa._va(s.lat,s.lon,12);calcula()}
/* que se vean los dos, sin que los tape el panel */
function encuadra(){const m=Mapa.caja(),n=caja.offsetWidth<m.clientWidth;Mapa.encuadra([[P.A.lat,P.A.lon],[P.B.lat,P.B.lon]],n?caja.offsetWidth:0,n?($v("cv").parentNode.classList.contains("ancha")?210:0):caja.offsetHeight)}
/* zonas que se ven desde uno de los puntos: se piden cuando se deja de tocar cosas */
function cubre(){clearTimeout(zReloj);const l=$v("zd").value,p=P[l],o2=l==="A"?"B":"A",f=mhz(),n=++zPide;if(l==="no"||!p||!(f>0)){zonas=null;zFaltan=[];zEstado=l!=="no"&&!p?_("Pon {l} para ver desde ahí.",{l}):"";return pintaZ()}
 const x={p:p.lat+","+p.lon,ha:+$v("h"+l).value||0,hb:+$v("h"+o2).value||0,f,km:$v("zk").value},k=JSON.stringify([x,est.celdas.length]);if(zonas?.k===k)return pintaZ();
 if(zonas&&zonas.p!==x.p)zonas=null;
 zReloj=setTimeout(async()=>{zEstado=_("Calculando las zonas…");pintaZ();try{const d=await web("cobertura",x);if(n!==zPide)return;zFaltan=d.faltan;zEstado="";zonas=null;if(d.png){const i=new Image();i.src=d.png;await i.decode();if(n!==zPide)return;zonas={...d,i,k,p:x.p}}}catch(e){if(n!==zPide)return;zonas=null;zEstado=e.message}pintaZ()},250)}
function pintaZ(){if(!abierta)return;const q=!!zonas,l=$v("zd").value,h=+$v("h"+(l==="A"?"B":"A")).value||0;$v("zl").hidden=!q;$v("ze").textContent=zEstado||[q?_("Para una antena a {n} m del suelo en cada sitio.",{n:N(h,h%1?1:0)}):"",zFaltan.length?_("Falta relieve alrededor de {l}.",{l}):""].filter(Boolean).join(" ");
 const b=$v("zb");b.hidden=!zFaltan.length||!!est.cola||!!zEstado;b.textContent=_("Descargar {n} zonas, unos {m} MB",{n:zFaltan.length,m:zFaltan.length*11});Mapa.repinta()}
function manda(l,i){const p=P[l];if(!p)return;const a=r&&perfil?(l==="A"?perfil.h[0]:perfil.h.at(-1)):null,h=+$v("h"+l).value||0;if(o.manda(i,Punto.escribe(l,p.zona,a,h>=3?h:0)))aviso=_("Punto {l} enviado a {e}. En su móvil puede abrirlo con la brújula",{l,e:i});pinta()}
const mhz=()=>+($v("f").value==="x"?$v("fx").value:$v("f").value);
/* el perfil va a lo ancho, bajo el mapa; si la ventana es estrecha, dentro del panel */
function coloca(){const t=$v("cv").parentNode,ancha=Mapa.caja().clientWidth>900,a=ancha?Mapa.caja():$v("hueco");if(t.parentNode!==a)a.append(t);t.classList.toggle("ancha",ancha)}
async function calcula(){cubre();const n=++vez;r=perfil=null;marca=null;pinta();if(!P.A||!P.B)return;const f=mhz();if(!(f>0))return;
 try{const d=await web("perfil",{a:P.A.lat+","+P.A.lon,b:P.B.lat+","+P.B.lon});if(n!==vez)return;if(d.d<60){aviso=_("Los puntos están demasiado juntos");return pinta()}if(d.faltan){espera=d.faltan;aviso="";return pinta()}
  espera=null;perfil=d;r=LOS.analyze(d.h,d.d,Math.max(0,+$v("hA").value||0),Math.max(0,+$v("hB").value||0),f/1000,4/3);pinta()}catch(e){if(n===vez){aviso=e.message;pinta()}}}
function veredicto(){const f=mhz(),cb=f<50,m=v=>_("{n} m",{n:N(Math.ceil(v))}),util=r.both<=60;
 const sube=util?_("Para despejarlo del todo: subir A {a}, o B {b}, o las dos {c}.",{a:m(r.upA),b:m(r.upB),c:m(r.both)}):"";
 if(r.status==="clear")return[_("Se ven, con margen de sobra"),_("El terreno no estorba.")];
 if(r.status==="marginal")return[_("Se ven, con poco margen"),cb?_("En CB es lo normal: la onda es larga y casi nunca queda del todo libre. Es probable que se oigan."):_("Es probable que se oigan.")+" "+sube];
 return[_("El terreno tapa la línea"),(cb?_("En CB puede oírse igual, sobre todo si están cerca."):_("Es difícil que se oigan."))+" "+(util?sube:_("Ninguna antena normal lo salva: busca otro sitio o pon un repetidor en medio."))]}
function pinta(){if(!abierta||!caja)return;Mapa.repinta();for(const l of"AB"){const p=P[l];$v("p"+l).setAttribute("aria-pressed",activa===l);if(document.activeElement!==$v("t"+l))$v("t"+l).value=p?p.de||p.zona:"";const h=p&&perfil?(l==="A"?perfil.h[0]:perfil.h.at(-1)):null;
  $v("i"+l).textContent=!p?(activa===l?_("Toca el mapa donde estará {l}.",{l}):""):[p.de?p.zona:"",h!=null?_("suelo a {n} m",{n:N(h)}):"",p.vaga?_("sitio aproximado, a unos 3 km: afínalo tocando el mapa"):""].filter(Boolean).join(" · ");$v("i"+l).classList.toggle("mal",!!p?.vaga);
  $v("c"+l).disabled=$v("e"+l).disabled=!p;$v("e"+l).replaceChildren(new Option(_("Enviar {l} a…",{l}),""),...o.sitios(1).map(e=>new Option(e.nombre+(e.nota?" · "+e.nota:""),e.nombre)))}
 if(document.activeElement?.getAttribute("list")!=="v-est")$v("res").ownerDocument.getElementById("v-est").replaceChildren(...o.sitios().map(e=>new Option(e.zona,e.nombre)));
 $v("fx").hidden=$v("f").value!=="x";const[t,x]=r?veredicto():espera?[_("Falta el relieve de este trayecto"),""]:["",P.A&&P.B?"":_("Falta el punto {l}.",{l:P.A?"B":"A"})];$v("res").style.setProperty("--v",COL[r?.status||"nada"]);$v("tit").textContent=t;$v("txt").textContent=[x,aviso].filter(Boolean).join(" ");aviso&&setTimeout(()=>aviso="",9000);
 $v("cv").parentNode.hidden=!r;coloca();const d=$v("d");d.replaceChildren();if(r){const R=Mapa.rumbo([P.A.lat,P.A.lon],[P.B.lat,P.B.lon])[1],a=[[_("Distancia"),km(perfil.d)],[_("Rumbo de A a B"),Math.round(R)+"°"],[_("Punto más crítico"),_("a {d} de A",{d:km(r.worstD)})],[r.clearance<0?_("El terreno sobresale"):_("Margen sobre el terreno"),_("{n} m",{n:N(Math.abs(r.clearance),1)})]];for(const[k,v]of a){const y=document.createElement("dt"),z=document.createElement("dd");y.textContent=k;z.textContent=v;d.append(y,z)}}
 grafico();descargas()}
function descargas(){const b=$v("baja"),bot=(t,f,c)=>{const x=document.createElement("button");x.type="button";x.textContent=t;x.onclick=f;if(c)x.className=c;return x},p=t=>{const x=document.createElement("p");x.textContent=t;return x};
 if(est.cola)b.replaceChildren(p(_("Descargando {c}: {n} %",{c:est.actual,n:est.hecho})+(est.cola>1?" · "+_("quedan {n}",{n:est.cola-1}):"")),bot(_("Cancelar"),async()=>{est=await web("cancela",{},{method:"POST"});pinta()}));
 else if(espera)b.replaceChildren(...(est.error?[p(est.error)]:[]),p(_("Se descarga una vez y queda en este ordenador: unos {n} MB, y ocupa {m} MB.",{n:espera.length*11,m:espera.length*26})),bot(_("Descargar el relieve"),()=>baja(espera),"fuerte"));else b.replaceChildren(...(est.error?[p(est.error)]:[]));
 b.hidden=!b.childElementCount;$v("hay").textContent=est.celdas.length?_("{n} zonas, {m} MB.",{n:est.celdas.length,m:N(est.mb)}):_("Ninguno todavía.");$v("borra").hidden=!est.celdas.length}
async function baja(v){try{est=await web("baja",{},{method:"POST",body:JSON.stringify(v)});sondea()}catch(e){aviso=e.message}pinta()}
let sonda=0;function sondea(){clearTimeout(sonda);if(!abierta||Mapa.caja().hidden)return;sonda=setTimeout(async()=>{const antes=est.celdas.length;try{est=await web("estado")}catch{return sondea()}if(est.celdas.length!==antes){sombras.clear();Mapa.repinta()}if(est.celdas.length!==antes)cubre();if(est.cola){descargas();pintaZ();sondea()}else if(espera&&!est.error)calcula();else{pinta();cubre()}},700)}
const celda=(a,b)=>(a<0?"S":"N")+String(Math.abs(a)).padStart(2,"0")+(b<0?"W":"E")+String(Math.abs(b)).padStart(3,"0");
function visibles(){const[a,b]=Mapa.esquinas(),v=[];for(let y=Math.floor(b[0]);y<=Math.floor(a[0]);y++)for(let x=Math.floor(a[1]);x<=Math.floor(b[1]);x++)v.push(celda(y,((x+180)%360+360)%360-180));const f=v.filter(c=>!est.celdas.includes(c));if(!f.length){aviso=_("Ya está descargado todo lo que se ve");pinta()}return f}

/* ---- sobre el mapa ---- */
function fondo(cx,{v,W,H,s}){if(!abierta||v.z<7.5||!est.celdas.length)return;const z=Math.min(15,Math.max(7,Math.round(v.z))),n=2**z,t=s/n,x0=Math.floor((v.x-W/2/s)*n),x1=Math.floor((v.x+W/2/s)*n),y0=Math.floor((v.y-H/2/s)*n),y1=Math.floor((v.y+H/2/s)*n);
 for(let y=Math.max(0,y0);y<=Math.min(n-1,y1);y++)for(let x=Math.max(0,x0);x<=Math.min(n-1,x1);x++){const k=`${z}/${x}/${y}`;let i=sombras.get(k);if(!i){i=new Image();i.onload=()=>{i.ok=1;Mapa.repinta()};i.src=`/relieve/${k}.png?clave=${encodeURIComponent(o.clave())}`;sombras.set(k,i);if(sombras.size>300)sombras.delete(sombras.keys().next().value)}
  if(i.ok)cx.drawImage(i,(x/n-v.x)*s+W/2,(y/n-v.y)*s+H/2,t+.5,t+.5)}}
function pintaZonas(cx,{ex,ey}){if(!abierta||!zonas)return;const X=l=>(l+180)/360,Y=l=>{const q=Math.sin(l*Math.PI/180);return .5-Math.log((1+q)/(1-q))/(4*Math.PI)},a=ex(X(zonas.oeste)),b=ey(Y(zonas.norte));cx.drawImage(zonas.i,a,b,ex(X(zonas.este))-a,ey(Y(zonas.sur))-b)}
function capa(cx,xy,etiqueta){if(!abierta)return;const q=[..."AB"].map(l=>P[l]&&[l,xy(P[l].lat,P[l].lon)]).filter(Boolean),c=COL[r?.status||"nada"];
 if(q.length>1){const[[,a],[,b]]=q;for(const[w,k]of[[6,"#fff"],[3,c]]){cx.beginPath();cx.moveTo(...a);cx.lineTo(...b);cx.lineWidth=w;cx.strokeStyle=k;cx.stroke()}
  const m=marca??(r&&r.status!=="clear"?r.worstD/perfil.d:null);if(m!=null){cx.beginPath();cx.arc(a[0]+(b[0]-a[0])*m,a[1]+(b[1]-a[1])*m,6,0,7);cx.fillStyle="#fff";cx.fill();cx.lineWidth=3;cx.strokeStyle=c;cx.stroke()}}
 for(const[l,[x,y]]of q){cx.beginPath();cx.arc(x,y,13,0,7);cx.fillStyle=l==="A"?"#126a63":"#6b3fa0";cx.fill();cx.lineWidth=2.5;cx.strokeStyle="#fff";cx.stroke();cx.fillStyle="#fff";cx.font="700 14px system-ui,sans-serif";cx.textAlign="center";cx.textBaseline="middle";cx.fillText(l,x,y+.5)}}
function toque(lat,lon){if(!abierta||!activa)return abierta;pon(activa,sitio(lat,lon));return true}

/* ---- perfil ---- */
let M=46;const PASOS=[1,2,5].flatMap(a=>[.1,1,10,100,1000,1e4].map(b=>a*b)).sort((a,b)=>a-b),redondo=(v,n)=>PASOS.find(p=>v/p<=n)||2e4;
function grafico(){const c=caja&&$v("cv");if(!c||!r||c.parentNode.hidden)return;const px=devicePixelRatio||1,W=c.clientWidth,H=c.clientHeight;if(!W)return;c.width=W*px;c.height=H*px;const g=c.getContext("2d"),e=getComputedStyle(document.body),q=n=>e.getPropertyValue(n).trim(),tinta=q("--tinta"),suave=q("--suave"),raya=q("--linea");g.scale(px,px);
 const n=r.terrain.length,D=perfil.d,arr=26,aba=20,x=i=>M+(W-M-14)*i/(n-1);let lo=Infinity,hi=-Infinity;for(let i=0;i<n;i++){lo=Math.min(lo,r.terrain[i]);hi=Math.max(hi,r.terrain[i],r.line[i])}const am=Math.max(20,hi-lo);lo-=am*.06;hi+=am*.05;const y=v=>H-aba-(H-aba-arr)*(v-lo)/(hi-lo),paso=Math.max(1,Math.floor(n/W/1.5)),tapa=v=>Math.min(H-aba,v);
 g.font="12px system-ui,sans-serif";g.textBaseline="middle";g.textAlign="right";const pa=redondo(hi-lo,Math.max(2,(H-46)/34));for(let v=Math.ceil(lo/pa)*pa;v<=hi;v+=pa){g.strokeStyle=raya;g.lineWidth=1;g.beginPath();g.moveTo(M,y(v));g.lineTo(W-14,y(v));g.stroke();g.fillStyle=suave;g.fillText(N(v)+" m",M-5,y(v))}
 g.textAlign="center";g.textBaseline="bottom";const pk=redondo(D/1000,Math.max(3,W/110));for(let k=0;k<=D/1000+1e-9;k+=pk){const a=x(k*1000/D*(n-1));if(a<W-24)g.fillText(N(k,pk<1?1:0)+" km",Math.max(a,M+8),H-2)}
 const linea=(v,a=0,b=n-1,f=z=>z)=>{for(let i=a;i<b;i+=paso)g.lineTo(x(i),f(y(v(i))));g.lineTo(x(b),f(y(v(b))))},T=i=>r.terrain[i],V=i=>r.line[i],F=(k,sg)=>i=>r.line[i]+sg*k*r.fresnel[i];
 g.beginPath();g.moveTo(x(0),H-aba);linea(T);g.lineTo(x(n-1),H-aba);g.closePath();g.fillStyle=Tema.oscuro()?"#3b4a3f":"#dcdfd0";g.fill();
 g.save();g.beginPath();g.rect(M,2,W-M-14,H-aba-2);g.clip();g.beginPath();linea(F(1,1));for(let i=n-1;i>=0;i-=paso)g.lineTo(x(i),y(F(1,-1)(i)));g.closePath();g.fillStyle="#4f7df02b";g.fill();
 g.beginPath();linea(F(.6,-1));g.setLineDash([5,4]);g.lineWidth=1;g.strokeStyle="#5b7fe0";g.stroke();g.setLineDash([]);
 g.beginPath();linea(T);g.lineWidth=1.5;g.strokeStyle=tinta;g.stroke();
 // donde el terreno se mete en lo que debería estar libre
 g.lineWidth=3;for(let i=1;i<n-1;){const mal=k=>T(k)>F(.6,-1)(k);if(!mal(i)){i++;continue}let b=i;while(b<n-1&&mal(b))b++;let peor=false;for(let k=i;k<b;k++)if(T(k)>V(k)){peor=true;break}g.beginPath();linea(T,i,Math.max(i,b-1));g.strokeStyle=peor?COL.blocked:"#e0932a";g.stroke();i=b}
 g.beginPath();g.moveTo(x(0),y(V(0)));g.lineTo(x(n-1),y(V(n-1)));g.lineWidth=2;g.strokeStyle=COL[r.status];g.stroke();g.restore();
 for(const[i,k]of[[0,"A"],[n-1,"B"]]){g.beginPath();g.moveTo(x(i),y(T(i)));g.lineTo(x(i),y(V(i)));g.lineWidth=3;g.strokeStyle=tinta;g.stroke();g.font="700 13px system-ui,sans-serif";g.fillStyle=k==="A"?"#1b8a7f":"#8a5cc4";g.fillText(k,x(i)+(i?2:4),y(V(i))-4)}
 const i=Math.round((marca??r.worstD/D)*(n-1)),m=V(i)-T(i),lleg=marca==null&&r.status==="clear";if(!lleg){const cerca=perfil.d*i/(n-1)>D/2,t=[m<0?_("{n} m por encima de la visual",{n:N(-m)}):_("{n} m por debajo de la visual",{n:N(m)}),_("terreno a {n} m",{n:N(perfil.h[i])}),cerca?_("a {d} de B",{d:km(D*(1-i/(n-1)))}):_("a {d} de A",{d:km(D*i/(n-1))})].filter((t,j)=>j!==1||W>520).join(" · ");
  g.beginPath();g.moveTo(x(i),18);g.lineTo(x(i),y(T(i)));g.lineWidth=1;g.strokeStyle=m<0?COL.blocked:tinta;g.stroke();g.beginPath();g.arc(x(i),y(T(i)),4,0,7);g.fillStyle=m<0?COL.blocked:"#e0932a";g.fill();g.font="600 13px system-ui,sans-serif";g.textBaseline="top";const w=g.measureText(t).width/2+2;g.fillStyle=m<0?COL.blocked:tinta;g.fillText(t,Math.max(M+w,Math.min(W-14-w,x(i))),2)}}

async function abre(){if(!caja)monta();abierta=true;caja.hidden=false;Mapa.caja().classList.add("con-vision");activa=!P.A?"A":!P.B?"B":null;pinta();try{est=await web("estado")}catch(e){aviso=e.message}if(P.A&&P.B)encuadra();if(est.cola)sondea();calcula()}
function cierra(){if(!abierta)return;abierta=false;clearTimeout(sonda);caja.hidden=true;$v("cv").parentNode.hidden=true;Mapa.caja().classList.remove("con-vision");Mapa.repinta();boton()?.focus()}
const boton=()=>Mapa.caja()?.querySelector("[data-m=vision]");
/* lo que hay que añadir a las opciones de Mapa.abre. x: sitios(), manda(a quién, texto), clave() */
function opciones(x){o=x;return{fondo:(cx,x)=>{fondo(cx,x);pintaZonas(cx,x)},capa,toque,alCerrar:()=>{if(abierta)cierra()}}}
function pega(si=true){if(boton()){boton().hidden=!si;return}if(!si)return;const b=document.createElement("button");b.dataset.m="vision";b.textContent=_("Línea de visión");b.onclick=()=>abierta?cierra():abre();Mapa.caja().querySelector(".m-izq").append(b)}
return{opciones,pega,abre,_:()=>({P,r,perfil,est,espera,zonas,zFaltan})}})();
