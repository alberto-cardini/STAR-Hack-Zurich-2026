{
const D=JSON.parse(document.getElementById("data").textContent);const LD=D.loops,CAP=D.cap_h;
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const f0=v=>Math.round(v).toLocaleString("en-US"),f1=v=>(Math.round(v*10)/10).toFixed(1);
const chf=v=>(v<0?"−":"")+"CHF "+f0(Math.abs(v));
const UPK=["0.0","0.25","0.5","1.0"];
const ls={set:"P+Post+Rest",fi:2,up:"0.0",val:"mid"};
const SETL={"P":"Pharmacies (101)","P+Post":"+ Post offices (36)","P+Post+Rest":"+ Restaurants (50)"};
const segs={lpSet:Object.keys(LD.sets).map(k=>[k,SETL[k]||k]),lpUp:[["0.0","None"],["0.25","+25 %"],["0.5","+50 %"],["1.0","+100 %"]],lpVal:[["low","5k"],["mid","12k"],["high","25k"]]};
const key={lpSet:"set",lpUp:"up",lpVal:"val"};
for(const id in segs){$(id).innerHTML=segs[id].map(([v,l])=>`<button type="button" data-v="${v}" aria-pressed="${ls[key[id]]===v}">${esc(l)}</button>`).join("");
 $(id).querySelectorAll("button").forEach(b=>b.addEventListener("click",()=>{ls[key[id]]=b.dataset.v;$(id).querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));lrender()}))}
$("lpF").addEventListener("input",e=>{ls.fi=+e.target.value;lrender()});
const row=(f,up)=>LD.sets[ls.set][up||ls.up][String(f)];
const valYear=f=>{const V=LD.value[ls.val];return f<=2?0:V*(1-2/f)/0.5};
function margin(f){const r=row(f),today=row(2,"0.0");return today.road*r.eup_day+LD.n_pharm*valYear(f)/LD.days-r.cst*r.eup_day}
function profile(f,eup,ret){const inb=Array(24).fill(0),out=Array(24).fill(0);
 for(let i=0;i<f;i++){const t=7+i*LD.span_h/f;const dep=t-1.9;const e=eup/f;
  for(let h=Math.floor(dep-1);h<dep;h++){const a=Math.max(dep-1,h),b=Math.min(dep,h+1);if(b>a)inb[(h+24)%24]+=e*(b-a)}
  const up=t+1.5;for(let h=Math.floor(up-1);h<up;h++){const a=Math.max(up-1,h),b=Math.min(up,h+1);if(b>a)out[(h+24)%24]+=ret/f*(b-a)}}
 return {inb,out}}
