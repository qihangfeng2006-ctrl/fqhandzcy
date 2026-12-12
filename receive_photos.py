# -*- coding: utf-8 -*-
"""手机把选好的照片直接传到 photos/。只在这台电脑的局域网里用。"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote
import re

ROOT = Path(__file__).parent
DEST = ROOT / "photos"
DEST.mkdir(exist_ok=True)
PORT = 8793

PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>把截屏传过来</title>
<style>
  body { margin: 0; font-family: sans-serif; background: #f6e7e4; color: #5c3a42; }
  main { max-width: 28rem; margin: 0 auto; padding: 2rem 1.2rem; }
  h1 { font-size: 1.4rem; font-weight: 600; }
  p { line-height: 1.5; }
  button, label.pick {
    display: block; width: 100%; box-sizing: border-box;
    margin-top: 1rem; padding: 0.9rem 1rem; border: 0; border-radius: 12px;
    background: #e07a8a; color: white; font-size: 1.05rem; text-align: center;
  }
  button[disabled] { opacity: 0.6; }
  #log { margin-top: 1.2rem; white-space: pre-wrap; }
</style>
</head>
<body>
<main>
  <h1>把选好的截屏传过来</h1>
  <p>点下面的按钮，在「文件」里找到那批截屏，全选，然后开始传。传到这台电脑的 photos 文件夹。</p>
  <label class="pick">选择照片<input id="files" type="file" accept="image/*" multiple hidden></label>
  <button id="go" disabled>开始传输</button>
  <div id="log"></div>
</main>
<script>
const input = document.getElementById("files");
const go = document.getElementById("go");
const log = document.getElementById("log");
let files = [];
input.addEventListener("change", () => {
  files = Array.from(input.files || []);
  log.textContent = files.length ? "选了 " + files.length + " 张" : "";
  go.disabled = files.length === 0;
});
go.addEventListener("click", async () => {
  go.disabled = true;
  let done = 0;
  for (const file of files) {
    const body = new FormData();
    body.append("file", file, file.name);
    const res = await fetch("/upload", { method: "POST", body });
    done += 1;
    log.textContent = res.ok
      ? "已传到 " + done + " / " + files.length
      : "第 " + done + " 张失败了";
    if (!res.ok) { go.disabled = false; return; }
  }
  log.textContent = "传完了，一共 " + files.length + " 张。可以回到电脑上了。";
});
</script>
</body>
</html>
"""


def safe_name(name):
    name = Path(unquote(name or "")).name
    name = re.sub(r"[^\w.\- \u4e00-\u9fff]", "_", name).strip(" .")
    return name or "photo"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?", 1)[0] != "/":
            self.send_error(404)
            return
        body = PAGE.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/upload":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        ctype = self.headers.get("Content-Type", "")
        match = re.search(r"boundary=(.+)", ctype)
        if not match:
            self.send_error(400)
            return
        boundary = match.group(1).strip().strip('"').encode()
        saved = 0
        for part in raw.split(b"--" + boundary):
            if b"filename=" not in part or b"\r\n\r\n" not in part:
                continue
            head, data = part.split(b"\r\n\r\n", 1)
            if data.endswith(b"\r\n"):
                data = data[:-2]
            name_match = re.search(br'filename="([^"]*)"', head)
            name = safe_name(name_match.group(1).decode("utf-8", "replace") if name_match else "")
            target = DEST / name
            stem, suffix = target.stem, target.suffix
            n = 2
            while target.exists():
                target = DEST / f"{stem}-{n}{suffix}"
                n += 1
            target.write_bytes(data)
            saved += 1
            print("saved", target.name, len(data))
        body = str(saved).encode()
        self.send_response(200 if saved else 400)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(fmt % args)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    print(f"http://0.0.0.0:{PORT}")
    server.serve_forever()
