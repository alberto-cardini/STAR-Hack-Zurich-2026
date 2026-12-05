{
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const f0=v=>Math.round(v).toLocaleString("en-US"),f1=v=>(Math.round(v*10)/10).toFixed(1);
const chf=v=>(v<0?"−":"")+"CHF "+f0(Math.abs(v));
const st={fp:"4",p:0,scale:1,on:{}};
let CD=null;
const hh=h=>String(h).padStart(2,"0")+":00";

function incl(s,rows){return st.on[s]&&rows[s].room>=st.p}
function calc(p,scale){
 const F=CD.fp[st.fp],rows=F.rows;p=p===undefined?st.p:p;scale=scale||st.scale;
 let eup=0,ret=0,pts=0,room=0;const pin=new Array(24).fill(0),pout=new Array(24).fill(0),byIn={},byOut={};
 for(const s of CD.order){if(!(st.on[s]&&rows[s].room>=p))continue;const r=rows[s];
  eup+=r.eup*scale;ret+=r.ret*scale;pts+=r.points;room+=Math.max(0,r.room)*r.eup*scale;
  byIn[s]=F.prof_in[s].map(x=>x*scale);byOut[s]=F.prof_out[s].map(x=>x*scale);
  for(let h=0;h<24;h++){pin[h]+=byIn[s][h];pout[h]+=byOut[s][h]}}
 return {eup,ret,pts,room,pin,pout,byIn,byOut,rev:p*eup}}

function render(){
 if(!CD)return;
 const F=CD.fp[st.fp],rows=F.rows,o=calc();
 $("ctPV").textContent=st.p===0?"not set (show what is left)":`CHF ${st.p} per pallet`;
 $("ctSV").textContent=st.scale===1?"City of Zurich":`${st.scale}× Zurich`;
 const peak=Math.max(...o.pin),ph=o.pin.indexOf(peak),peakOut=Math.max(...o.pout);
 const dayIn=o.eup/(CD.cap_h*24),sat=peak>0?CD.cap_h/peak*st.scale:0;
 $("ctK").innerHTML=[
  [f0(o.pts*(st.scale)),st.scale===1?"delivery points served":"delivery points (scaled)"],
  [f0(o.eup),"pallets a day into the city"],[f0(o.ret),"pallets of returns back up"],
  [`${f1(100*peak/CD.cap_h)} %`,`busiest hour (${hh(ph)} departures, ${f0(peak)} of 1,800)`],
  [`${f1(100*dayIn)} %`,"of the whole day's capacity inbound"],
  st.p>0?[chf(o.rev),`a day for the funicular at CHF ${st.p}/pallet`,"hi"]:[chf(o.room),"a day left for the funicular (each segment at its own maximum)","hi"]
 ].map(([a,b,c])=>`<div class="${c||""}"><b class="nums">${esc(a)}</b><span>${esc(b)}</span></div>`).join("");
 $("ctChartT").textContent=peak>=CD.cap_h?`The ${hh(ph)} departure hour is over capacity: ${f0(peak)} containers for 1,800 slots`:
  `At ${st.scale===1?"Zurich scale":st.scale+"× Zurich"} the line is ${f1(100*dayIn)} % used over the day; the morning peak fills at ${f1(sat)}× Zurich`;
 // segment checkboxes
 $("ctSeg").querySelectorAll("label").forEach(l=>{const s=l.dataset.s;l.classList.toggle("out",st.on[s]&&rows[s].room<st.p);
  l.querySelector("small").textContent=`${f0(rows[s].room)}/EUP`});
 // table
 let T={pts:0,eup:0,ret:0,day:0,cst:0,road:0};
 const body=CD.order.map(s=>{const r=rows[s],c=CD.segs[s],on=st.on[s],joins=on&&r.room>=st.p,k=st.scale;
  const day=st.p>0?(joins?st.p*r.eup*k:0):(joins?Math.max(0,r.room)*r.eup*k:0);
  if(joins){T.pts+=r.points;T.eup+=r.eup*k;T.ret+=r.ret*k;T.day+=day;T.cst+=r.cst*r.eup*k;T.road+=r.road*r.eup*k}
  return `<tr class="${joins?"":"off"}" title="${esc(c.eup_txt+"; "+c.times+"; returns "+Math.round(c.ret*100)+" %; "+c.why)}"><td><span class="sw" style="background:${CD.col[s]}"></span>${esc(c.label)}${s==="food_chain"?' <span class="tag">base load</span>':""}</td><td>${f0(r.points)}</td><td>${f0(r.eup*k)}</td><td>${f0(r.ret*k)}</td><td>${r.f}</td><td>${f1(r.cst)}</td><td>${f1(r.road)}</td><td style="color:${r.room>=0?"var(--cst)":"var(--warn)"};font-weight:600">${f1(r.room)}</td><td>${f0(day)}</td></tr>`}).join("");
 $("ctTab").innerHTML=`<thead><tr><th>Segment</th><th>Points</th><th>Pallets/day</th><th>Returns/day</th><th>Per day</th><th>CST CHF/EUP</th><th>Road CHF/EUP</th><th>Left for main haul</th><th>${st.p>0?"Funicular CHF/day":"Left CHF/day"}</th></tr></thead><tbody>${body}</tbody>
 <tfoot><tr><td>Joining segments</td><td>${f0(T.pts)}</td><td>${f0(T.eup)}</td><td>${f0(T.ret)}</td><td></td><td>${T.eup?f1(T.cst/T.eup):"–"}</td><td>${T.eup?f1(T.road/T.eup):"–"}</td><td>${T.eup?f1((T.road-T.cst)/T.eup):"–"}</td><td>${f0(T.day)}</td></tr></tfoot>`;
 $("ctTabNote").textContent=`CHF per Euro-pallet, full-cost basis, main haul excluded; road = each segment alone from 50 km (chains from their DC), at the segment's own frequency. Pharmacies at ${st.fp} passes a day against road at ${st.fp} waves. Hover a row for its assumptions.`;
 drawDay(o);drawRev();drawMap();
 $("ctHubs").innerHTML=CD.hubs.map((h,i)=>{const v=F.hubs[i]?F.hubs[i].vehicles:h.vehicles;
  return `<div><b>${esc(h.label)}</b>${f0(h.points)} points, ${f0(h.eup_day)} pallets in and ${f0(h.ret_day)} back a day<br>${f0(h.area_m2)} m² needed on a ${f0(h.site_m2)} m² lot ${h.fits?"✓":"(too small)"}<br>${f1(h.staff_fte)} hub FTE, ${h.unloading_points} unloading points (peak ${f0(h.peak_in_eup_h)} pallets/h)<br>${esc(Object.entries(v).map(([k,n])=>n+" "+k.replace("e-cargo bike","bikes").replace("e-van 3.5t","e-vans").replace("e-truck 18t","e-trucks")).join(", "))}</div>`}).join("");
}

function drawDay(o){const s=$("ctDay"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const L=46,R=10,T=12,B=26,mid=T+(H-T-B)*0.62;
 const top=Math.max(CD.cap_h,...o.pin)*1.05,bot=Math.max(CD.cap_h,...o.pout)*1.05;
 const yU=v=>mid-(mid-T)*v/top,yD=v=>mid+(H-B-mid)*v/bot,bw=(W-L-R)/24,x=h=>L+h*bw;
 let g="";
 [0,900,1800].forEach(v=>{g+=`<line x1="${L}" x2="${W-R}" y1="${yU(v)}" y2="${yU(v)}" stroke="var(--line)"/><text x="${L-6}" y="${yU(v)+4}" text-anchor="end">${f0(v)}</text>`});
 g+=`<line x1="${L}" x2="${W-R}" y1="${yD(1800)}" y2="${yD(1800)}" stroke="var(--line)"/><text x="${L-6}" y="${yD(1800)+4}" text-anchor="end">1,800</text>`;
 g+=`<rect x="${L}" y="${yU(1800)}" width="${W-L-R}" height="${yD(1800)-yU(1800)}" fill="none" stroke="var(--cst)" stroke-dasharray="5 5" stroke-opacity=".7"/>`;
 for(let h=0;h<24;h++){let a=0,b=0;
  for(const sg of CD.order){if(!o.byIn[sg])continue;const vi=o.byIn[sg][h],vo=o.byOut[sg][h];
   if(vi>0){g+=`<rect x="${x(h)+1}" y="${yU(a+vi)}" width="${bw-2}" height="${Math.max(0,yU(a)-yU(a+vi))}" fill="${CD.col[sg]}"><title>${esc(CD.segs[sg].label)} ${hh(h)}: ${f0(vi)} in</title></rect>`;a+=vi}
   if(vo>0){g+=`<rect x="${x(h)+1}" y="${yD(b)}" width="${bw-2}" height="${Math.max(0,yD(b+vo)-yD(b))}" fill="${CD.col[sg]}" fill-opacity=".55"><title>${esc(CD.segs[sg].label)} ${hh(h)}: ${f0(vo)} back</title></rect>`;b+=vo}}
  if(a>CD.cap_h)g+=`<rect x="${x(h)+1}" y="${yU(a)}" width="${bw-2}" height="${yU(CD.cap_h)-yU(a)}" fill="none" stroke="var(--warn)" stroke-width="2"/>`;
  if(W>=520||h%3===0)g+=`<text x="${x(h)+bw/2}" y="${H-8}" text-anchor="middle">${W<520?h:hh(h).slice(0,2)}</text>`}
 g+=`<line x1="${L}" x2="${W-R}" y1="${mid}" y2="${mid}" stroke="var(--ink)" stroke-width="1.2"/>`;
 g+=`<text x="${W-R}" y="${yU(1800)-4}" text-anchor="end" style="fill:var(--cst)">capacity 1,800/h each way</text><text x="${L+4}" y="${mid+16}">returns ↓</text><text x="${L+4}" y="${mid-6}">into the city ↑</text>`;
 s.innerHTML=g;
 $("ctLeg").innerHTML=CD.order.filter(sg=>o.byIn[sg]).map(sg=>`<span><i style="background:${CD.col[sg]}"></i>${esc(CD.segs[sg].label)}</span>`).join("")}

function drawRev(){const s=$("ctRev"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const L=64,R=12,T=16,B=30,P=[];for(let p=0;p<=80;p++)P.push([p,calc(p).rev]);
 const mx=Math.max(1,...P.map(q=>q[1]))*1.1,best=P.reduce((a,b)=>b[1]>a[1]?b:a,P[0]);
 const x=p=>L+(W-L-R)*p/80,y=v=>T+(H-T-B)*(1-v/mx);
 const stepv=mx>200000?50000:mx>80000?20000:mx>30000?10000:5000;let g="";
 for(let v=0;v<=mx;v+=stepv)g+=`<line x1="${L}" x2="${W-R}" y1="${y(v)}" y2="${y(v)}" stroke="var(--line)"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v>=1000?f0(v/1000)+"k":v}</text>`;
 for(let p=0;p<=80;p+=W<520?20:10)g+=`<text x="${x(p)}" y="${H-10}" text-anchor="middle">${p}</text>`;
 g+=`<path d="${P.map(([p,v],i)=>(i?"L":"M")+x(p).toFixed(1)+" "+y(v).toFixed(1)).join("")}" fill="none" stroke="var(--cst)" stroke-width="2.5"/>`;
 g+=`<circle cx="${x(best[0])}" cy="${y(best[1])}" r="5" fill="var(--cst)"/><text x="${Math.min(x(best[0])+8,W-150)}" y="${y(best[1])-8}" style="fill:var(--ink);font-weight:600">best: CHF ${best[0]} → ${chf(best[1])}/day</text>`;
 if(st.p>0)g+=`<line x1="${x(st.p)}" x2="${x(st.p)}" y1="${T}" y2="${H-B}" stroke="var(--ink)" stroke-dasharray="3 4"/>`;
 g+=`<text x="${W-R}" y="${H-B-6}" text-anchor="end">main-haul price, CHF per pallet</text>`;
 s.innerHTML=g}

function drawMap(){const s=$("ctMap"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const [la0,lo0]=CD.pts_base,kx=Math.cos(47.38*Math.PI/180);
 let a1=1e9,a2=-1e9,o1=1e9,o2=-1e9;for(const q of CD.pts){a1=Math.min(a1,q[1]);a2=Math.max(a2,q[1]);o1=Math.min(o1,q[2]);o2=Math.max(o2,q[2])}
 const sc=Math.min((W-20)/((o2-o1)*kx),(H-20)/(a2-a1)),cx=(o1+o2)/2,cy=(a1+a2)/2;
 const X=o=>W/2+(o-cx)*kx*sc,Y=a=>H/2-(a-cy)*sc,rows=CD.fp[st.fp].rows;
 let g="";const r=W<520?1.6:2.1;
 for(const q of CD.pts){const sg=CD.order[q[0]],on=st.on[sg]&&rows[sg].room>=st.p;
  g+=`<circle cx="${X(q[2]).toFixed(1)}" cy="${Y(q[1]).toFixed(1)}" r="${r}" fill="${CD.col[sg]}" fill-opacity="${on?0.75:0.12}"/>`}
 CD.hubs.forEach(h=>{const hx=X((h.lon-lo0)*1e4),hy=Y((h.lat-la0)*1e4);
  g+=`<rect x="${hx-9}" y="${hy-9}" width="18" height="18" rx="3" fill="var(--night)" stroke="var(--cst)" stroke-width="3"><title>${esc(h.label)}</title></rect><text x="${hx+13}" y="${hy+4}" style="fill:var(--ink);font-weight:600">${esc(h.label.split(" (")[0].split(",")[0])}</text>`});
 const km=sc*1e4/111320*1000;g+=`<line x1="14" x2="${14+km*2}" y1="${H-16}" y2="${H-16}" stroke="var(--ink)" stroke-width="2"/><text x="14" y="${H-24}">2 km</text><text x="${W-10}" y="${H-10}" text-anchor="end">© OpenStreetMap contributors</text>`;
 s.innerHTML=g}

(async()=>{
 try{const res=await fetch("city.json");CD=await res.json();
  CD.order.forEach(s=>st.on[s]=true);
  $("ctSeg").innerHTML=CD.order.map(s=>`<label class="cchk" data-s="${s}"><input type="checkbox" checked data-s="${s}"><i style="background:${CD.col[s]}"></i>${esc(CD.segs[s].label)}<small></small></label>`).join("");
  $("ctSeg").querySelectorAll("input").forEach(i=>i.addEventListener("change",()=>{st.on[i.dataset.s]=i.checked;render()}));
  $("ctFp").innerHTML=["2","4","6"].map(v=>`<button type="button" data-v="${v}" aria-pressed="${st.fp===v}">${v}</button>`).join("");
  $("ctFp").querySelectorAll("button").forEach(b=>b.addEventListener("click",()=>{st.fp=b.dataset.v;$("ctFp").querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));render()}));
  $("ctP").addEventListener("input",e=>{st.p=+e.target.value;render()});
  $("ctS").addEventListener("input",e=>{st.scale=+e.target.value;render()});
  render();
  const ctRO=new ResizeObserver(()=>{if(CD){const o=calc();drawDay(o);drawRev();drawMap()}});ctRO.observe($("ctDay"));ctRO.observe($("ctMap"));ctRO.observe($("ctRev"));
 }catch(e){$("ctK").innerHTML=`<div><b>–</b><span>The city data could not be loaded (${esc(e.message)}).</span></div>`}
})();
}
