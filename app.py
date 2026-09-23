#!/usr/bin/env python3
"""
app.py -- Voiceover Studio: a local web UI around edge-tts + ffmpeg.

The chunking, pause rules, chunk caching/resume and SRT timing logic are ported
straight from narrate.py (the CLI version) -- they are known good.  Everything
else here is plumbing: a FastAPI server, background render jobs, progress
reporting, an audio-polish chain, an ambient bed mixer and a small library.

Run it with start.bat (Windows) or start.command (macOS).
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel

import voices_config

try:
    import edge_tts
except ImportError:  # surfaced through /api/health, never a crash
    edge_tts = None


# ---------------------------------------------------------------- config

BASE = Path(__file__).resolve().parent
OUTPUT_DIR = BASE / "output"
CACHE_DIR = BASE / "cache"
UPLOAD_DIR = BASE / "uploads"
SAMPLE_DIR = CACHE_DIR / "_samples"
for _d in (OUTPUT_DIR, CACHE_DIR, UPLOAD_DIR, SAMPLE_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# --- ported from narrate.py ---
MAX_CHARS = 1800          # per synthesis request; keeps the socket healthy
PARA_GAP = 0.65           # seconds of silence between paragraphs
SECTION_GAP = 2.50        # seconds of silence at a section break
SRT_LINE_CHARS = 84       # caption line length before wrapping to a new cue

SECTION_RE = re.compile(r"^\s*(#{1,6}\s|-{3,}\s*$|\[[^\]]+\]\s*$|={3,}\s*$)")
SENT_RE = re.compile(r"(?<=[.!?\u2026])\s+(?=[\"'\u201c\u2018(\[]?[A-Z0-9])")
# --- end port ---

MAX_CONCURRENCY = 3       # cap on simultaneous edge-tts sockets
MAX_ATTEMPTS = 3          # tries per chunk before the job fails
PREVIEW_CHUNKS = 3        # "Preview" renders only this many chunks

POLISH_CHAIN = (
    "highpass=f=70,"
    "equalizer=f=3400:t=q:w=1.6:g=-4,"
    "acompressor=threshold=-18dB:ratio=3:attack=15:release=250,"
    "lowpass=f=9000,"
    "aecho=0.85:0.88:38:0.06,"
    "loudnorm=I=-19:TP=-2:LRA=11"
)

FFMPEG_HINT_WIN = "winget install --id Gyan.FFmpeg -e"
FFMPEG_HINT_MAC = "brew install ffmpeg"

FALLBACK_VOICES = [
    {"name": "en-US-BrianNeural", "gender": "Male", "locale": "en-US"},
    {"name": "en-US-AndrewNeural", "gender": "Male", "locale": "en-US"},
    {"name": "en-US-GuyNeural", "gender": "Male", "locale": "en-US"},
    {"name": "en-US-AriaNeural", "gender": "Female", "locale": "en-US"},
    {"name": "en-US-JennyNeural", "gender": "Female", "locale": "en-US"},
    {"name": "en-GB-RyanNeural", "gender": "Male", "locale": "en-GB"},
    {"name": "en-GB-SoniaNeural", "gender": "Female", "locale": "en-GB"},
]


# ---------------------------------------------------------------- tools

def _extra_tool_dirs():
    """Places ffmpeg hides when it isn't on PATH yet (fresh winget install)."""
    dirs = [BASE / "bin"]
    local = os.environ.get("LOCALAPPDATA")
    if local:
        root = Path(local) / "Microsoft" / "WinGet"
        dirs.append(root / "Links")
        # Gyan.FFmpeg unpacks here and only edits PATH for *new* shells.
        try:
            dirs.extend(sorted(root.glob("Packages/*FFmpeg*/*/bin")))
        except OSError:
            pass
    dirs += [
        Path("C:/ffmpeg/bin"),
        Path("C:/Program Files/ffmpeg/bin"),
        Path("/opt/homebrew/bin"),
        Path("/usr/local/bin"),
        Path("/usr/bin"),
    ]
    return dirs


