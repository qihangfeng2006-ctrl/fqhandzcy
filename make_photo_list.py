# -*- coding: utf-8 -*-
"""照片对照表。直接在表里写背面，会写回 photos.csv 并更新墙上的字。"""

import csv
import html
import json
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
TABLE = ROOT / "photos.csv"
OUT = ROOT / "photo-list.html"
THUMBS = ROOT / "thumbs"
PORT = int(__import__("os").environ.get("PHOTO_LIST_PORT", "8796"))
FIELDS = ["file", "date", "note"]
SAVE_LOCK = threading.Lock()
REBUILD_LOCK = threading.Lock()
REBUILD_TIMER = None


def shown_date(date):
    if len(date) == 10 and date[4] == "-" and date[7] == "-":
        return f"{int(date[5:7])}月{int(date[8:10])}日"
    return "没有日期"


def main():
    with TABLE.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    rows.sort(key=lambda row: (row.get("date") or "9999", row.get("file") or ""))
    body = []
    for row in rows:
        name = row.get("file") or ""
        date = (row.get("date") or "").strip()
        note = (row.get("note") or "").strip()
        thumb = "thumbs/" + Path(name).with_suffix(".jpg").as_posix()
        body.append(
            "<tr>"
            f'<td class="pic"><img src="{html.escape(thumb)}" alt=""></td>'
            f'<td class="when">{html.escape(shown_date(date))}<small>{html.escape(date)}</small></td>'
            f'<td class="file"><code>{html.escape(name)}</code></td>'
            '<td class="note">'
            f'<textarea data-file="{html.escape(name)}" rows="2">{html.escape(note)}</textarea>'
            '<span class="state"></span>'
            "</td>"
            "</tr>"
        )
    page = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>照片对照表</title>
