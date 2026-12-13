import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import http from "node:http";
import { fileURLToPath } from "node:url";
const root=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const out=path.join(root,"output","cinematic");fs.mkdirSync(out,{recursive:true});
const server=http.createServer((req,res)=>{const p=new URL(req.url,"http://localhost").pathname;const f=p==="/" ? path.join(root,"render/cinematic.html") : p==="/maplibre-gl.js" ? path.join(root,"node_modules/maplibre-gl/dist/maplibre-gl.js") : p==="/maplibre-gl.css" ? path.join(root,"node_modules/maplibre-gl/dist/maplibre-gl.css") : path.join(root,p.replace(/^\\//,""));if(!f.startsWith(root)||!fs.existsSync(f)){res.writeHead(404).end();return;}res.setHeader("Content-Type",f.endsWith(".js")?"text/javascript":f.endsWith(".css")?"text/css":"text/html");fs.createReadStream(f).pipe(res);});
await new Promise(r=>server.listen(4173,"127.0.0.1",r));
const browser=await chromium.launch({headless:true,args:["--no-sandbox","--use-gl=angle","--use-angle=swiftshader"]});
try{const page=await browser.newPage({viewport:{width:1080,height:1920},deviceScaleFactor:1});page.on("console",m=>{if(m.type()==="error")console.error(m.text());});await page.goto("http://127.0.0.1:4173",{waitUntil:"domcontentloaded"});await page.waitForFunction(()=>window.atlasReady===true,{timeout:120000});const fps=24,total=24*fps;for(let i=0;i<total;i++){await page.evaluate(t=>window.renderFrame(t),i/fps);await page.screenshot({path:path.join(out,"frame_"+String(i).padStart(5,"0")+".jpg"),type:"jpeg",quality:92});if(i%48===0)console.log("Captured "+i+"/"+total);}}finally{await browser.close();await new Promise(r=>server.close(r));}