def find_tool(name):
    """Locate ffmpeg/ffprobe on PATH or in the usual install spots."""
    hit = shutil.which(name)
    if hit:
        return hit
    for d in _extra_tool_dirs():
        for cand in (d / name, d / (name + ".exe")):
            try:
                if cand.is_file():
                    return str(cand)
            except OSError:
                continue
    return None


def require_tools():
    ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
    if not ffmpeg or not ffprobe:
        hint = FFMPEG_HINT_WIN if os.name == "nt" else FFMPEG_HINT_MAC
        raise RuntimeError(
            "ffmpeg is not installed, so the audio can't be stitched together. "
            "Install it with:  " + hint + "   then restart this app."
        )
    return ffmpeg, ffprobe


def run_tool(cmd):
    """Run ffmpeg/ffprobe without popping a console window on Windows."""
    kwargs = {"capture_output": True, "text": True}
    if os.name == "nt":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW
    return subprocess.run(cmd, **kwargs)


# ---------------------------------------------------------------- chunking
# (ported from narrate.py -- reads a string instead of a file)

def load_blocks(raw):
    """Split raw text into (text, is_section_break) paragraph blocks."""
    raw = raw.replace("\r\n", "\n").replace("\u00a0", " ")
    blocks, pending_break = [], False

    for para in re.split(r"\n\s*\n", raw):
        para = " ".join(line.strip() for line in para.split("\n")).strip()
        if not para:
            continue
        if SECTION_RE.match(para) and len(para) < 120:
            # a heading / divider: mark the break, don't narrate the marker
            pending_break = True
            continue
        blocks.append((para, pending_break))
        pending_break = False

    return blocks


def split_long(text):
    """Break an oversized paragraph on sentence boundaries."""
    out, buf = [], ""
    for sent in SENT_RE.split(text):
        if len(buf) + len(sent) + 1 > MAX_CHARS and buf:
            out.append(buf.strip())
            buf = sent
        else:
            buf = (buf + " " + sent).strip()
    if buf:
        out.append(buf.strip())
    return out


def build_chunks(blocks):
    """Pack paragraphs into chunks; each chunk carries the gap that follows it."""
    chunks = []
    for para, is_break in blocks:
        # a section marker sat *before* this paragraph, so the long pause
        # belongs at the tail of whatever we already emitted
        if is_break and chunks:
            chunks[-1]["gap"] = SECTION_GAP

        pieces = split_long(para) if len(para) > MAX_CHARS else [para]
        for i, piece in enumerate(pieces):
            last = i == len(pieces) - 1
            chunks.append({"text": piece, "gap": PARA_GAP if last else 0.18})

    return chunks


def chunks_for(text):
    return build_chunks(load_blocks(text))


def estimate_seconds(words, rate_pct):
    """Rough runtime. 140 wpm baseline, scaled by the rate slider."""
    wpm = 140.0 * (1.0 + rate_pct / 100.0)
    return (words / max(wpm, 40.0)) * 60.0


# ---------------------------------------------------------------- synthesis

class ChunkFailure(RuntimeError):
    pass


def _boundary_supported():
    """Older edge-tts always sent WordBoundary; 7.x needs to be asked."""
    if edge_tts is None:
        return False
    try:
        import inspect

        return "boundary" in inspect.signature(
            edge_tts.Communicate.__init__
        ).parameters
    except (TypeError, ValueError):
        return False


_SUPPORTS_BOUNDARY = _boundary_supported()