<style>
  body {{ margin: 0; background: #f6eee9; color: #5c3a42; font-family: "Microsoft YaHei", sans-serif; }}
  header {{ position: sticky; top: 0; z-index: 2; background: #fff8f4; padding: 16px 24px; border-bottom: 1px solid #f0d5dc; }}
  h1 {{ margin: 0; font-size: 20px; font-weight: 600; }}
  p {{ margin: 6px 0 0; font-size: 13px; }}
  table {{ width: 100%; border-collapse: collapse; }}
  th, td {{ text-align: left; padding: 10px 16px; border-bottom: 1px solid #f0e0e4; vertical-align: middle; }}
  th {{ font-size: 12px; font-weight: 600; color: #a06a78; }}
  img {{ width: 72px; height: 96px; object-fit: cover; border-radius: 8px; display: block; background: #eadfdc; }}
  .when small {{ display: block; color: #b08993; font-size: 12px; }}
  code {{ font-family: Consolas, monospace; font-size: 13px; }}
  tr:hover {{ background: #fff8f4; }}
  textarea {{
    width: 100%;
    min-width: 16rem;
    box-sizing: border-box;
    border: 1px solid #f0d5dc;
    border-radius: 8px;
    padding: 8px 10px;
    font: inherit;
    color: inherit;
    background: #fff;
    resize: vertical;
  }}
  textarea:focus {{ outline: 2px solid #e7a3b3; border-color: transparent; }}
  textarea.is-saving {{ opacity: 0.7; }}
  .state {{ display: block; min-height: 1.2em; margin-top: 4px; font-size: 12px; color: #b08993; }}
  .state.is-ok {{ color: #7a8f5a; }}
  .state.is-bad {{ color: #b05060; }}
</style>
</head>
<body>
<header>
  <h1>照片对照表</h1>
  <p>直接写在右边。写完点到旁边，等出现「已写到背面」再写下一条。一共 {len(rows)} 张。</p>
</header>
<table>
<thead><tr><th>照片</th><th>日期</th><th>文件名</th><th>背面的字</th></tr></thead>
<tbody>
{chr(10).join(body)}
</tbody>
</table>
<script>
const queue = [];
let busy = false;

async function flush() {{
  if (busy) return;
  busy = true;
  while (queue.length) {{
    const job = queue.shift();
    const box = job.box;
    const state = box.parentElement.querySelector(".state");
    const note = box.value.trim();
    box.classList.add("is-saving");
    state.className = "state";
    state.textContent = "正在保存";
    try {{
      const res = await fetch("/note", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify({{ file: box.dataset.file, note }})
      }});
      if (res.ok) {{
        state.className = "state is-ok";
        state.textContent = "已写到背面";
      }} else {{
        state.className = "state is-bad";
        state.textContent = "没保存上，再点一下旁边试试";
      }}
    }} catch (error) {{
      state.className = "state is-bad";
      state.textContent = "没保存上，确认打开的是 http://127.0.0.1:8796/photo-list.html";
    }}
    box.classList.remove("is-saving");
  }}
  busy = false;
}}

function enqueue(box) {{
  const exists = queue.find((job) => job.box === box);
  if (exists) return;
  queue.push({{ box }});
  flush();
}}

document.querySelectorAll("textarea").forEach((box) => {{
  box.addEventListener("change", () => enqueue(box));
  box.addEventListener("blur", () => {{
    if (box.dataset.last !== box.value) enqueue(box);
  }});
  box.addEventListener("input", () => {{
    box.dataset.last = box.value;
    const state = box.parentElement.querySelector(".state");
    if (state.textContent === "已写到背面") {{
      state.className = "state";
      state.textContent = "还没保存";
    }}
  }});
}});
</script>
</body>
</html>
"""
    OUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUT.name} ({len(rows)})", flush=True)


def rebuild_wall():
    import build

    with REBUILD_LOCK:
        for attempt in range(5):
            try:
                build.main()
                return
            except OSError:
                traceback.print_exc()
                threading.Event().wait(0.35 * (attempt + 1))
        print("rebuild_wall failed after retries", flush=True)


def schedule_rebuild():
    global REBUILD_TIMER

    def run():
        global REBUILD_TIMER
        REBUILD_TIMER = None
        rebuild_wall()

    with SAVE_LOCK:
        if REBUILD_TIMER is not None:
            REBUILD_TIMER.cancel()
        REBUILD_TIMER = threading.Timer(0.6, run)
        REBUILD_TIMER.daemon = True
        REBUILD_TIMER.start()


def save_note(filename, note):
    with SAVE_LOCK:
        with TABLE.open(encoding="utf-8-sig", newline="") as handle:
            rows = list(csv.DictReader(handle))
        found = False
        for row in rows:
            if row.get("file") == filename:
                row["note"] = note
                found = True
                break
        if not found:
            return False
        tmp = TABLE.with_suffix(".csv.tmp")
        with tmp.open("w", encoding="utf-8-sig", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(rows)
        tmp.replace(TABLE)
    schedule_rebuild()
    return True


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/photo-list.html"):
            with SAVE_LOCK:
                main()
            body = OUT.read_bytes()
            self._send(200, "text/html; charset=utf-8", body)
            return
        if path.startswith("/thumbs/"):
            target = (ROOT / path.lstrip("/")).resolve()
            if THUMBS.resolve() in target.parents and target.is_file():
                self._send(200, "image/jpeg", target.read_bytes())
                return
        self.send_error(404)

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/note":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            filename = Path(str(payload.get("file") or "")).name
            note = str(payload.get("note") or "").strip()
            ok = bool(filename) and save_note(filename, note)
        except Exception:
            traceback.print_exc()
            ok = False
        body = b"ok" if ok else b"no"
        self._send(200 if ok else 400, "text/plain; charset=utf-8", body)

    def _send(self, status, content_type, body):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print(fmt % args, flush=True)


def serve():
    main()
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"http://127.0.0.1:{PORT}/photo-list.html", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    serve()
