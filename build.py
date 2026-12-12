# -*- coding: utf-8 -*-
"""把 letters.md 和 photos/ 收成 content.js。

信可以整段从微信粘贴。一行里同时有日期和时间时，就从这里另起一封，例如：

    启航 2026/8/28 21:03
    今天写给她的正文

也可以自己写标题：# 2026-08-28
同一天有多条消息时，会收进同一封信。

照片全部放进 photos/。日期按这个顺序决定：
    1. photos.csv 里已经写了的 date
    2. 文件名里的 20260828 或 2026-08-28
    3. 照片文件里自己带的拍摄日期
对不上的留在 photos.csv，date 空着。句子写在 note 列，重新运行时会保留。
"""

import csv
import json
import re
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).parent
PHOTO_DIR = ROOT / "photos"
THUMB_DIR = ROOT / "thumbs"
LETTERS = ROOT / "letters.md"
TABLE = ROOT / "photos.csv"
OUT = ROOT / "content.js"
EXTS = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
THUMB_MAX = (480, 640)
DATE_RE = re.compile(r"(20\d{2})[-_.]?(\d{2})[-_.]?(\d{2})")
HASH_HEAD = re.compile(r"^#\s*(20\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2})\s*$")
CHAT_HEAD = re.compile(
    r"^(?:.{0,80}?\s)?(20\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2})\s+\d{1,2}:\d{2}(?::\d{2})?\s*$"
)
DAY_HEAD = re.compile(
    r"^(?:#\s*)?(?:(20\d{2})[/\-.](\d{1,2})[/\-.](\d{1,2}))?\s*Day\s*[:：]?\s*(\d+)\s*[:：]?\s*(.*)$",
    re.IGNORECASE,
)
PLACEHOLDER = "（从微信里贴过来）"


def iso_date(year, month, day):
    month_n, day_n = int(month), int(day)
    if not (1 <= month_n <= 12 and 1 <= day_n <= 31):
        return ""
    return f"{int(year):04d}-{month_n:02d}-{day_n:02d}"


def header_date(line):
    text = line.strip()
    match = HASH_HEAD.match(text) or CHAT_HEAD.match(text)
    if not match:
        return ""
    return iso_date(*match.groups())


def parse_letters():
    if not LETTERS.exists():
        return {}
    lines = LETTERS.read_text(encoding="utf-8").splitlines()
    if any(DAY_HEAD.match(line.strip()) for line in lines):
        return parse_day_letters(lines)
    return parse_dated_letters(lines)


def parse_dated_letters(lines):
    days = {}
    current = None
    buf = []

    def flush():
        text = "\n".join(buf).strip()
        if not current or not text or text == PLACEHOLDER:
            return
        days[current] = f"{days[current]}\n\n{text}".strip() if current in days else text

    for line in lines:
        date = header_date(line)
        if date:
            flush()
            current = date
            buf = []
        elif current is not None:
            buf.append(line)
    flush()
    return days


def parse_day_letters(lines):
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
            explicit = datetime.strptime(piece["explicit"], "%Y-%m-%d")
            base = explicit - timedelta(days=piece["num"] - 1)
            break
    if base is None:
        base = datetime(2026, 8, 28)

    days = {}
    present = set()
    for piece in pieces:
        if piece["explicit"]:
            when = datetime.strptime(piece["explicit"], "%Y-%m-%d")
            base = when - timedelta(days=piece["num"] - 1)
        else:
            when = base + timedelta(days=piece["num"] - 1)
        text = "\n".join(piece["buf"]).strip()
        if not text or text == PLACEHOLDER:
            continue
        days[when.strftime("%Y-%m-%d")] = text
        present.add(piece["num"])

    if pieces:
        skipped = [n for n in range(min(present), max(present) + 1) if n not in present]
        if skipped:
            print("这些天没有信，日期会空出来：" + "、".join(f"Day{n}" for n in skipped))
    return days


def date_in_name(name):
    match = DATE_RE.search(name)
    if not match:
        return ""
    return iso_date(*match.groups())


def _tiff_datetime(data):
    if len(data) < 8 or data[:2] not in (b"II", b"MM"):
        return ""
    little = data[:2] == b"II"

    def u16(offset):
        return int.from_bytes(data[offset:offset + 2], "little" if little else "big")

    def u32(offset):
        return int.from_bytes(data[offset:offset + 4], "little" if little else "big")

    if u16(2) != 42:
        return ""
    found = {}

    def walk(ifd_offset, depth=0):
        if depth > 4 or ifd_offset <= 0 or ifd_offset + 2 > len(data):
            return
        count = u16(ifd_offset)
        for index in range(count):
            entry = ifd_offset + 2 + index * 12
            if entry + 12 > len(data):
                return
            tag = u16(entry)
            kind = u16(entry + 2)
            number = u32(entry + 4)
            unit = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1}.get(kind, 1)
            size = unit * number
            if size > 4:
                pointer = u32(entry + 8)
                raw = data[pointer:pointer + size] if 0 < pointer and pointer + size <= len(data) else b""
            else:
                raw = data[entry + 8:entry + 8 + size]
            if tag in (0x0132, 0x9003, 0x9004) and raw:
                found[tag] = raw.split(b"\x00", 1)[0].decode("latin1", "ignore")
            if tag == 0x8769:
                walk(u32(entry + 8), depth + 1)

    walk(u32(4))
    text = found.get(0x9003) or found.get(0x9004) or found.get(0x0132) or ""
    match = re.match(r"(20\d{2}):(\d{2}):(\d{2})", text)
    return iso_date(*match.groups()) if match else ""