async def synth_chunk(idx, chunk, voice, rate, pitch, workdir, sem, job):
    """One chunk -> one mp3 + one word-boundary json. Resumes, retries."""
    mp3 = workdir / ("%05d.mp3" % idx)
    meta = workdir / ("%05d.json" % idx)

    if mp3.exists() and mp3.stat().st_size > 512 and meta.exists():
        job["skipped"] += 1
        job["done"] += 1
        return

    async with sem:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                kw = {"rate": rate, "pitch": pitch, "volume": "+0%"}
                if _SUPPORTS_BOUNDARY:
                    # edge-tts 7.x defaults to SentenceBoundary; the SRT logic
                    # wants per-word timings.
                    kw["boundary"] = "WordBoundary"
                comm = edge_tts.Communicate(chunk["text"], voice, **kw)
                words, tmp = [], mp3.with_suffix(".part")
                with open(tmp, "wb") as f:
                    async for ev in comm.stream():
                        if ev["type"] == "audio":
                            f.write(ev["data"])
                        elif ev["type"] in ("WordBoundary", "SentenceBoundary"):
                            words.append({
                                "t": ev["offset"] / 1e7,
                                "d": ev["duration"] / 1e7,
                                "w": ev["text"],
                            })
                if tmp.stat().st_size < 512:
                    raise RuntimeError("the voice service returned empty audio")
                tmp.replace(mp3)
                meta.write_text(json.dumps(words), encoding="utf-8")
                job["done"] += 1
                return
            except Exception as e:  # noqa: BLE001 -- reported in plain English
                if attempt == MAX_ATTEMPTS:
                    raise ChunkFailure(
                        "Part %d of the script failed after %d tries. The voice "
                        "service was unreachable or refused that text (%s). "
                        "Check your internet connection and try again."
                        % (idx + 1, MAX_ATTEMPTS, e.__class__.__name__)
                    ) from e
                await asyncio.sleep(2 ** attempt)


async def run_synthesis(chunks, voice, rate, pitch, workdir, job):
    sem = asyncio.Semaphore(MAX_CONCURRENCY)
    tasks = [
        synth_chunk(i, c, voice, rate, pitch, workdir, sem, job)
        for i, c in enumerate(chunks)
    ]
    await asyncio.gather(*tasks)


# ---------------------------------------------------------------- assembly

def ffprobe_dur(path):
    _, ffprobe = require_tools()
    out = run_tool([
        ffprobe, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=nw=1:nk=1", str(path),
    ])
    if out.returncode != 0 or not out.stdout.strip():
        raise RuntimeError("Could not read the length of " + Path(path).name + ".")
    return float(out.stdout.strip())


def make_silence(seconds, path):
    ffmpeg, _ = require_tools()
    res = run_tool([
        ffmpeg, "-y", "-v", "error", "-f", "lavfi",
        "-i", "anullsrc=r=24000:cl=mono", "-t", "%.3f" % seconds,
        "-c:a", "libmp3lame", "-b:a", "48k", str(path),
    ])
    if res.returncode != 0:
        raise RuntimeError("ffmpeg could not create the silent pauses.")


def stitch(chunks, workdir, out_path):
    """Concat chunks + silences into one mp3; return each chunk's start time."""
    ffmpeg, _ = require_tools()
    silences = {}
    listfile = workdir / "concat.txt"
    lines, offsets, cursor = [], [], 0.0

    for i, c in enumerate(chunks):
        mp3 = workdir / ("%05d.mp3" % i)
        offsets.append(cursor)
        cursor += ffprobe_dur(mp3)
        lines.append("file '" + mp3.as_posix() + "'")

        gap = c["gap"]
        if gap > 0 and i < len(chunks) - 1:
            key = round(gap, 2)
            if key not in silences:
                sp = workdir / ("sil_" + str(key).replace(".", "_") + ".mp3")
                if not sp.exists():
                    make_silence(key, sp)
                silences[key] = sp
            lines.append("file '" + silences[key].as_posix() + "'")
            cursor += ffprobe_dur(silences[key])

    listfile.write_text("\n".join(lines), encoding="utf-8")

    res = run_tool([
        ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0",
        "-i", str(listfile), "-c:a", "libmp3lame", "-b:a", "96k", str(out_path),
    ])
    if res.returncode != 0:
        raise RuntimeError(
            "ffmpeg could not join the audio pieces together. "
            + (res.stderr or "").strip()[:300]
        )
    return offsets


