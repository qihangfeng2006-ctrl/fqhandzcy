# -*- coding: utf-8 -*-
"""信的维护页。用来看已有的信，并往后面加新的。"""

import html
import json
import re
import threading
import traceback
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
LETTERS = ROOT / "letters.md"
PORT = int(__import__("os").environ.get("LETTER_LIST_PORT", "8801"))
DAY_HEAD = re.compile(
    r"^(?:#\s*)?(?:(20\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2}))?\s*Day\s*[:：]?\s*(\d+)\s*[:：]?\s*(.*)$",
    re.IGNORECASE,
)
SAVE_LOCK = threading.Lock()


def iso_date(year, month, day):
    return f"{int(year):04d}-{int(month):02d}-{int(day):02d}"


def parse_rows():
    if not LETTERS.exists():
        return []
    lines = LETTERS.read_text(encoding="utf-8").splitlines()
    pieces = []
    current = None
    for line in lines:
        match = DAY_HEAD.match(line.strip())
        if match:
            year, month, day, number, rest = match.groups()
            current = {
                "num": int(number),
                "explicit": iso_date(year, month, day) if year else "",
                "buf": [rest] if rest else [],
            }
            pieces.append(current)
        elif current is not None:
            current["buf"].append(line)

    base = None
    for piece in pieces:
        if piece["explicit"]:
            when = datetime.strptime(piece["explicit"], "%Y-%m-%d")
            base = when - timedelta(days=piece["num"] - 1)
            break
    if base is None:
        base = datetime(2026, 8, 28)

    rows = []
    for piece in pieces:
        if piece["explicit"]:
            when = datetime.strptime(piece["explicit"], "%Y-%m-%d")
            base = when - timedelta(days=piece["num"] - 1)
        else:
            when = base + timedelta(days=piece["num"] - 1)
        text = "\n".join(piece["buf"]).strip()
        title = ""
        body = text
        titled = re.match(r"[《「]([^》」]*)[》」]\s*(.*)", text, re.S)
        if titled:
            title = titled.group(1).strip()
            body = titled.group(2).strip()
        rows.append(
            {
                "num": piece["num"],
                "date": when.strftime("%Y-%m-%d"),
                "title": title,
                "preview": body.replace("\n", " ")[:48],
            }
        )
    rows.sort(key=lambda row: row["num"])
    return rows


def rebuild():
    import build

    build.main()