def date_in_file(path):
    try:
        with path.open("rb") as handle:
            data = handle.read(512 * 1024)
    except OSError:
        return ""
    if data.startswith(b"\xff\xd8"):
        index = 2
        while index + 4 < len(data) and data[index] == 0xFF:
            marker = data[index + 1]
            if marker == 0xDA:
                break
            size = int.from_bytes(data[index + 2:index + 4], "big")
            if size < 2 or index + 2 + size > len(data):
                break
            if marker == 0xE1 and data[index + 4:index + 10] == b"Exif\x00\x00":
                found = _tiff_datetime(data[index + 10:index + 2 + size])
                if found:
                    return found
            index += 2 + size
        return ""
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ""
    index = 8
    while index + 8 <= len(data):
        length = int.from_bytes(data[index:index + 4], "big")
        kind = data[index + 4:index + 8]
        chunk = data[index + 8:index + 8 + length]
        if kind == b"eXIf":
            found = _tiff_datetime(chunk)
            if found:
                return found
        if kind == b"IEND":
            break
        index += 12 + length
    return ""


def make_thumb(rel):
    source = PHOTO_DIR / rel
    dest = THUMB_DIR / Path(rel).with_suffix(".jpg")
    try:
        if dest.exists() and dest.stat().st_mtime >= source.stat().st_mtime:
            return dest.relative_to(ROOT).as_posix()
    except OSError:
        return ""
    try:
        from PIL import Image, ImageOps
        dest.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(source) as image:
            image = ImageOps.exif_transpose(image)
            image.thumbnail(THUMB_MAX, Image.Resampling.LANCZOS)
            if image.mode != "RGB":
                image = image.convert("RGB")
            image.save(dest, "JPEG", quality=72, optimize=True)
        return dest.relative_to(ROOT).as_posix()
    except Exception:
        return ""


def load_table():
    rows = {}
    if not TABLE.exists():
        return rows
    with TABLE.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            key = (row.get("file") or "").strip().replace("\\", "/")
            if not key:
                continue
            rows[key] = {
                "date": (row.get("date") or "").strip(),
                "note": (row.get("note") or "").strip(),
            }
    return rows


def main():
    letters = parse_letters()
    known = load_table()
    images = []
    if PHOTO_DIR.exists():
        for path in sorted(PHOTO_DIR.rglob("*")):
            if path.is_file() and path.suffix.lower() in EXTS:
                images.append(path.relative_to(PHOTO_DIR).as_posix())

    merged = {}
    for rel in images:
        previous = known.get(rel, {"date": "", "note": ""})
        date = previous["date"] or date_in_name(Path(rel).name) or date_in_file(PHOTO_DIR / rel)
        merged[rel] = {"date": date, "note": previous["note"]}

    # 表里有、文件夹里已经没有的文件不再保留
    TABLE.parent.mkdir(parents=True, exist_ok=True)
    with TABLE.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["file", "date", "note"])
        writer.writeheader()
        for rel in images:
            writer.writerow({"file": rel, "date": merged[rel]["date"], "note": merged[rel]["note"]})

    by_date = {}
    for date, text in letters.items():
        by_date[date] = {"date": date, "letter": text, "photos": []}
    pending = []
    for rel in images:
        date = merged[rel]["date"]
        if not date:
            pending.append(rel)
            continue
        by_date.setdefault(date, {"date": date, "letter": "", "photos": []})
        by_date[date]["photos"].append(
            {
                "src": f"photos/{rel}",
                "thumb": make_thumb(rel),
                "note": merged[rel]["note"],
            }
        )

    days = [by_date[date] for date in sorted(by_date)]
    payload = json.dumps({"days": days}, ensure_ascii=False, indent=2)
    header = (
        "// 由 build.py 生成。改信请编辑 letters.md，改照片和句子请编辑 photos.csv，然后重新运行 build.py。\n"
    )
    text = header + "window.MUSEUM = " + payload + ";\n"
    tmp = OUT.with_suffix(".js.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(OUT)
    photo_count = sum(len(day["photos"]) for day in days)
    print(f"信封 {sum(1 for day in days if day['letter'])} 封，已归类照片 {photo_count} 张。")
    if pending:
        print(f"还有 {len(pending)} 张没有日期，写在 photos.csv 的 date 列：")
        for rel in pending:
            print(f"  {rel}")


if __name__ == "__main__":
    main()
