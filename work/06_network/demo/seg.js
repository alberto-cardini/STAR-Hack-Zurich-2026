{
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const f0=v=>Math.round(v).toLocaleString("en-US"),f1=v=>(Math.round(v*10)/10).toFixed(1);
const chf=v=>(v<0?"−":"")+"CHF "+f0(Math.abs(v));
const COL={pharmacy:"#2f6fde",post:"#d99a00",restaurant:"#c2410c"};
const SEGS=["pharmacy","post","restaurant"];
const SETS={"P":["pharmacy"],"P+Post":["pharmacy","post"],"P+Post+Rest":["pharmacy","post","restaurant"]};
const g={set:"P+Post+Rest",fp:4,fpost:"2",fg:"1",up:"0.0",ref:"r12",val:"mid"};
let SD=null;
const C={f:0,cst:1,road50:2,eup:3,ret:4,day:5};
function key(set,fp,fpost,fg,up){if(set==="P"){fpost="2";fg="1"}else if(set==="P+Post")fg="1";return `${set}|${fp}|${fpost}|${fg}|${up}`}
const row=(fp,o)=>{o=o||{};return SD.rows[key(o.set||g.set,fp,o.fpost||g.fpost,o.fg||g.fg,o.up||g.up)]};
const upEff=fp=>fp>=4?g.up:"0.0";
function phRoad(r,fp){return g.ref==="r12"?SD.r12[String(fp)][upEff(fp)]:r.seg.pharmacy[C.road50]}
function phToday(){return g.ref==="r12"?SD.r12["2"]["0.0"]:SD.rows[key("P",2,"2","1","0.0")].seg.pharmacy[C.road50]}
const valYear=f=>{const V=SD.value[g.val];return f<=2?0:V*(1-2/f)/0.5};
function calc(fp){const r=row(fp),segs=SETS[g.set],out={r,segs,seg:{}};let cst=0,road=0,eup=0,margin=0,logi=0;
 for(const s of segs){const x=r.seg[s],e=x[C.eup],rd=s==="pharmacy"?phRoad(r,fp):x[C.road50];
  const m=s==="pharmacy"?phToday()*e+SD.n_pharm*valYear(fp)/SD.days-x[C.day]:(rd-x[C.cst])*e;
  out.seg[s]={f:x[C.f],cst:x[C.cst],road:rd,eup:e,ret:x[C.ret],day:x[C.day],left:rd-x[C.cst],sameDay:(rd-x[C.cst])*e,margin:m};
  cst+=x[C.day];road+=rd*e;eup+=e;margin+=m;logi+=(rd-x[C.cst])*e}
 out.cst=cst/eup;out.road=road/eup;out.eup=eup;out.margin=margin;out.logi=logi;return out}
function segBtns(id,opts,k){$(id).innerHTML=opts.map(([v,l])=>`<button type="button" data-v="${v}" aria-pressed="${g[k]===v}">${esc(l)}</button>`).join("");
 $(id).querySelectorAll("button").forEach(b=>b.addEventListener("click",()=>{g[k]=b.dataset.v;$(id).querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));render()}))}