function lrender(){
 const f=LD.freqs[ls.fi],r=row(f),T=Math.round(720/f);
 $("lpFV").textContent=`${f} a day (every ${T>=60?f1(T/60).replace(".0","")+" h":T+" min"})`;
 const m=margin(f),hourly=r.eup_day/LD.span_h;
 $("lpTitle").textContent=r.mh>=0?`Little but constantly: ${f} deliver${f===1?"y":"ies"} a day leave${f===1?"s":""} CHF ${f0(r.mh)} per pallet against road at the same frequency`:`At ${f} delivery a day the CST loops cost CHF ${f0(-r.mh)} per pallet more than road`;
 const fleet=[r.bikes?r.bikes+" bikes":"",r.vans?r.vans+" e-vans":"",r.trucks?r.trucks+" e-trucks":""].filter(Boolean).join(" + ");
 $("lpK").innerHTML=[[`${r.k} loops`,`${fleet}, ${f0(r.vehicle_h)} vehicle-hours`],[`${Math.round(r.fill_out*100)} % / ${Math.round(r.fill_back*100)} %`,"vehicle fill per run, out / back"],
  [`CHF ${f1(r.cst)} / ${f1(r.road)}`,"per pallet: CST loops / road at the same frequency"],[`CHF ${f1(r.mh)}`,"left for the main haul per pallet (same frequency)","hi"],
  [chf(m),"a day vs today's road at 2 waves, incl. value of frequency","hi"],[`${f1(100*hourly/CAP)} %`,`of 1,800/h, every hour 05–17 (${f1(hourly)} containers)`]]
  .map(([a,b,c])=>`<div class="${c||""}"><b class="nums">${esc(a)}</b><span>${esc(b)}</span></div>`).join("");
 const best=LD.freqs.reduce((a,x)=>margin(x)>margin(a)?x:a,LD.freqs[0]);
 const need=p=>f1(p*CAP/hourly);
 $("lpNote").textContent=`Against today's road with two waves, the margin peaks at ${best} deliveries a day (${chf(margin(best))} a day). Against road at the same frequency CST always gains more as frequency rises, because every extra road wave drives 100 km. The flat flow puts ${f1(hourly)} containers on the line every hour: ${need(0.10)}× this volume fills 10 % of each hour, ${need(0.25)}× fills 25 %, ${need(0.5)}× fills 50 %, with no 03:00 spike to hit first. Routing is sweep + 2-opt, vehicles paid busy hours + 0.75 h prep (at least 4 h), returns handled twice at the hub.`;
 drawCost(f);drawLDay(f,r);drawMargin(f);
}
function axisLog(v,lo,hi,T,B,H){return T+(H-T-B)*(1-(Math.log(v)-Math.log(lo))/(Math.log(hi)-Math.log(lo)))}
function drawCost(fsel){const s=$("lpCost"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const L=48,R=60,T=14,B=28,F=LD.freqs;const c=F.map(f=>row(f).cst),rd=F.map(f=>row(f).road);
 const lo=Math.max(10,Math.min(...c)*0.8),hi=Math.max(...rd)*1.1,x=i=>L+(W-L-R)*i/(F.length-1),y=v=>axisLog(v,lo,hi,T,B,H);
 let o="";for(const v of [25,50,100,200,400,800,1600])if(v>=lo&&v<=hi)o+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v}</text>`;
 o+=`<path d="${F.map((f,i)=>(i?"L":"M")+x(i)+" "+y(rd[i])).join("")}L${x(F.length-1)} ${y(c[F.length-1])}${F.map((f,i)=>"L"+x(F.length-1-i)+" "+y(c[F.length-1-i])).join("")}Z" fill="var(--cst)" fill-opacity=".12"/>`;
 o+=`<path d="${F.map((f,i)=>(i?"L":"M")+x(i)+" "+y(rd[i])).join("")}" fill="none" stroke="var(--road)" stroke-width="2.5"/><path d="${F.map((f,i)=>(i?"L":"M")+x(i)+" "+y(c[i])).join("")}" fill="none" stroke="var(--cst)" stroke-width="3"/>`;
 F.forEach((f,i)=>{o+=`<text x="${x(i)}" y="${H-8}" text-anchor="middle">${f}/day</text>`;if(f===fsel)o+=`<line x1="${x(i)}" x2="${x(i)}" y1="${y(rd[i])}" y2="${y(c[i])}" stroke="var(--ink)" stroke-width="2"/><circle cx="${x(i)}" cy="${y(c[i])}" r="5" fill="var(--cst)"/><circle cx="${x(i)}" cy="${y(rd[i])}" r="5" fill="var(--road)"/>`});
 const n=F.length-1;o+=`<text x="${x(n)+6}" y="${y(rd[n])+4}" style="fill:var(--road)">Road</text><text x="${x(n)+6}" y="${y(c[n])+4}" style="fill:var(--cst)">CST</text><text x="${L}" y="10">CHF per pallet (log scale)</text>`;
 s.innerHTML=o}
function drawLDay(f,r){const s=$("lpDay"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const L=40,R=8,T=12,B=24,mid=T+(H-T-B)*0.62;const P=profile(f,r.eup_day,r.ret_day),Q=profile(2,r.eup_day,r.ret_day);
 const mx=Math.max(...Q.inb,...P.inb,1)*1.1,mo=Math.max(...Q.out,...P.out,1)*1.1;
 const bw=(W-L-R)/24,yU=v=>mid-v/mx*(mid-T),yD=v=>mid+v/mo*(H-B-mid);let o="";
 for(let h=0;h<24;h++){const xx=L+h*bw+1,w=bw-2;
  if(P.inb[h]>0)o+=`<rect x="${xx}" y="${yU(P.inb[h])}" width="${w}" height="${mid-yU(P.inb[h])}" fill="var(--cst)"><title>${h}:00 ${f1(P.inb[h])} in</title></rect>`;
  if(P.out[h]>0)o+=`<rect x="${xx}" y="${mid}" width="${w}" height="${yD(P.out[h])-mid}" fill="var(--cst)" fill-opacity=".45"/>`;
  if(Q.inb[h]>0)o+=`<rect x="${xx}" y="${yU(Q.inb[h])}" width="${w}" height="${mid-yU(Q.inb[h])}" fill="none" stroke="var(--warn)" stroke-width="1.5"/>`;}
 o+=`<line x1="${L}" x2="${W-R}" y1="${mid}" y2="${mid}" stroke="var(--ink)"/><text x="${L-6}" y="${yU(mx/1.1)+4}" text-anchor="end">${f0(mx/1.1)}</text><text x="${L-6}" y="${mid+4}" text-anchor="end">0</text>`;
 o+=`<text x="${W-R}" y="${T+10}" text-anchor="end" style="fill:var(--warn)">2 waves a day</text><text x="${W-R}" y="${T+28}" text-anchor="end" style="fill:var(--cst)">${f} a day</text>`;
 for(let h=0;h<24;h+=W<480?6:3)o+=`<text x="${L+h*bw+bw/2}" y="${H-6}" text-anchor="middle">${String(h).padStart(2,"0")}</text>`;
 s.innerHTML=o}
function drawMargin(fsel){const s=$("lpMargin"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const L=58,R=8,T=14,B=26,F=LD.freqs,M=F.map(margin);const lo=Math.min(0,...M),hi=Math.max(1,...M);
 const y=v=>T+(H-T-B)*(hi-v)/(hi-lo),bw=(W-L-R)/F.length;let o=`<line x1="${L}" x2="${W-R}" y1="${y(0)}" y2="${y(0)}" stroke="var(--ink)"/>`;
 for(const v of [lo,hi])if(v)o+=`<text x="${L-6}" y="${y(v)+4}" text-anchor="end">${f0(v/1000)}k</text>`;
 F.forEach((f,i)=>{const v=M[i],xx=L+i*bw+bw*0.15,w=bw*0.7;o+=`<rect x="${xx}" y="${Math.min(y(v),y(0))}" width="${w}" height="${Math.abs(y(v)-y(0))}" fill="${v>=0?"var(--cst)":"var(--warn)"}" fill-opacity="${f===fsel?1:.55}"/><text x="${xx+w/2}" y="${H-8}" text-anchor="middle">${f}/day</text>`});
 o+=`<text x="${L}" y="10">CHF a day for the funicular</text>`;s.innerHTML=o}
const lro=new ResizeObserver(()=>lrender());lro.observe($("lpCost"));
lrender();
}
