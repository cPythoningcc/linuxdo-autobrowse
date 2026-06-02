const http = require("http");
const fs = require("fs");
const path = require("path");

const port = Number(process.env.PORT || 8765);
const root = __dirname;

const server = http.createServer((req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || "127.0.0.1"}`);
  const fileName = url.pathname === "/" ? "index.html" : path.basename(url.pathname);

  if (fileName === "index.html") {
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    res.end(`<!doctype html>
<meta charset="utf-8">
<title>Linux.do userscript install</title>
<style>
body { font: 16px/1.5 system-ui, sans-serif; max-width: 720px; margin: 48px auto; padding: 0 20px; }
a { display: inline-block; padding: 10px 14px; background: #14532d; color: white; border-radius: 8px; text-decoration: none; font-weight: 700; }
code { background: #f3f4f6; padding: 2px 5px; border-radius: 4px; }
</style>
<h1>Install Linux.do Latest Gentle Browser</h1>
<p>Click the link below. Tampermonkey should open an install/update page.</p>
<p><a href="/linuxdo-latest-autobrowse.user.js">Install / Update userscript</a></p>
<p>After installing, open <code>https://linux.do/</code> or <code>https://linux.do/latest</code> and refresh.</p>`);
    return;
  }

  if (!fileName.endsWith(".user.js")) {
    res.writeHead(404);
    res.end("Not found");
    return;
  }

  const filePath = path.join(root, fileName);
  fs.readFile(filePath, "utf8", (error, body) => {
    if (error) {
      res.writeHead(404);
      res.end("Not found");
      return;
    }
    res.writeHead(200, {
      "content-type": "application/javascript; charset=utf-8",
      "cache-control": "no-store",
    });
    res.end(body);
  });
});

server.listen(port, "127.0.0.1", () => {
  console.log(`Serving userscript at http://127.0.0.1:${port}/`);
});
