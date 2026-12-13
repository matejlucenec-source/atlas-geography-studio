import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import http from "node:http";
import { fileURLToPath } from "node:url";
import { createRequire } from "node:module";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const require = createRequire(import.meta.url);

const maplibrePkgJson = require.resolve("maplibre-gl/package.json");
const maplibreDistDir = path.join(path.dirname(maplibrePkgJson), "dist");
const maplibreJs = path.join(maplibreDistDir, "maplibre-gl.js");
const maplibreCss = path.join(maplibreDistDir, "maplibre-gl.css");
const htmlEntry = path.join(root, "render", "cinematic.html");

for (const file of [maplibreJs, maplibreCss, htmlEntry]) {
  if (!fs.existsSync(file)) {
    throw new Error("Required renderer asset is missing: " + file);
  }
}

const out = path.join(root, "output", "cinematic");
fs.mkdirSync(out, { recursive: true });

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".geojson": "application/geo+json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".svg": "image/svg+xml"
};

const server = http.createServer((req, res) => {
  const pathname = new URL(req.url, "http://localhost").pathname;
  let file;

  if (pathname === "/") {
    file = htmlEntry;
  } else if (pathname === "/maplibre-gl.js") {
    file = maplibreJs;
  } else if (pathname === "/maplibre-gl.css") {
    file = maplibreCss;
  } else {
    const relative = decodeURIComponent(pathname).replace(/^\/+/, "");
    file = path.resolve(root, relative);
  }

  const allowedExact = file === maplibreJs || file === maplibreCss || file === htmlEntry;
  const insideRoot = file.startsWith(root + path.sep);
  if (!allowedExact && !insideRoot) {
    res.writeHead(403).end("Forbidden");
    return;
  }

  if (!fs.existsSync(file) || !fs.statSync(file).isFile()) {
    res.writeHead(404).end("Not found: " + pathname);
    return;
  }

  const ext = path.extname(file).toLowerCase();
  res.setHeader("Content-Type", MIME[ext] || "application/octet-stream");
  fs.createReadStream(file).pipe(res);
});

await new Promise(resolve => server.listen(4173, "127.0.0.1", resolve));

const browser = await chromium.launch({
  headless: true,
  args: [
    "--no-sandbox",
    "--disable-dev-shm-usage",
    "--use-gl=angle",
    "--use-angle=swiftshader",
    "--enable-webgl",
    "--ignore-gpu-blocklist"
  ]
});

let failedRequests = 0;

try {
  const page = await browser.newPage({
    viewport: { width: 1080, height: 1920 },
    deviceScaleFactor: 1
  });

  page.on("console", message => {
    if (message.type() === "error") {
      console.error("[browser]", message.text());
    }
  });
  page.on("pageerror", error => {
    console.error("[pageerror]", error.message);
  });
  page.on("requestfailed", request => {
    failedRequests += 1;
    console.error("[requestfailed]", request.url(), request.failure()?.errorText);
  });

  await page.goto("http://127.0.0.1:4173", { waitUntil: "domcontentloaded" });
  await page.waitForFunction(() => window.atlasReady === true, { timeout: 120000 });

  const hasMapLibre = await page.evaluate(() => typeof window.maplibregl !== "undefined");
  if (!hasMapLibre) {
    throw new Error("window.maplibregl is undefined after page load");
  }

  const fps = 24;
  const total = 24 * fps;
  for (let i = 0; i < total; i++) {
    await page.evaluate(t => window.renderFrame(t), i / fps);
    const framePath = path.join(out, "frame_" + String(i).padStart(5, "0") + ".jpg");
    await page.screenshot({ path: framePath, type: "jpeg", quality: 92 });
    if (i % 48 === 0 || i === total - 1) {
      console.log(`Captured ${i + 1}/${total} (failedRequests=${failedRequests})`);
    }
  }
} finally {
  await browser.close();
  await new Promise(resolve => server.close(resolve));
}
