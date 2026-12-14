import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import http from "node:http";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

// Serve MapLibre using its ESM browser entry.
const maplibreEntry = fileURLToPath(import.meta.resolve("maplibre-gl"));
const maplibreModule = maplibreEntry;
const maplibreDistDir = path.dirname(maplibreEntry);
const maplibreCss = path.join(maplibreDistDir, "maplibre-gl.css");
const htmlEntry = path.join(root, "render", "cinematic.html");

for (const file of [maplibreModule, maplibreCss, htmlEntry]) {
  if (!fs.existsSync(file)) {
    throw new Error("Required renderer asset is missing: " + file);
  }
}

const out = path.join(root, "output", "cinematic");
fs.mkdirSync(out, { recursive: true });

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".geojson": "application/geo+json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".svg": "image/svg+xml"
};

const server = http.createServer((req, res) => {
  let pathname;
  try {
    pathname = new URL(req.url, "http://localhost").pathname;
  } catch {
    res.writeHead(400).end("Bad request");
    return;
  }

  let file;
  if (pathname === "/") file = htmlEntry;
  else if (pathname.startsWith("/maplibre/")) {
    // Serve the whole dist directory so the module can load its worker
    // (maplibre-gl-worker.mjs) relative to its own URL.
    file = path.resolve(maplibreDistDir, pathname.slice("/maplibre/".length));
  }
  else {
    let relative;
    try {
      relative = decodeURIComponent(pathname).replace(/^\/+/, "");
    } catch {
      res.writeHead(400).end("Bad path");
      return;
    }
    file = path.resolve(root, relative);
  }

  const allowedExact = file === htmlEntry;
  const insideRoot = file.startsWith(root + path.sep);
  const insideMaplibreDist = file.startsWith(maplibreDistDir + path.sep);
  if (!allowedExact && !insideRoot && !insideMaplibreDist) {
    res.writeHead(403).end("Forbidden");
    return;
  }
  if (!fs.existsSync(file) || !fs.statSync(file).isFile()) {
    res.writeHead(404).end("Not found: " + pathname);
    return;
  }
  res.setHeader("Content-Type", MIME[path.extname(file).toLowerCase()] || "application/octet-stream");
  fs.createReadStream(file).pipe(res);
});

await new Promise((resolve, reject) => {
  server.once("error", reject);
  server.listen(4173, "127.0.0.1", resolve);
});

let browser;
try {
  console.log("Local renderer server started.");
  console.log("MapLibre ESM:", maplibreModule);
  console.log("MapLibre CSS:", maplibreCss);

  browser = await chromium.launch({
    headless: true,
    executablePath: process.env.CHROMIUM_EXECUTABLE_PATH || undefined,
    args: [
      "--no-sandbox",
      "--disable-dev-shm-usage",
      "--use-gl=angle",
      "--use-angle=swiftshader",
      "--enable-webgl",
      "--ignore-gpu-blocklist"
    ]
  });

  const page = await browser.newPage({
    viewport: { width: 1080, height: 1920 },
    deviceScaleFactor: 1
  });

  let browserErrors = [];
  page.on("console", message => {
    if (message.type() === "error") {
      browserErrors.push(message.text());
      console.error("[browser]", message.text());
    }
  });
  page.on("pageerror", error => {
    browserErrors.push(error.message);
    console.error("[pageerror]", error.message);
  });
  page.on("requestfailed", request => {
    console.error("[requestfailed]", request.url(), request.failure()?.errorText);
  });

  const durationSeconds =
    Number.parseFloat(process.env.ATLAS_DURATION_SECONDS || "") || 44;

  const response = await page.goto(
    "http://127.0.0.1:4173/?duration=" + encodeURIComponent(durationSeconds),
    {
      waitUntil: "domcontentloaded",
      timeout: 120000
    }
  );
  if (!response || !response.ok()) {
    throw new Error("Renderer HTML failed to load: " + (response?.status() ?? "no response"));
  }

  const mapLibreResponse = await page.request.get("http://127.0.0.1:4173/maplibre/maplibre-gl.mjs");
  if (!mapLibreResponse.ok()) {
    throw new Error("MapLibre browser bundle failed to load: HTTP " + mapLibreResponse.status());
  }

  await page.waitForFunction(
    () => window.atlasReady === true,
    null,
    { timeout: 120000 }
  );

  const readiness = await page.evaluate(() => ({
    maplibre: typeof window.maplibregl,
    renderFrame: typeof window.renderFrame,
    webgl: (() => {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl2") || canvas.getContext("webgl");
      return !!gl;
    })()
  }));

  if (readiness.maplibre !== "object") throw new Error("MapLibre global did not initialize.");
  if (readiness.renderFrame !== "function") throw new Error("window.renderFrame is unavailable.");
  if (!readiness.webgl) throw new Error("WebGL context is unavailable in headless Chromium.");
  if (browserErrors.length) {
    // Tile/source hiccups are logged by the page but must not abort the
    // whole render; readiness above already proved MapLibre + WebGL work.
    console.warn("Non-fatal browser errors during initialization:", browserErrors.join(" | "));
  }

  console.log("MapLibre, WebGL and ATLAS renderer initialized successfully.");

  const fps = 24;
  const smokeFrames = Number.parseInt(process.env.ATLAS_SMOKE_FRAMES || "", 10);
  const total =
    Number.isFinite(smokeFrames) && smokeFrames > 0
      ? smokeFrames
      : Math.ceil(durationSeconds * fps);

  // Remove frames from an earlier (possibly longer) render so the frame
  // count check and the ffmpeg assembly only see this run's frames.
  for (const name of fs.readdirSync(out)) {
    if (/^frame_\d{5}\.jpg$/.test(name)) fs.unlinkSync(path.join(out, name));
  }
  console.log(`Rendering ${total} frames for ${durationSeconds}s at ${fps} fps.`);
  for (let i = 0; i < total; i++) {
    await page.evaluate(t => window.renderFrame(t), i / fps);
    const framePath = path.join(out, "frame_" + String(i).padStart(5, "0") + ".jpg");
    const captureStarted = Date.now();
    await page.screenshot({
      path: framePath,
      type: "jpeg",
      quality: 88,
      timeout: 120000,
      animations: "disabled",
      caret: "hide"
    });
    const captureMs = Date.now() - captureStarted;
    if (i % 12 === 0 || i === total - 1) {
      console.log(`Captured ${i + 1}/${total} (screenshot ${captureMs}ms)`);
    }
  }

  const frames = fs.readdirSync(out).filter(name => /^frame_\d{5}\.jpg$/.test(name));
  if (frames.length !== total) {
    throw new Error(`Expected ${total} frames, found ${frames.length}`);
  }
  console.log(`Rendering completed: ${frames.length} frames.`);
} finally {
  if (browser) await browser.close();
  await new Promise(resolve => server.close(resolve));
}
