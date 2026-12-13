import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import http from "node:http";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const out = path.join(root, "output", "cinematic");
fs.mkdirSync(out, { recursive: true });

const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, "http://localhost").pathname;
  let file;
  if (pathname === "/") file = path.join(root, "render", "cinematic.html");
  else if (pathname === "/maplibre-gl.js") file = path.join(root, "node_modules", "maplibre-gl", "dist", "maplibre-gl.js");
  else if (pathname === "/maplibre-gl.css") file = path.join(root, "node_modules", "maplibre-gl", "dist", "maplibre-gl.css");
  else {
    const relative = decodeURIComponent(pathname).replace(/^\/+/, "");
    file = path.resolve(root, relative);
  }
  if (!file.startsWith(root + path.sep) || !fs.existsSync(file) || !fs.statSync(file).isFile()) {
    res.writeHead(404).end("Not found");
    return;
  }
  res.setHeader("Content-Type", file.endsWith(".js") ? "text/javascript" : file.endsWith(".css") ? "text/css" : "text/html");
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