function render(){if(!SD)return;
 const fp=g.fp,o=calc(fp),r=o.r,segs=o.segs;
 $("sgFV").textContent=`${fp} (every ${fp===1?"day":(12*60/fp>=60?f1(12/fp).replace(".0","")+" h":Math.round(720/fp)+" min")})`;
 $("sgPost").closest("fieldset").style.display=segs.includes("post")?"":"none";
 $("sgGas").closest("fieldset").style.display=segs.includes("restaurant")?"":"none";
 const lab=[`${fp} pharmacy pass${fp>1?"es":""}`];if(segs.includes("post"))lab.push(`post ${o.seg.post.f}`);if(segs.includes("restaurant"))lab.push(`gastro ${o.seg.restaurant.f}`);
 $("sgTitle").textContent=o.margin>=0?`With ${lab.join(", ")} a day, the network leaves ${chf(o.margin)} a day for the funicular`:`With ${lab.join(", ")} a day, the CST loops cost ${chf(-o.margin)} a day more than today's road`;
 const pin=Array(24).fill(0);for(const s of segs)r.pi[s].forEach((v,h)=>pin[h]+=v);const pk=Math.max(...pin),pkH=pin.indexOf(pk);
 const fleet=[r.v[0]?r.v[0]+" bikes":"",r.v[1]?r.v[1]+" e-vans":"",r.v[2]?r.v[2]+" e-trucks":""].filter(Boolean).join(" · ");
 $("sgK").innerHTML=[[fleet||"–",`city-wide pool, ${f0(r.vh)} vehicle-hours, ${r.n} runs a day`],[`${Math.round(r.fo*100)} % / ${Math.round(r.fb*100)} %`,"vehicle fill per run, out / back"],
  [`CHF ${f1(o.cst)} / ${f1(o.road)}`,"per pallet, all segments: CST / road at their own frequencies"],[chf(o.margin),"a day for the funicular, incl. value of pharmacy frequency","hi"],
  [`${f1(pk)} at ${String(pkH).padStart(2,"0")}:00`,`containers in the busiest hour (${f1(100*pk/SD.cap_h)} % of 1,800)`]]
  .map(([a,b,c])=>`<div class="${c||""}"><b class="nums">${esc(a)}</b><span>${esc(b)}</span></div>`).join("");
 const when=s=>s==="pharmacy"?(fp===1?"07:00":`07–19, every ${fp===1?"day":f1(12/fp).replace(".0","")+" h"}`):SD.sched[s][String(o.seg[s].f)];
 $("sgTab").innerHTML=`<thead><tr><th>Segment</th><th>Passes a day</th><th>EUP a day</th><th>CST per EUP</th><th>Road per EUP</th><th>Left per EUP</th><th>CHF a day</th></tr></thead><tbody>`+
  segs.map(s=>{const x=o.seg[s];return `<tr><td><span class="sw" style="background:${COL[s]}"></span>${esc(SD.labels[s])} (${SD.counts[s]})<br><span class="mute" style="font-size:13px">${esc(when(s))}</span></td><td>${x.f}</td><td>${f1(x.eup)}</td><td>${f1(x.cst)}</td><td>${f1(x.road)}</td><td class="${x.left>=0?"ok":"no"}">${f1(x.left)}</td><td>${chf(x.sameDay)}</td></tr>`}).join("")+
  `</tbody><tfoot><tr><td>All segments</td><td></td><td>${f1(o.eup)}</td><td>${f1(o.cst)}</td><td>${f1(o.road)}</td><td class="${o.road-o.cst>=0?"ok":"no"}">${f1(o.road-o.cst)}</td><td>${chf(o.logi)}</td></tr></tfoot>`;
 $("sgTabNote").textContent=`Road per EUP is each shipper alone at the same number of waves (${g.ref==="r12"?"pharmacies: trunk to a 12 km platform + vans from there; others":"all"} from 50 km). "CHF a day" is the logistics gap only; the headline adds the pharmacies' value of frequency against today's 2 waves.`;
 const merged=r.m;
 $("sgNote").textContent=(segs.length>1?(merged?"Post and gastro drops ride on the pharmacy pass inside their window: that was the cheaper plan here. ":"Post and gastro run on their own morning (and afternoon) loops: riding on a pharmacy pass would make those runs temperature-controlled (GDP +20 %) and need bigger vehicles, so keeping them apart is cheaper; they still share the hub, its staff and the vehicle pool. "):"")+
  `Shared run cost is split half by stops and half by EUP; stop time goes to the segment that uses it; the GDP uplift to pharmacies; idle and minimum-shift time by busy hours. Routing is sweep + 2-opt per run pattern, not OR-Tools. [OURS]`;
 drawCost();drawDay(r,segs);drawMargin();
 $("sgLeg").innerHTML=segs.map(s=>`<span><i style="background:${COL[s]}"></i>${esc(SD.labels[s])}</span>`).join("")+`<span><i style="background:var(--mute);opacity:.45"></i>lighter = going back up</span>`;
}
function axisLog(v,lo,hi,T,B,H){return T+(H-T-B)*(1-(Math.log(v)-Math.log(lo))/(Math.log(hi)-Math.log(lo)))}
function drawCost(){const s=$("sgCost"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const L=46,R=50,T=16,B=26,F=SD.fp,c=F.map(f=>row(f).seg.pharmacy[C.cst]),rd=F.map(f=>phRoad(row(f),f));
 const lo=Math.max(10,Math.min(...c,...rd)*0.8),hi=Math.max(...rd,...c)*1.1,x=i=>L+(W-L-R)*i/(F.length-1),y=v=>axisLog(v,lo,hi,T,B,H);
 let o="";for(const v of [50,100,200,400,800,1600])if(v>=lo&&v<=hi)o+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v}</text>`;
 const n=F.length-1,pth=a=>F.map((f,i)=>(i?"L":"M")+x(i).toFixed(1)+" "+y(a[i]).toFixed(1)).join("");
 o+=`<path d="${pth(rd)}L${x(n)} ${y(c[n])}${F.map((f,i)=>"L"+x(n-i)+" "+y(c[n-i])).join("")}Z" fill="var(--cst)" fill-opacity=".12"/>`;
 o+=`<path d="${pth(rd)}" fill="none" stroke="var(--road)" stroke-width="2.5"/><path d="${pth(c)}" fill="none" stroke="var(--cst)" stroke-width="3"/>`;
 F.forEach((f,i)=>{if(W>=480||i%2===0||i===n)o+=`<text x="${x(i)}" y="${H-8}" text-anchor="middle" style="${f===g.fp?"fill:var(--ink);font-weight:600":""}">${f}</text>`;
  if(f===g.fp)o+=`<line x1="${x(i)}" x2="${x(i)}" y1="${y(rd[i])}" y2="${y(c[i])}" stroke="var(--ink)" stroke-width="2"/><circle cx="${x(i)}" cy="${y(c[i])}" r="5" fill="var(--cst)"/><circle cx="${x(i)}" cy="${y(rd[i])}" r="5" fill="var(--road)"/>`});
 o+=`<text x="${x(n)+6}" y="${y(rd[n])+4}" style="fill:var(--road)">Road</text><text x="${x(n)+6}" y="${y(c[n])+4}" style="fill:var(--cst)">CST</text><text x="${L}" y="11">CHF per pharmacy pallet (log scale) · passes a day</text>`;
 s.innerHTML=o}
function drawDay(r,segs){const s=$("sgDay"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const L=36,R=8,T=12,B=24,mid=T+(H-T-B)*0.6,inn=Array(24).fill(0),out=Array(24).fill(0);
 for(const sg of segs){r.pi[sg].forEach((v,h)=>inn[h]+=v);r.po[sg].forEach((v,h)=>out[h]+=v)}
 const mx=Math.max(1,...inn)*1.08,mo=Math.max(1,...out)*1.08,bw=(W-L-R)/24,yU=v=>mid-v/mx*(mid-T),yD=v=>mid+v/mo*(H-B-mid);let o="";
 for(let h=0;h<24;h++){const xx=L+h*bw+1,w=Math.max(1,bw-2);let a=0,b=0;
  for(const sg of segs){const vi=r.pi[sg][h],vo=r.po[sg][h];
   if(vi>0){o+=`<rect x="${xx}" y="${yU(a+vi)}" width="${w}" height="${yU(a)-yU(a+vi)}" fill="${COL[sg]}"><title>${String(h).padStart(2,"0")}:00 ${esc(SD.labels[sg])}: ${f1(vi)} in</title></rect>`;a+=vi}
   if(vo>0){o+=`<rect x="${xx}" y="${yD(b)}" width="${w}" height="${yD(b+vo)-yD(b)}" fill="${COL[sg]}" fill-opacity=".45"><title>${String(h).padStart(2,"0")}:00 ${esc(SD.labels[sg])}: ${f1(vo)} back</title></rect>`;b+=vo}}}
 o+=`<line x1="${L}" x2="${W-R}" y1="${mid}" y2="${mid}" stroke="var(--ink)"/><text x="${L-6}" y="${yU(mx/1.08)+4}" text-anchor="end">${f0(mx/1.08)}</text><text x="${L-6}" y="${yD(mo/1.08)+4}" text-anchor="end">${f0(mo/1.08)}</text>`;
 for(let h=0;h<24;h+=W<480?6:3)o+=`<text x="${L+h*bw+bw/2}" y="${H-6}" text-anchor="middle">${String(h).padStart(2,"0")}</text>`;
 o+=`<text x="${W-R}" y="${T+8}" text-anchor="end">containers an hour · of 1,800 each way</text>`;
 s.innerHTML=o}
function drawMargin(){const s=$("sgMargin"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const L=58,R=8,T=16,B=26,F=SD.fp,M=F.map(f=>calc(f).margin),lo=Math.min(0,...M),hi=Math.max(1,...M);
 const y=v=>T+(H-T-B)*(hi-v)/(hi-lo),bw=(W-L-R)/F.length;let o=`<line x1="${L}" x2="${W-R}" y1="${y(0)}" y2="${y(0)}" stroke="var(--ink)"/>`;
 for(const v of [lo,hi])if(v)o+=`<text x="${L-6}" y="${y(v)+4}" text-anchor="end">${f0(v/1000)}k</text>`;
 const best=F[M.indexOf(Math.max(...M))];
 F.forEach((f,i)=>{const v=M[i],xx=L+i*bw+bw*0.15,w=bw*0.7;o+=`<rect x="${xx}" y="${Math.min(y(v),y(0))}" width="${w}" height="${Math.max(1,Math.abs(y(v)-y(0)))}" fill="${v>=0?"var(--cst)":"var(--warn)"}" fill-opacity="${f===g.fp?1:.5}"><title>${f} pharmacy passes: ${chf(v)} a day</title></rect>`;
  if(W>=480||i%2===0||i===F.length-1)o+=`<text x="${xx+w/2}" y="${H-8}" text-anchor="middle" style="${f===g.fp?"fill:var(--ink);font-weight:600":""}">${f}</text>`});
 o+=`<text x="${L}" y="11">CHF a day for the funicular · peaks at ${best} pharmacy passes a day</text>`;s.innerHTML=o}
$("sgF").addEventListener("input",e=>{g.fp=+e.target.value;render()});
fetch("seg.json").then(r=>{if(!r.ok)throw new Error(r.status);return r.json()}).then(d=>{SD=d;
 segBtns("sgSet",[["P","Pharmacies (101)"],["P+Post","+ Post (36)"],["P+Post+Rest","+ Gastro (50)"]],"set");
 segBtns("sgPost",[["1","1 a day"],["2","2 a day"],["4","4 a day"]],"fpost");
 segBtns("sgGas",[["1","1 a day (06–10)"],["2","2 a day (+14–16)"]],"fg");
 segBtns("sgUp",[["0.0","None"],["0.25","+25 %"],["0.5","+50 %"],["1.0","+100 %"]],"up");
 segBtns("sgRef",[["r12","12 km platform"],["r50","50 km direct"]],"ref");
 segBtns("sgVal",[["low","5k"],["mid","12k"],["high","25k"]],"val");
 render();
 const sro=new ResizeObserver(()=>render());sro.observe($("sgCost"));sro.observe($("sgDay"));
}).catch(e=>{$("sgK").innerHTML=`<div><b>–</b><span>Scenario data could not be loaded (${esc(e.message)}).</span></div>`});
}