def polish(src, dst):
    ffmpeg, _ = require_tools()
    res = run_tool([
        ffmpeg, "-y", "-v", "error", "-i", str(src), "-af", POLISH_CHAIN,
        "-c:a", "libmp3lame", "-b:a", "128k", str(dst),
    ])
    if res.returncode != 0:
        raise RuntimeError(
            "The audio polish pass failed. " + (res.stderr or "").strip()[:300]
        )


def mix_ambient(src, bed, dst, volume):
    """Loop an ambient bed under the narration and fade it in/out."""
    ffmpeg, _ = require_tools()
    dur = ffprobe_dur(src)
    fade = min(2.0, max(0.2, dur / 10))
    filt = (
        "[1:a]volume=%.3f,afade=t=in:st=0:d=%.2f,"
        "afade=t=out:st=%.2f:d=%.2f[bed];"
        "[0:a][bed]amix=inputs=2:duration=first:dropout_transition=0:"
        "normalize=0[mix]"
        % (volume, fade, max(dur - fade, 0), fade)
    )
    res = run_tool([
        ffmpeg, "-y", "-v", "error", "-i", str(src),
        "-stream_loop", "-1", "-i", str(bed),
        "-filter_complex", filt, "-map", "[mix]",
        "-c:a", "libmp3lame", "-b:a", "128k", str(dst),
    ])
    if res.returncode != 0:
        raise RuntimeError(
            "Mixing the ambient bed failed -- is that file a normal audio file? "
            + (res.stderr or "").strip()[:300]
        )


# ---------------------------------------------------------------- captions
# (ported from narrate.py)

