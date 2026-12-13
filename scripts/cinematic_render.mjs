import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import http from "node:http";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const require = createRequire(import.meta.url);
const maplibreJs = require.resolve("maplibre-gl");
const maplibreDir = path.dirname(maplibreJs);
const maplibreCss = path.join(maplibreDir, "maplibre-gl.css");
for (const file of [maplibreJs, maplibreCss, path.join(root, "render", "cinematic.html")]) {
  if (!fs.existsSync(file)) throw new Error("Required renderer asset is missing: " + file);
}
const out = path.join(root, "output", "cinematic");
fs.mkdirSync(out, { recursive: true });

const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, "http://localhost").pathname;
  let file;
  if (pathname === "/") file = path.join(root, "render", "cinematic.html");
  else if (pathname === "/maplibre-gl.js") file = maplibreJs;
  else if (pathname === "/maplibre-gl.css") file = maplibreCss;
  else {
    const relative = decodeURIComponent(pathname).replace(/^\/+/, "");
    file = path.resolve(root, relative);
  }
  if (file !== maplibreJs && file !== maplibreCss && !file.startsWith(root + path.sep)) {
    res.writeHead(403).end("Forbidden");
    return;
  }
  if (!fs.existsSync(file) || !fs.statSync(file).isFile()) {
    res.writeHead(404).end("Not found: " + pathname);
    return;
  }
  res.setHeader("Content-Type", file.endsWith(".js") ? "text/javascript; charset=utf-8" : file.endsWith(".css") ? "text/css; charset=utf-8" : "text/html; charset=utf-8");
  fs.createReadStream(file).pipe(res);
});

await new Promise(resolve => server.listen(4173, "127.0.0.1", resolve));
const browser = await chromium.launch({
  headless: true,
  args: ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader"]
});

try {
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  page.on("console", message => { if (message.type() === "error") console.error("[browser]", message.text()); });
  page.on("pageerror", error => console.error("[pageerror]", error.message));
  page.on("requestfailed", request => console.error("[requestfailed]", request.url(), request.failure()?.errorText));
  await page.goto("http://127.0.0.1:4173", { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => window.atlasReady === true, { timeout: 120000 });
  const fps = 24;
  const total = 24 * fps;
  for (let i = 0; i < total; i++) {
    await page.evaluate(t => window.renderFrame(t), i / fps);
    await page.screenshot({ path: path.join(out, "frame_" + String(i).padStart(5, "0") + ".jpg"), type: "jpeg", quality: 92 });
    if (i % 48 === 0) console.log("Captured " + i + "/" + total);
  }
} finally {
  await browser.close();
  await new Promise(resolve => server.close(resolve));
}
