{
const FD=JSON.parse(document.getElementById("fqdata").textContent);
const $=id=>document.getElementById(id);
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const f0=v=>Math.round(v).toLocaleString("en-US"),f1=v=>(Math.round(v*10)/10).toFixed(1);
const chf=v=>(v<0?"−":"")+"CHF "+f0(Math.abs(v));
const kchf=v=>(v<0?"−":"")+"CHF "+(Math.abs(v)>=1e6?(Math.abs(v)/1e6).toFixed(2)+" M":f0(Math.abs(v)/1000)+"k");
const NP=FD.n_pharm, BASE=FD.base_eup, DAYS=FD.days, R=FD.rates, FS=FD.f, US=FD.u;
const VAN=R.van_h*(1+R.gdp)*(1+R.congestion);            // CHF per van-hour on the loops [CST rates]
const BIKE=R.bike_h;                                     // CHF per bike-hour [modello1 ASS]
// A levers [OURS]
const LEV=[
 ["inv","Stock held per pharmacy (CHF)",200000,"about: turnover ~CHF 2.3 M, ~70 % cost of goods, ~8 stock turns a year"],
 ["slow","Share of stock in slow movers (%)",30,"items a pharmacy keeps only because the next delivery is far away"],
 ["hold","Holding cost (% of stock a year)",20,"capital ~4 %, expiry and obsolescence ~10 %, space ~6 %"],
 ["miss","Requests not in stock (% of turnover)",3,"customer asks for an item the pharmacy does not have"],
 ["lost2","…of which lost at 2 deliveries a day (%)",25,"customer goes elsewhere instead of coming back"],
 ["gm","Gross margin (%)",30,"pharmacy margin on lost sales"],
 ["urg","Urgent courier runs a week (at 2/day)",3,"items fetched by taxi or courier between deliveries"],
 ["price","Price of an urgent run (CHF)",50,"CST data pack: Post 2 h time-window surcharge (a market price)"]];
const lv=Object.fromEntries(LEV.map(l=>[l[0],l[2]]));
// B layers [OURS unless tagged]
const LAY=[
 {id:"restock",name:"Same-day restock",col:"#3b82f6",minF:3,dir:"in",loop:true,
  why:"30 % of pharmacies order one extra roll container (¼ EUP) per extra pass, up to 5 a day (modello1 logic); CHF 50 each (Post 2 h window, CST market price)"},
 {id:"home",name:"Prescription home delivery",col:"#a855f7",minF:4,dir:"in",loop:false,
  why:"4 orders per pharmacy a day go out by cargo bike from the pharmacy; fee CHF 12, bike leg ~12 min"},
 {id:"health",name:"Clinics and doctors' practices",col:"#e11d48",minF:3,dir:"in",loop:true,
  why:"about 200 practices (0.05 EUP) and 10 clinics (1.5 EUP) join the loops, one visit a day; CHF 12 per visit (replaces a B2B parcel/courier)"},
 {id:"cold",name:"Cold-chain fast lane (2–8 °C)",col:"#06b6d4",minF:4,dir:"in",loop:true,
  why:"6 EUP a day of urgent chilled goods in insulated boxes (CHF 8/EUP); CHF 100/EUP, below an urgent temperature-controlled courier"},
 {id:"ret",name:"Returns, expired medicines, lab samples ↑",col:"#f59e0b",minF:1,dir:"out",loop:false,
  why:"totes and returns already ride back on every pass (80 % of volume); adds expired-medicine disposal (CHF 25 per pharmacy a month) and 40 lab-sample pickups a day (CHF 15)"},
 {id:"swap",name:"Pharmacy-to-pharmacy transfers",col:"#84cc16",minF:4,dir:"none",loop:true,
  why:"0.2 transfers per pharmacy a day (0.05 EUP) on the next pass instead of a taxi (CHF 30); loops only, uses no funicular slots"}];
const on=Object.fromEntries(LAY.map(l=>[l.id,true]));
const st={f:4,ref:"r12"};

function cstAt(f,u){const t=FD.cst[f];let i=0;while(i<US.length-2&&u>US[i+1])i++;
 const a=t[String(US[i]).includes(".")?String(US[i]):US[i].toFixed(1)],b=t[String(US[i+1]).includes(".")?String(US[i+1]):US[i+1].toFixed(1)];
 const w=Math.max(0,Math.min(1.5,(u-US[i])/(US[i+1]-US[i])));const L=(x,y)=>x+(y-x)*w;
 return {day:L(a.day,b.day),fill_out:L(a.fill_out,b.fill_out),fill_back:L(a.fill_back,b.fill_back),ret:L(a.ret_day,b.ret_day),veh:Math.round(L(a.vehicles,b.vehicles)),bikes:w<.5?a.bikes:b.bikes,vans:w<.5?a.vans:b.vans,trucks:w<.5?a.trucks:b.trucks,loops:w<.5?a.loops:b.loops}}
function A(f){const D=lv.inv*8/300,stock=x=>D/(2*x)+D*Math.sqrt(1/x+0.5),del=x=>0.5*Math.max(0,1-2/x);
 const inv=((stock(2)-stock(f))+lv.inv*lv.slow/100*(del(f)-del(2)))*lv.hold/100;
 const turnover=lv.inv*8/(1-lv.gm/100),lost=x=>lv.lost2/100*Math.sqrt(2/x);
 const sales=turnover*lv.miss/100*(lost(2)-lost(f))*lv.gm/100;
 const urgent=lv.urg*50*(1-2/f)*lv.price;
 const yr=inv+sales+urgent;return {inv,sales,urgent,yr,day:yr*NP/DAYS}}
function vols(f){const v={};for(const l of LAY){let e=0;if(on[l.id]&&f>=l.minF){
 if(l.id==="restock")e=NP*0.3*Math.min(5,f-2)*0.25;
 if(l.id==="home")e=NP*4*0.01;
 if(l.id==="health")e=200*0.05+10*1.5;
 if(l.id==="cold")e=6;
 if(l.id==="ret")e=2;
 if(l.id==="swap")e=NP*0.2*0.05;}v[l.id]=e}return v}
function calc(f){
 const v=vols(f),loopE=LAY.filter(l=>l.loop).reduce((s,l)=>s+v[l.id],0),u=loopE/BASE;
 const c0=cstAt(f,0),cu=cstAt(f,u),extra=Math.max(0,cu.day-c0.day);
 const share=id=>loopE?v[id]/loopE*extra:0;const B={};
 const act=id=>on[id]&&f>=LAY.find(l=>l.id===id).minF;
 B.restock=act("restock")?NP*0.3*Math.min(5,f-2)*50-share("restock"):0;
 B.home=act("home")?NP*4*(12-(12/60*BIKE+1.5*R.bike_km)-0.17):0;
 B.health=act("health")?210*12-210*4/60*VAN-share("health"):0;
 B.cold=act("cold")?6*(100-R.coolbox_chf_eup)-share("cold"):0;
 B.ret=act("ret")?NP*25*12/DAYS+40*15-40*2/60*VAN:0;
 B.swap=act("swap")?NP*0.2*30-NP*0.2*2*2/60*VAN-share("swap"):0;
 const a=A(f),ref=st.ref==="r12"?FD.road_today.r12:FD.road_today.r50,C=ref-c0.day;
 const Bt=Object.values(B).reduce((s,x)=>s+x,0);
 const inDay=BASE+v.restock+v.home+v.health+v.cold,outDay=cu.ret+(on.ret?v.ret:0);
 return {f,v,u,B,Bt,A:a,C,tot:a.day+Bt+C,c0,cu,inDay,outDay}}

function profile(r){const n=r.f,inH=Array(24).fill(0),outH=Array(24).fill(0),parts={};
 const add=(arr,key,h,x)=>{h=Math.max(0,Math.min(23,Math.floor(h)));arr[h]+=x;(parts[key]=parts[key]||Array(24).fill(0))[h]+=x};
 const pass=i=>7+i*12/n;
 for(let i=0;i<n;i++){const t=pass(i);
  add(inH,"base",t-1.9,BASE/n);
  for(const l of LAY){const e=r.v[l.id];if(!e||l.dir!=="in")continue;add(inH,l.id,t-1.9,e/n)}
  add(outH,"back",t+1.5,(r.cu.ret)/n);if(r.v.ret)add(outH,"ret",t+1.5,r.v.ret/n)}
 return {inH,outH,parts}}

const COLA="var(--cst)",COLC="var(--road)",COLBASE="#2f6fde";
function render(){
 const f=st.f,r=calc(f);$("fqFV").textContent=f;$("fqF").value=f;
 const joined=LAY.filter(l=>r.v[l.id]&&l.dir!=="none"&&l.id!=="ret").map(l=>l.name.charAt(0).toLowerCase()+l.name.slice(1));
 const hin=r.inDay/12,hout=r.outDay/12;
 $("fqSent").innerHTML=`With <b>${f} pass${f>1?"es":""} a day</b> each pharmacy ${r.A.yr>=0?"saves":"loses"} <b>${chf(Math.abs(r.A.yr))} a year</b>`+
  (joined.length?`, and on the same loops ${esc(joined.join(", ").replace(/, ([^,]*)$/," and $1"))} join`:"")+
  `, adding <b>${f1(hin)} containers an hour</b> into the city and <b>${f1(hout)}</b> back up the line.`;
 $("fqTot").textContent=(r.tot<0?"−":"+")+"CHF "+f0(Math.abs(r.tot));
 $("fqTotSub").textContent=`a day for the funicular vs today (${kchf(r.tot*DAYS)} a year)`;
 $("fqTot").style.color=r.tot>=0?"var(--cst)":"var(--warn)";
 const rows=[["A Value of frequency to pharmacies",r.A.day,COLA],...LAY.map(l=>["B "+l.name,r.B[l.id],l.col]),["C Logistics vs today's road",r.C,COLC]];
 const mx=Math.max(1,...rows.map(x=>Math.abs(x[1])));
 $("fqRows").innerHTML=rows.map(([n,v,c])=>{const w=Math.abs(v)/mx*50;return `<div class="fqrow"><span>${esc(n)}</span><span class="bar"><i style="left:${v>=0?50:50-w}%;width:${w}%;background:${c};opacity:${v?1:.2}"></i><i style="left:50%;width:1px;background:var(--ink)"></i></span><span class="v">${v?chf(v):"–"}</span></div>`}).join("");
 const fleet=[r.cu.bikes?r.cu.bikes+" bikes":"",r.cu.vans?r.cu.vans+" vans":"",r.cu.trucks?r.cu.trucks+" e-trucks":""].filter(Boolean).join(", ");
 $("fqK").innerHTML=[[`${f1(hin)} / ${f1(hout)}`,"containers an hour in / back (of 1,800 each way)"],[`${Math.round(r.cu.fill_out*100)} % / ${Math.round(r.cu.fill_back*100)} %`,"loop fill out / back"],[`${f0(r.inDay)}`,"EUP a day into the city"],[`${r.cu.loops} loops, all segments`,fleet||"–"],[`${(12*60/f).toFixed(0)} min`,"between passes, 07–19"]].map(([a,b])=>`<div><b class="nums">${esc(a)}</b><span>${esc(b)}</span></div>`).join("");
 drawGain();drawDay(r);table();
}
function drawGain(){const s=$("fqGain"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const L=56,Rm=8,T=14,B=26,all=FS.map(calc);
 const pos=all.map(r=>r.A.day*(r.A.day>0)+LAY.reduce((t,l)=>t+Math.max(0,r.B[l.id]),0)+Math.max(0,r.C));
 const neg=all.map(r=>Math.min(0,r.A.day)+LAY.reduce((t,l)=>t+Math.min(0,r.B[l.id]),0)+Math.min(0,r.C));
 let hi=Math.max(1000,...pos),lo=Math.min(0,...neg);const st0=hi-lo>40000?10000:hi-lo>16000?5000:2000;hi=Math.ceil(hi/st0)*st0;lo=Math.floor(lo/st0)*st0;
 const y=v=>T+(H-T-B)*(hi-v)/(hi-lo),bw=(W-L-Rm)/FS.length;let o="";
 for(let v=lo;v<=hi;v+=st0)o+=`<line x1="${L}" x2="${W-Rm}" y1="${y(v)}" y2="${y(v)}" stroke="${v===0?"var(--ink)":"var(--line)"}"/><text x="${L-6}" y="${y(v)+4}" text-anchor="end">${v/1000}k</text>`;
 all.forEach((r,i)=>{const x=L+i*bw+bw*0.14,w=bw*0.72;let up=0,dn=0;
  const seg=(v,c)=>{if(!v)return;if(v>0){o+=`<rect x="${x}" y="${y(up+v)}" width="${w}" height="${y(up)-y(up+v)}" fill="${c}" fill-opacity="${r.f===st.f?1:.55}"/>`;up+=v}else{o+=`<rect x="${x}" y="${y(dn)}" width="${w}" height="${y(dn+v)-y(dn)}" fill="${c}" fill-opacity="${r.f===st.f?1:.55}"/>`;dn+=v}};
  seg(r.C,COLC);seg(r.A.day,COLA);LAY.forEach(l=>seg(r.B[l.id],l.col));
  if(W>=520||i%2===0||i===FS.length-1)o+=`<text x="${x+w/2}" y="${H-8}" text-anchor="middle" style="${r.f===st.f?"fill:var(--ink);font-weight:600":""}">${r.f}</text>`});
 const pts=all.map((r,i)=>`${L+i*bw+bw/2},${y(r.tot)}`).join(" ");
 o+=`<polyline points="${pts}" fill="none" stroke="var(--ink)" stroke-width="2"/>`+all.map((r,i)=>`<circle cx="${L+i*bw+bw/2}" cy="${y(r.tot)}" r="${r.f===st.f?5:3}" fill="var(--bg)" stroke="var(--ink)" stroke-width="2"><title>${r.f} a day: ${chf(r.tot)}</title></circle>`).join("");
 const best=all.reduce((a,b)=>b.tot>a.tot?b:a);
 o+=`<text x="${L+4}" y="${T+10}">CHF a day · net total (line) peaks at ${best.f} a day</text>`;
 s.innerHTML=o;
 $("fqLegG").innerHTML=[["A Frequency value",COLA],["C Logistics delta",COLC],...LAY.map(l=>[l.name,l.col])].map(([n,c])=>`<span><i style="background:${c}"></i>${esc(n)}</span>`).join("")+`<span><i style="background:var(--ink);height:2px;vertical-align:4px"></i>Net total</span>`}
function drawDay(r){const s=$("fqDay"),W=s.clientWidth,H=s.clientHeight;if(!W)return;
 const p=profile(r),L=40,Rm=8,T=12,B=24,mx=Math.max(4,...p.inH,...p.outH)*1.1,mid=T+(H-T-B)/2;
 const yU=v=>mid-(mid-T)*v/mx,yD=v=>mid+(H-B-mid)*v/mx,bw=(W-L-Rm)/24;let o="";
 const colOf=k=>k==="base"?COLBASE:k==="back"?"#9aa3ad":(LAY.find(l=>l.id===k)||{}).col;
 for(let h=0;h<24;h++){let a=0,b=0;
  for(const k of ["base",...LAY.map(l=>l.id)]){const v=(p.parts[k]&&k!=="ret"?p.parts[k][h]:0);if(v>0){o+=`<rect x="${L+h*bw+1}" y="${yU(a+v)}" width="${bw-2}" height="${yU(a)-yU(a+v)}" fill="${colOf(k)}"/>`;a+=v}}
  for(const k of ["back","ret"]){const v=p.parts[k]?p.parts[k][h]:0;if(v>0){o+=`<rect x="${L+h*bw+1}" y="${yD(b)}" width="${bw-2}" height="${yD(b+v)-yD(b)}" fill="${colOf(k)}"/>`;b+=v}}}
 o+=`<line x1="${L}" x2="${W-Rm}" y1="${mid}" y2="${mid}" stroke="var(--ink)"/><text x="${L-6}" y="${yU(mx/1.1)+4}" text-anchor="end">${f0(mx/1.1)}</text><text x="${L-6}" y="${yD(mx/1.1)+4}" text-anchor="end">${f0(mx/1.1)}</text>`;
 o+=`<text x="${W-Rm}" y="${T+10}" text-anchor="end">into the city ↓</text><text x="${W-Rm}" y="${H-B-6}" text-anchor="end">back up ↑</text>`;
 o+=`<text x="${L+4}" y="${T+10}">${f1(Math.max(...p.inH)/FD.cap_h*100)} % of 1,800/h at the busiest hour</text>`;
 for(let h=0;h<24;h+=W<480?6:3)o+=`<text x="${L+h*bw+bw/2}" y="${H-6}" text-anchor="middle">${String(h).padStart(2,"0")}</text>`;
 s.innerHTML=o;
 $("fqLegD").innerHTML=[["Pharmacy orders",COLBASE],...LAY.filter(l=>l.dir==="in").map(l=>[l.name,l.col]),["Totes and returns ↑","#9aa3ad"],["Lab samples, disposal ↑",LAY.find(l=>l.id==="ret").col]].map(([n,c])=>`<span><i style="background:${c}"></i>${esc(n)}</span>`).join("")}
function table(){const rows=FS.map(calc);
 $("fqTab").innerHTML=`<thead><tr><th>Passes a day</th><th>A value</th><th>B new flows</th><th>C logistics</th><th>Net / day</th><th>CST loops / day</th><th>Road 12 km same f</th><th>Road 50 km same f</th><th>In / back per h</th></tr></thead><tbody>`+
 rows.map(r=>`<tr class="${r.f===st.f?"sel":""}"><td>${r.f}</td><td>${f0(r.A.day)}</td><td>${f0(r.Bt)}</td><td>${f0(r.C)}</td><td>${f0(r.tot)}</td><td>${f0(r.c0.day)}</td><td>${f0(FD.road12[r.f].day)}</td><td>${f0(FD.road50[r.f].day)}</td><td>${f1(r.inDay/12)} / ${f1(r.outDay/12)}</td></tr>`).join("")+`</tbody>`}

$("fqLayers").innerHTML=LAY.map(l=>`<label class="chk"><input type="checkbox" id="fqL_${l.id}" checked><span class="sw" style="background:${l.col};margin-top:3px"></span><span>${esc(l.name)} <small>from ${l.minF} a day · ${esc(l.why)}</small></span></label>`).join("");
LAY.forEach(l=>$("fqL_"+l.id).addEventListener("change",e=>{on[l.id]=e.target.checked;render()}));
$("fqRef").innerHTML=[["r12","Platform 12 km (realistic)"],["r50","Direct 50 km (CST ref.)"]].map(([k,t])=>`<button type="button" data-k="${k}" aria-pressed="${st.ref===k}">${esc(t)}</button>`).join("");
$("fqRef").querySelectorAll("button").forEach(b=>b.addEventListener("click",()=>{st.ref=b.dataset.k;$("fqRef").querySelectorAll("button").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));render()}));
$("fqLev").innerHTML=LEV.map(([k,n,v,why])=>`<label for="fqV_${k}">${esc(n)}<input type="number" id="fqV_${k}" value="${v}" min="0" step="any"><span class="hint">${esc(why)}</span></label>`).join("");
LEV.forEach(([k])=>$("fqV_"+k).addEventListener("input",e=>{const x=parseFloat(e.target.value);if(isFinite(x)&&x>=0){lv[k]=x;render()}}));
$("fqTrunk").textContent=f1(FD.road_today.trunk_per_eup);
$("fqF").addEventListener("input",e=>{st.f=+e.target.value;render()});
const fro=new ResizeObserver(()=>{drawGain();drawDay(calc(st.f))});fro.observe($("fqGain"));fro.observe($("fqDay"));
render();
window.__fq={calc,A,vols,FD};
}