def ts(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


def write_srt(chunks, workdir, offsets, out_path):
    cues, n = [], 0
    for i in range(len(chunks)):
        meta = workdir / ("%05d.json" % i)
        if not meta.exists():
            continue
        base = offsets[i]
        line, start, end = [], None, None
        for w in json.loads(meta.read_text(encoding="utf-8")):
            if start is None:
                start = base + w["t"]
            line.append(w["w"])
            end = base + w["t"] + w["d"]
            if len(" ".join(line)) >= SRT_LINE_CHARS:
                n += 1
                cues.append("%d\n%s --> %s\n%s\n"
                            % (n, ts(start), ts(end), " ".join(line)))
                line, start = [], None
        if line and start is not None:
            n += 1
            cues.append("%d\n%s --> %s\n%s\n"
                        % (n, ts(start), ts(end), " ".join(line)))
    out_path.write_text("\n".join(cues), encoding="utf-8")
    return n


# ---------------------------------------------------------------- jobs

JOBS = {}


def human_size(n):
    size = float(n)
    for unit in ("B", "KB", "MB", "GB"):
        if size < 1024 or unit == "GB":
            return ("%.0f %s" % (size, unit)) if unit == "B" else ("%.1f %s" % (size, unit))
        size /= 1024.0
    return "%.1f GB" % size


def safe_stub(voice, rate, pitch):
    """Unique output name from voice + rate + timestamp -- never reused."""
    short = voice.split("-")[-1].replace("Neural", "") or "voice"
    short = re.sub(r"[^A-Za-z0-9]", "", short) or "voice"
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return "%s_r%+d_p%+d_%s" % (short, rate, pitch, stamp)


def cache_dir_for(text, voice, rate, pitch):
    key = hashlib.sha1(
        json.dumps([text, voice, rate, pitch, MAX_CHARS]).encode("utf-8")
    ).hexdigest()[:16]
    d = CACHE_DIR / key
    d.mkdir(parents=True, exist_ok=True)
    return d


class RenderRequest(BaseModel):
    text: str
    voice: str = "en-US-BrianNeural"
    rate: int = 0
    pitch: int = 0
    polish: bool = False
    srt: bool = False
    preview: bool = False
    ambient: str | None = None
    ambient_volume: float = 0.12


async def render_job(job_id, req):
    job = JOBS[job_id]
    try:
        if edge_tts is None:
            raise RuntimeError(
                "The edge-tts package isn't installed. Close this window and "
                "run start.bat again -- it will install it for you."
            )
        require_tools()

        rate = "%+d%%" % req.rate
        pitch = "%+dHz" % req.pitch

        chunks = chunks_for(req.text)
        if not chunks:
            raise RuntimeError("There's no readable text in the script box.")
        if req.preview:
            chunks = chunks[:PREVIEW_CHUNKS]

        job.update(total=len(chunks), stage="Generating speech", status="running")

        workdir = cache_dir_for(req.text, req.voice, rate, pitch)
        await run_synthesis(chunks, req.voice, rate, pitch, workdir, job)

        stub = safe_stub(req.voice, req.rate, req.pitch)
        if req.preview:
            stub = "preview_" + stub
        base_mp3 = OUTPUT_DIR / (stub + ".mp3")

        job["stage"] = "Joining the audio"
        offsets = await asyncio.to_thread(stitch, chunks, workdir, base_mp3)

        artifacts = [{"kind": "mp3", "label": "Narration", "file": base_mp3.name}]

        if req.srt:
            job["stage"] = "Writing captions"
            srt_path = OUTPUT_DIR / (stub + ".srt")
            await asyncio.to_thread(write_srt, chunks, workdir, offsets, srt_path)
            artifacts.append({"kind": "srt", "label": "Captions",
                              "file": srt_path.name})

        current = base_mp3
        if req.polish:
            job["stage"] = "Polishing audio"
            pol = OUTPUT_DIR / (stub + "_polished.mp3")
            await asyncio.to_thread(polish, base_mp3, pol)
            artifacts.append({"kind": "mp3", "label": "Polished",
                              "file": pol.name})
            current = pol

        if req.ambient:
            bed = UPLOAD_DIR / req.ambient
            if not bed.is_file():
                raise RuntimeError(
                    "The ambient sound file went missing -- upload it again."
                )
            job["stage"] = "Mixing the ambient bed"
            mixed = OUTPUT_DIR / (stub + "_ambient.mp3")
            vol = min(max(req.ambient_volume, 0.01), 0.5)
            await asyncio.to_thread(mix_ambient, current, bed, mixed, vol)
            artifacts.append({"kind": "mp3", "label": "With ambience",
                              "file": mixed.name})

        duration = await asyncio.to_thread(ffprobe_dur, base_mp3)
        words = sum(len(c["text"].split()) for c in chunks)

        meta = {
            "stub": stub,
            "voice": req.voice,
            "rate": req.rate,
            "pitch": req.pitch,
            "polish": req.polish,
            "srt": req.srt,
            "ambient": bool(req.ambient),
            "preview": req.preview,
            "chunks": len(chunks),
            "words": words,
            "duration": duration,
            "created": datetime.now().isoformat(timespec="seconds"),
            "artifacts": artifacts,
        }
        (OUTPUT_DIR / (stub + ".meta.json")).write_text(
            json.dumps(meta, indent=2), encoding="utf-8"
        )

        job.update(status="done", stage="Finished", result=meta,
                   done=job["total"], duration=duration)
    except Exception as e:  # noqa: BLE001
        job.update(status="error", stage="Failed",
                   error=str(e) or e.__class__.__name__)


# ---------------------------------------------------------------- port

DEFAULT_PORT = 8787
PORT_SCAN_LIMIT = 50      # 8787..8836 before giving up

PORT = DEFAULT_PORT       # the real value is settled in __main__
URL = "http://127.0.0.1:%d" % PORT
PORT_MOVED = False        # True only when DEFAULT_PORT was taken and we walked


def port_is_free(port, host="127.0.0.1"):
    """True if we can bind this port right now.

    Deliberately no SO_REUSEADDR: on Windows that flag lets a second socket
    bind a port already in use, which would make every port look free.
    """
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.bind((host, port))
            return True
        except OSError:
            return False


def find_free_port(start=DEFAULT_PORT, limit=PORT_SCAN_LIMIT):
    """Take `start` if it's free, otherwise walk upward until something is."""
    for port in range(start, start + limit):
        if port_is_free(port):
            return port
    raise RuntimeError(
        "Ports %d to %d are all in use. Close some other programs and try again."
        % (start, start + limit - 1)
    )


def resolve_port():
    """Returns (port, forced). A PORT env var wins and is never second-guessed."""
    env = (os.environ.get("PORT") or "").strip()
    if env:
        try:
            port = int(env)
            if 1 <= port <= 65535:
                return port, True
        except ValueError:
            pass
        print("  The PORT setting (%r) isn't a usable port number; ignoring it."
              % env)
    return find_free_port(), False


def set_port(port, moved=False):
    global PORT, URL, PORT_MOVED
    PORT = port
    URL = "http://127.0.0.1:%d" % port
    PORT_MOVED = moved


# ---------------------------------------------------------------- api


def wait_until_serving(port, timeout=40.0):
    """Block until the port genuinely accepts a connection."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        s = socket.socket()
        s.settimeout(0.25)
        try:
            s.connect(("127.0.0.1", port))
            return True
        except OSError:
            time.sleep(0.05)
        finally:
            s.close()
    return False


def announce_when_ready():
    """Print the address and open the browser, but only once we really answer.

    uvicorn runs its startup hooks *before* it binds the listening socket.
    Announcing from inside a startup hook therefore raced the bind: with a
    browser already open the tab could load ~150ms too early and show
    ERR_CONNECTION_REFUSED while the server was in fact starting fine.
    Waiting for a real connection removes the race entirely.
    """
    if not wait_until_serving(PORT):
        print("\n  The server did not come up within 40 seconds.")
        print("  Close this window and run start.bat again.\n", flush=True)
        return

    print("\n  Voiceover app running at  " + URL)
    if PORT_MOVED:
        print("  (port %d was busy, so it moved to %d)" % (DEFAULT_PORT, PORT))
    print("  Leave this window open. Close it to stop the app.\n", flush=True)
    if not find_tool("ffmpeg"):
        hint = FFMPEG_HINT_WIN if os.name == "nt" else FFMPEG_HINT_MAC
        print("  NOTE: ffmpeg was not found. Install it with:  " + hint + "\n",
              flush=True)
    if os.environ.get("VOICEOVER_OPEN") == "1":
        try:
            webbrowser.open(URL)
        except Exception:  # noqa: BLE001
            print("  Could not open a browser. Go to " + URL + " yourself.\n",
                  flush=True)


app = FastAPI(title="Voiceover Studio")

_voice_cache = []


NO_CACHE = {
    "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
    "Pragma": "no-cache",
    "Expires": "0",
}


@app.get("/", response_class=HTMLResponse)
async def index():
    html = BASE / "index.html"
    if not html.is_file():
        raise HTTPException(500, "index.html is missing next to app.py")
    # Never let a browser (or a stray service worker) hand back an old page.
    return HTMLResponse(html.read_text(encoding="utf-8"), headers=NO_CACHE)


@app.get("/api/health")
async def health():
    return {
        "edge_tts": edge_tts is not None,
        "ffmpeg": bool(find_tool("ffmpeg")),
        "ffprobe": bool(find_tool("ffprobe")),
        "hint": FFMPEG_HINT_WIN if os.name == "nt" else FFMPEG_HINT_MAC,
        "windows": os.name == "nt",
    }


async def live_voices():
    """The real English voice list from Microsoft, fetched once and kept."""
    global _voice_cache
    if _voice_cache:
        return _voice_cache
    if edge_tts is None:
        return FALLBACK_VOICES
    try:
        raw = await edge_tts.list_voices()
        out = [
            {
                "name": v["ShortName"],
                "gender": v.get("Gender", ""),
                "locale": v.get("Locale", ""),
            }
            for v in raw
            if str(v.get("Locale", "")).lower().startswith("en-")
        ]
        out.sort(key=lambda v: (v["locale"], v["name"]))
        _voice_cache = out or FALLBACK_VOICES
    except Exception:  # noqa: BLE001 -- being offline is not fatal
        _voice_cache = FALLBACK_VOICES
    return _voice_cache


@app.get("/api/voices")
async def voices():
    """Flat list, kept for anything that just wants every name."""
    return await live_voices()


@app.get("/api/voice-groups")
async def voice_groups():
    """The live list folded into the editable groups in voices_config.py."""
    live = await live_voices()
    return {
        "groups": voices_config.group_voices(live),
        "default": voices_config.DEFAULT_VOICE,
        "sample_text": voices_config.SAMPLE_TEXT,
    }


@app.get("/api/sample")
async def sample(voice: str, rate: int = 0, pitch: int = 0):
    """One short sentence in one voice, cached on disk by voice+rate+pitch.

    Deliberately separate from the render pipeline: no ffmpeg, no stitching,
    nothing written to output/, nothing added to the library.
    """
    if edge_tts is None:
        raise HTTPException(503, "The edge-tts package isn't installed.")
    if not any(v["name"] == voice for v in await live_voices()):
        raise HTTPException(404, "That voice isn't in Microsoft's list.")

    rate = max(-100, min(100, rate))
    pitch = max(-50, min(50, pitch))
    rate_s, pitch_s = "%+d%%" % rate, "%+dHz" % pitch

    key = hashlib.sha1(
        ("%s|%s|%s|%s" % (voice, rate_s, pitch_s, voices_config.SAMPLE_TEXT))
        .encode("utf-8")
    ).hexdigest()[:20]
    path = SAMPLE_DIR / (key + ".mp3")

    if not (path.exists() and path.stat().st_size > 512):
        # Clear cache deletes this folder, so remake it rather than fail.
        SAMPLE_DIR.mkdir(parents=True, exist_ok=True)
        kw = {"rate": rate_s, "pitch": pitch_s, "volume": "+0%"}
        if _SUPPORTS_BOUNDARY:
            kw["boundary"] = "WordBoundary"
        tmp = path.with_suffix(".part")
        try:
            comm = edge_tts.Communicate(voices_config.SAMPLE_TEXT, voice, **kw)
            with open(tmp, "wb") as f:
                async for ev in comm.stream():
                    if ev["type"] == "audio":
                        f.write(ev["data"])
            if tmp.stat().st_size < 512:
                raise RuntimeError("empty audio")
            tmp.replace(path)
        except Exception as e:  # noqa: BLE001
            try:
                tmp.unlink()
            except OSError:
                pass
            raise HTTPException(
                502,
                "Could not make a sample for that voice (%s). Check your "
                "internet connection and try again." % e.__class__.__name__,
            ) from e

    return FileResponse(path, media_type="audio/mpeg", headers=NO_CACHE)


class AnalyzeRequest(BaseModel):
    text: str
    rate: int = 0


@app.post("/api/analyze")
async def analyze(req: AnalyzeRequest):
    chunks = chunks_for(req.text)
    words = sum(len(c["text"].split()) for c in chunks)
    chars = sum(len(c["text"]) for c in chunks)
    return {
        "words": words,
        "chars": chars,
        "chunks": len(chunks),
        "seconds": estimate_seconds(words, req.rate),
    }


@app.post("/api/upload-ambient")
async def upload_ambient(file: UploadFile = File(...)):
    suffix = Path(file.filename or "bed.mp3").suffix.lower() or ".mp3"
    if suffix not in (".mp3", ".wav", ".m4a", ".ogg", ".flac"):
        raise HTTPException(400, "That doesn't look like an audio file.")
    name = uuid.uuid4().hex[:12] + suffix
    data = await file.read()
    if not data:
        raise HTTPException(400, "That file was empty.")
    (UPLOAD_DIR / name).write_bytes(data)
    return {"token": name, "original": file.filename, "size": len(data)}


@app.post("/api/render")
async def render(req: RenderRequest):
    if not req.text.strip():
        raise HTTPException(400, "Paste a script first.")
    job_id = uuid.uuid4().hex[:12]
    JOBS[job_id] = {
        "id": job_id,
        "status": "queued",
        "stage": "Starting",
        "done": 0,
        "skipped": 0,
        "total": 0,
        "started": time.time(),
        "error": None,
        "result": None,
        "preview": req.preview,
    }
    asyncio.create_task(render_job(job_id, req))
    return {"job": job_id}


@app.get("/api/job/{job_id}")
async def job_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "That render is no longer being tracked.")
    out = dict(job)
    out["elapsed"] = time.time() - job["started"]
    return out


@app.get("/api/library")
async def library():
    items = []
    for meta_path in OUTPUT_DIR.glob("*.meta.json"):
        try:
            m = json.loads(meta_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            continue
        m["artifacts"] = [a for a in m.get("artifacts", [])
                          if (OUTPUT_DIR / a["file"]).is_file()]
        if not m["artifacts"]:
            continue
        m["size"] = sum((OUTPUT_DIR / a["file"]).stat().st_size
                        for a in m["artifacts"])
        items.append(m)
    items.sort(key=lambda m: m.get("created", ""), reverse=True)
    return items


@app.delete("/api/library/{stub}")
async def library_delete(stub: str):
    if "/" in stub or "\\" in stub or ".." in stub:
        raise HTTPException(400, "Bad name.")
    removed = 0
    for p in OUTPUT_DIR.glob(stub + "*"):
        if p.is_file():
            p.unlink()
            removed += 1
    if not removed:
        raise HTTPException(404, "That render is already gone.")
    return {"removed": removed}


@app.get("/api/file/{name}")
async def get_file(name: str, download: int = 0):
    if "/" in name or "\\" in name or ".." in name:
        raise HTTPException(400, "Bad name.")
    p = OUTPUT_DIR / name
    if not p.is_file():
        raise HTTPException(404, "That file isn't there any more.")
    media = "audio/mpeg" if p.suffix == ".mp3" else "text/plain; charset=utf-8"
    return FileResponse(
        p,
        media_type=media,
        filename=name if download else None,
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/cache")
async def cache_info():
    total = sum(f.stat().st_size for f in CACHE_DIR.rglob("*") if f.is_file())
    return {"bytes": total, "human": human_size(total)}


@app.post("/api/cache/clear")
async def cache_clear():
    total = sum(f.stat().st_size for f in CACHE_DIR.rglob("*") if f.is_file())
    for child in CACHE_DIR.iterdir():
        if child.is_dir():
            shutil.rmtree(child, ignore_errors=True)
        else:
            try:
                child.unlink()
            except OSError:
                pass
    return {"freed": total, "human": human_size(total)}


if __name__ == "__main__":
    import sys

    import uvicorn

    # Without this the startup banner sits in a buffer whenever output is piped
    # or redirected, and the address line never shows up.
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except (AttributeError, OSError):
        pass

    try:
        chosen, forced = resolve_port()
    except RuntimeError as e:
        print("\n  " + str(e) + "\n")
        raise SystemExit(1)

    # A forced port is never second-guessed, so check it before uvicorn does:
    # uvicorn logs a raw winerror and quits, and by then the startup banner has
    # already printed and the browser has already opened on a dead port.
    if forced and not port_is_free(chosen):
        print("\n  Port %d is already being used by another program, and you "
              "asked for that\n  exact port. Either close that program, or "
              "clear the PORT setting to let\n  the app find a free port by "
              "itself.\n" % chosen)
        raise SystemExit(1)

    set_port(chosen, moved=not forced and chosen != DEFAULT_PORT)

    # Announce and open the browser from the side, once the socket is live.
    threading.Thread(target=announce_when_ready, daemon=True).start()

    try:
        uvicorn.run(app, host="127.0.0.1", port=PORT, log_level="warning")
    except (OSError, SystemExit):
        # Only reachable if something grabbed the port in the split second
        # between the check above and the bind.
        print("\n  Port %d was taken at the last moment. Start the app again.\n"
              % PORT)
        raise SystemExit(1)