def page_html():
    rows = parse_rows()
    next_num = max((row["num"] for row in rows), default=0) + 1
    next_date = (datetime(2026, 8, 28) + timedelta(days=next_num - 1)).strftime("%Y-%m-%d")
    cards = []
    for row in reversed(rows):
        cards.append(
            "<article class=\"card\">"
            f"<header><strong>Day{row['num']}</strong><span>{html.escape(row['date'])}</span>"
            f"<em>{html.escape(row['title'] or '没有标题')}</em></header>"
            f"<p>{html.escape(row['preview'] or '（空）')}</p>"
            "</article>"
        )
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>信的维护</title>
<style>
  body {{ margin: 0; background: #f6eee9; color: #5c3a42; font-family: "Microsoft YaHei", sans-serif; }}
  header.top {{ position: sticky; top: 0; z-index: 2; background: #fff8f4; padding: 16px 24px; border-bottom: 1px solid #f0d5dc; }}
  h1 {{ margin: 0; font-size: 20px; font-weight: 600; }}
  .hint {{ margin: 6px 0 0; font-size: 13px; color: #a06a78; }}
  main {{ display: grid; grid-template-columns: minmax(280px, 420px) 1fr; gap: 20px; padding: 20px 24px 40px; }}
  form, .list {{ background: #fff8f4; border: 1px solid #f0d5dc; border-radius: 16px; padding: 16px; }}
  label {{ display: block; margin: 12px 0 6px; font-size: 13px; color: #a06a78; }}
  input, textarea {{ width: 100%; box-sizing: border-box; border: 1px solid #f0d5dc; border-radius: 10px; padding: 10px 12px; font: inherit; color: inherit; background: #fff; }}
  textarea {{ min-height: 240px; resize: vertical; line-height: 1.6; }}
  button {{ margin-top: 16px; width: 100%; border: 0; border-radius: 12px; padding: 12px 14px; background: #e07a8a; color: #fff; font-size: 15px; }}
  button[disabled] {{ opacity: 0.6; }}
  .state {{ min-height: 1.4em; margin-top: 10px; font-size: 13px; color: #a06a78; }}
  .state.is-ok {{ color: #7a8f5a; }}
  .state.is-bad {{ color: #b05060; }}
  .list {{ max-height: calc(100vh - 120px); overflow: auto; }}
  .card {{ padding: 12px 0; border-bottom: 1px solid #f0e0e4; }}
  .card:last-child {{ border-bottom: 0; }}
  .card header {{ display: flex; flex-wrap: wrap; gap: 8px 12px; align-items: baseline; }}
  .card strong {{ color: #e07a8a; }}
  .card span {{ color: #b08993; font-size: 12px; }}
  .card em {{ font-style: normal; }}
  .card p {{ margin: 8px 0 0; color: #7a5560; font-size: 13px; line-height: 1.5; }}
  @media (max-width: 860px) {{ main {{ grid-template-columns: 1fr; }} .list {{ max-height: none; }} }}
</style>
</head>
<body>
<header class="top">
  <h1>信的维护</h1>
  <p class="hint">左边加新的一封。下一天默认是 Day{next_num}。现在一共 {len(rows)} 封。</p>
</header>
<main>
  <form id="add">
    <label for="num">Day</label>
    <input id="num" name="num" type="number" min="1" value="{next_num}" required>
    <label for="date">对应日期</label>
    <input id="date" name="date" type="date" value="{next_date}">
    <label for="title">标题</label>
    <input id="title" name="title" placeholder="例如：还有20天">
    <label for="body">正文</label>
    <textarea id="body" name="body" placeholder="把这一天的信贴在这里" required></textarea>
    <button type="submit" id="go">加到信里</button>
    <div class="state" id="state"></div>
  </form>
  <section class="list">
    {"".join(cards) if cards else "<p>还没有信。</p>"}
  </section>
</main>
<script>
const form = document.getElementById("add");
const state = document.getElementById("state");
const go = document.getElementById("go");
form.addEventListener("submit", async (event) => {{
  event.preventDefault();
  go.disabled = true;
  state.className = "state";
  state.textContent = "正在保存";
  const payload = {{
    num: Number(document.getElementById("num").value),
    date: document.getElementById("date").value,
    title: document.getElementById("title").value.trim(),
    body: document.getElementById("body").value.trim()
  }};
  try {{
    const res = await fetch("/letter", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify(payload)
    }});
    const text = await res.text();
    if (!res.ok) {{
      state.className = "state is-bad";
      state.textContent = text || "没保存上";
      go.disabled = false;
      return;
    }}
    state.className = "state is-ok";
    state.textContent = "已加进去，正在刷新";
    location.reload();
  }} catch (error) {{
    state.className = "state is-bad";
    state.textContent = "没保存上，确认打开的是这个维护页";
    go.disabled = false;
  }}
}});
</script>
</body>
</html>
"""


def add_letter(num, date, title, body):
    num = int(num)
    title = (title or "").strip()
    body = (body or "").strip()
    date = (date or "").strip()
    if num < 1 or not body:
        return False, "Day 和正文都要填"
    with SAVE_LOCK:
        rows = parse_rows()
        if any(row["num"] == num for row in rows):
            return False, f"Day{num} 已经有了"
        head = f"Day{num}:《{title}》" if title else f"Day{num}:《》"
        if date:
            head = f"# {date} {head}"
        block = f"\n\n{head}\n\n{body}\n"
        with LETTERS.open("a", encoding="utf-8") as handle:
            handle.write(block)
        try:
            rebuild()
        except Exception:
            traceback.print_exc()
            return False, "信写进文件了，但墙上还没更新完，稍后再刷新礼物页"
    return True, "ok"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/letter-list.html"):
            body = page_html().encode("utf-8")
            self._send(200, "text/html; charset=utf-8", body)
            return
        self.send_error(404)

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/letter":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            ok, message = add_letter(
                payload.get("num"),
                payload.get("date"),
                payload.get("title"),
                payload.get("body"),
            )
        except Exception:
            traceback.print_exc()
            ok, message = False, "没保存上"
        body = message.encode("utf-8")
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
    server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"http://127.0.0.1:{PORT}/letter-list.html", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    serve()
