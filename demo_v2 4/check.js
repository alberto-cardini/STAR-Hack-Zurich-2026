const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();const p=await b.newPage({viewport:{width:1100,height:1400}});
const errs=[];p.on('pageerror',e=>errs.push(String(e)));await p.goto('file://'+process.argv[2]);
const v1=await p.textContent('#verdict');const r1=await p.textContent('#price_kpis');
await p.fill('#p1','20');await p.dispatchEvent('#p1','input');const r2=await p.textContent('#price_kpis');
await p.selectOption('#case','low');const v2=await p.textContent('#verdict');
await p.screenshot({path:process.argv[3],fullPage:true});console.log(JSON.stringify({errs,v1,v2,r1,r2},null,1));await b.close()})();
