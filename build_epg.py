#!/usr/bin/env python3
"""Gera um guia XMLTV filtrado pelos canais publicados no master.m3u."""
import gzip, io, json, os, re, sys, time, urllib.error, urllib.request
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

MASTER = Path(os.environ.get("MASTER_FILE", "master.m3u"))
SITE = Path(os.environ.get("SITE_DIR", "site"))
REPORT = Path(os.environ.get("EPG_REPORT", "reports/epg_summary.json"))
README = Path(os.environ.get("README_FILE", "README.md"))
UA = "Mozilla/5.0 (compatible; iptv-master-playlist-epg/1.0)"
PAST_HOURS = 6
FUTURE_DAYS = 3
MJH = "https://i.mjh.nz"
DEFAULT_SOURCES = [
    ["Pluto TV (i.mjh.nz)", MJH + "/PlutoTV/all.xml.gz"],
    ["Samsung TV Plus (i.mjh.nz)", MJH + "/SamsungTVPlus/all.xml.gz"],
    ["Plex (i.mjh.nz)", MJH + "/Plex/all.xml.gz"],
    ["Roku (i.mjh.nz)", MJH + "/Roku/all.xml.gz"],
    ["Tubi (BuddyChewChew)", "https://raw.githubusercontent.com/BuddyChewChew/app-m3u-generator/main/playlists/tubi_epg.xml"],
]
EPGSHARE = "https://epgshare01.online/epgshare01/epg_ripper_{}.xml.gz"
EPGSHARE_CODES = [
    "BR1", "AR1", "MX1", "PE1", "CL1", "CO1", "UY1", "EC1", "VE1",
    "PT1", "ES1", "UK1", "IT1", "FR1", "DE1", "DK1", "NO1", "SE1", "NL1",
    "US2", "JP1", "PLEX1",
]
DEFAULT_SOURCES += [[f"epgshare01 {c}", EPGSHARE.format(c)] for c in EPGSHARE_CODES]
OPENEPG = "https://www.open-epg.com/files/{}.xml.gz"
OPENEPG_COUNTRIES = [
    "brazil", "argentina", "mexico", "peru", "chile", "colombia", "uruguay",
    "paraguay", "bolivia", "ecuador", "venezuela", "portugal", "spain",
    "unitedkingdom", "italy", "france", "germany", "denmark", "norway",
    "sweden", "netherlands", "japan", "unitedstates",
]
DEFAULT_SOURCES += [[f"Open-EPG {c}", OPENEPG.format(c)] for c in OPENEPG_COUNTRIES]
SOURCES = json.loads(os.environ["EPG_SOURCES"]) if os.environ.get("EPG_SOURCES") else DEFAULT_SOURCES
ID_RE = re.compile(r'tvg-id="([^"]+)"')
TIME_RE = re.compile(r"^(\d{14})(?:\s*([+-])(\d{2})(\d{2}))?")


def base_url():
    if os.environ.get("EPG_BASE_URL"):
        return os.environ["EPG_BASE_URL"].rstrip("/")
    owner, _, repo = os.environ.get("GITHUB_REPOSITORY", "").partition("/")
    if not owner or not repo:
        raise SystemExit("Defina EPG_BASE_URL ou GITHUB_REPOSITORY")
    return f"https://{owner.lower()}.github.io/{repo}"


def read_playlist():
    ids, total = Counter(), 0
    for line in MASTER.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("#EXTINF:"):
            total += 1
            m = ID_RE.search(line)
            if m and m.group(1).strip():
                ids[m.group(1).strip()] += 1
    return ids, total


def fetch(url):
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as exc:
            last = exc
            if exc.code in (404, 410):
                break
            time.sleep(3 * (attempt + 1))
        except Exception as exc:
            last = exc
            time.sleep(3 * (attempt + 1))
    raise last


def to_stream(data):
    if data[:2] == b"\x1f\x8b":
        return gzip.GzipFile(fileobj=io.BytesIO(data))
    return io.BytesIO(data)


def parse_time(value):
    m = TIME_RE.match(value or "")
    if not m:
        return None
    dt = datetime.strptime(m.group(1), "%Y%m%d%H%M%S")
    off = timedelta()
    if m.group(2):
        off = timedelta(hours=int(m.group(3)), minutes=int(m.group(4)))
        if m.group(2) == "-":
            off = -off
    return (dt - off).replace(tzinfo=timezone.utc)


def in_window(el, now):
    start = parse_time(el.get("start"))
    stop = parse_time(el.get("stop")) or start
    if start is None or stop is None:
        return True
    return stop >= now - timedelta(hours=PAST_HOURS) and start <= now + timedelta(days=FUTURE_DAYS)


def process(stream, idx, ids, owner, channels, programmes, now):
    stats = {"channels": 0, "programmes": 0}
    root = None
    for event, el in ET.iterparse(stream, events=("start", "end")):
        if event == "start":
            if root is None:
                root = el
            continue
        if el.tag == "channel":
            cid = el.get("id")
            if cid in ids and cid not in owner:
                owner[cid] = idx
                el.tail = None
                channels.append(ET.tostring(el, encoding="unicode"))
                stats["channels"] += 1
        elif el.tag == "programme":
            if owner.get(el.get("channel")) == idx and in_window(el, now):
                el.tail = None
                programmes.append(ET.tostring(el, encoding="unicode"))
                stats["programmes"] += 1
        else:
            continue
        el.clear()
        root.clear()
    return stats


def write_site(channels, programmes, url):
    SITE.mkdir(parents=True, exist_ok=True)
    body = ('<?xml version="1.0" encoding="UTF-8"?>\n<tv generator-info-name="iptv-master-playlist">\n'
            + "\n".join(channels) + "\n" + "\n".join(programmes) + "\n</tv>\n")
    (SITE / "epg.xml").write_text(body, encoding="utf-8")
    with gzip.open(SITE / "epg.xml.gz", "wt", encoding="utf-8", compresslevel=9) as f:
        f.write(body)
    (SITE / ".nojekyll").write_text("")
    (SITE / "index.html").write_text(
        f'<!doctype html><meta charset="utf-8"><title>EPG</title>'
        f'<p>Guia XMLTV: <a href="epg.xml">epg.xml</a> | <a href="epg.xml.gz">epg.xml.gz</a></p>\n',
        encoding="utf-8")


def set_header(url):
    text = MASTER.read_text(encoding="utf-8")
    lines = text.split("\n")
    if not lines or not lines[0].startswith("#EXTM3U"):
        raise SystemExit("master.m3u sem cabecalho #EXTM3U")
    lines[0] = f'#EXTM3U url-tvg="{url}" x-tvg-url="{url}"'
    MASTER.write_text("\n".join(lines), encoding="utf-8")


def update_readme(summary):
    if not README.exists():
        return
    start, end = "<!-- EPG-STATS:START -->", "<!-- EPG-STATS:END -->"
    block = "\n".join([
        start, "## Guia de programação (EPG)", "",
        f"- Endereço: {summary['url']}",
        f"- Entradas da playlist com guia: {summary['entries_with_guide']} de {summary['entries_total']} ({summary['coverage_pct']}%)",
        f"- Entradas sem tvg-id: {summary['entries_without_id']}",
        f"- Canais no guia: {summary['channels']} | Programas: {summary['programmes']}",
        f"- Fontes lidas: {summary['sources_ok']} de {summary['sources_total']}", "",
        "Cobertura medida por tvg-id; canais sem identificador correspondente ficam sem programação.", end])
    text = README.read_text(encoding="utf-8")
    if start in text and end in text:
        a = text.index(start)
        b = text.index(end, a) + len(end)
        text = text[:a] + block + text[b:]
    elif "<!-- PLAYLIST-STATS:END -->" in text:
        marker = "<!-- PLAYLIST-STATS:END -->"
        i = text.index(marker) + len(marker)
        text = text[:i] + "\n\n" + block + text[i:]
    else:
        text = text.rstrip("\n") + "\n\n" + block + "\n"
    README.write_text(text, encoding="utf-8")


def main():
    url = base_url() + "/epg.xml"
    ids, total = read_playlist()
    if not ids:
        raise SystemExit("Nenhum tvg-id no master.m3u")
    now = datetime.now(timezone.utc)
    owner, channels, programmes, report = {}, [], [], []
    for idx, (name, src) in enumerate(SOURCES):
        entry = {"source": name, "url": src}
        try:
            stats = process(to_stream(fetch(src)), idx, ids, owner, channels, programmes, now)
            entry.update(status="ok", **stats)
        except Exception as exc:
            entry.update(status=f"falha: {type(exc).__name__}: {exc}", channels=0, programmes=0)
        print(f"{entry['status']:<8} {name}: {entry['channels']} canais, {entry['programmes']} programas")
        report.append(entry)
    ok = sum(1 for r in report if r["status"] == "ok")
    if ok == 0 or not channels or not programmes:
        print("EPG nao gerado: sem fontes validas ou sem correspondencia de tvg-id", file=sys.stderr)
        return 1
    covered = sum(ids[c] for c in owner)
    with_id = sum(ids.values())
    summary = {
        "url": url, "entries_total": total, "entries_without_id": total - with_id,
        "entries_with_guide": covered, "coverage_pct": round(100 * covered / total, 1),
        "channels": len(channels), "programmes": len(programmes),
        "sources_ok": ok, "sources_total": len(SOURCES), "sources": report,
    }
    write_site(channels, programmes, url)
    set_header(url)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    update_readme(summary)
    size = (SITE / "epg.xml").stat().st_size / 1e6
    print(f"EPG: {covered}/{total} entradas cobertas ({summary['coverage_pct']}%), epg.xml={size:.1f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
