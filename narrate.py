#!/usr/bin/env python3
"""
narrate.py — long-form voiceover generator built on edge-tts (free, no API key).

Designed for 2h+ sleep/lore narration:
  * chunks the script at sentence/paragraph boundaries (never mid-sentence)
  * generates chunks concurrently, with retries
  * RESUMES — rerun after a crash and it skips finished chunks
  * inserts real silence at paragraph and section breaks
  * stitches to one MP3 with ffmpeg
  * optional SRT with correct global timings (handy for captions/scrubbing)

Install:
    pip install edge-tts
    ffmpeg must be on PATH

Audition voices first:
    python narrate.py --list-voices
    python narrate.py script.txt --preview 2

Full run:
    python narrate.py script.txt -o episode.mp3 --voice en-US-BrianNeural --rate -15%
"""

import argparse
import asyncio
import json
import os
import re
import subprocess
import sys
from pathlib import Path

try:
    import edge_tts
except ImportError:
    sys.exit("Missing dependency. Run:  pip install edge-tts")

# ---------------------------------------------------------------- config

MAX_CHARS = 1800          # per synthesis request; keeps the socket healthy
PARA_GAP = 0.65           # seconds of silence between paragraphs
SECTION_GAP = 2.50        # seconds of silence at a section break
SRT_LINE_CHARS = 84       # caption line length before wrapping to a new cue

SECTION_RE = re.compile(r"^\s*(#{1,6}\s|-{3,}\s*$|\[[^\]]+\]\s*$|={3,}\s*$)")
SENT_RE = re.compile(r"(?<=[.!?…])\s+(?=[\"'“‘(\[]?[A-Z0-9])")


# ---------------------------------------------------------------- chunking

def load_blocks(path):
    """Split raw text into (text, is_section_break) paragraph blocks."""
    raw = Path(path).read_text(encoding="utf-8")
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
            buf = f"{buf} {sent}".strip()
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


# ---------------------------------------------------------------- synthesis

async def synth_chunk(idx, chunk, args, workdir, sem, done):
    mp3 = workdir / f"{idx:05d}.mp3"
    meta = workdir / f"{idx:05d}.json"

    if mp3.exists() and mp3.stat().st_size > 512 and meta.exists():
        done["skipped"] += 1
        return

    async with sem:
        for attempt in range(1, 6):
            try:
                comm = edge_tts.Communicate(
                    chunk["text"],
                    args.voice,
                    rate=args.rate,
                    pitch=args.pitch,
                    volume=args.volume,
                )
                words, tmp = [], mp3.with_suffix(".part")
                with open(tmp, "wb") as f:
                    async for ev in comm.stream():
                        if ev["type"] == "audio":
                            f.write(ev["data"])
                        elif ev["type"] == "WordBoundary":
                            words.append(
                                {
                                    "t": ev["offset"] / 1e7,
                                    "d": ev["duration"] / 1e7,
                                    "w": ev["text"],
                                }
                            )
                if tmp.stat().st_size < 512:
                    raise RuntimeError("empty audio returned")
                tmp.replace(mp3)
                meta.write_text(json.dumps(words), encoding="utf-8")
                done["ok"] += 1
                total = done["total"]
                n = done["ok"] + done["skipped"]
                print(f"  [{n}/{total}] chunk {idx:05d}  ok", flush=True)
                return
            except Exception as e:
                if attempt == 5:
                    raise RuntimeError(f"chunk {idx} failed after 5 tries: {e}")
                await asyncio.sleep(2 ** attempt)


async def run_synthesis(chunks, args, workdir):
    sem = asyncio.Semaphore(args.concurrency)
    done = {"ok": 0, "skipped": 0, "total": len(chunks)}
    tasks = [
        synth_chunk(i, c, args, workdir, sem, done) for i, c in enumerate(chunks)
    ]
    await asyncio.gather(*tasks)
    if done["skipped"]:
        print(f"  resumed: {done['skipped']} chunk(s) already existed")


# ---------------------------------------------------------------- assembly

def ffprobe_dur(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(out.stdout.strip())


def make_silence(seconds, path):
    subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-f", "lavfi",
         "-i", "anullsrc=r=24000:cl=mono", "-t", f"{seconds:.3f}",
         "-c:a", "libmp3lame", "-b:a", "48k", str(path)],
        check=True,
    )


def stitch(chunks, workdir, out_path):
    silences = {}
    listfile = workdir / "concat.txt"
    lines, offsets, cursor = [], [], 0.0

    for i, c in enumerate(chunks):
        mp3 = workdir / f"{i:05d}.mp3"
        offsets.append(cursor)
        cursor += ffprobe_dur(mp3)
        lines.append(f"file '{mp3.as_posix()}'")

        gap = c["gap"]
        if gap > 0 and i < len(chunks) - 1:
            key = round(gap, 2)
            if key not in silences:
                sp = workdir / f"sil_{str(key).replace('.', '_')}.mp3"
                make_silence(key, sp)
                silences[key] = sp
            lines.append(f"file '{silences[key].as_posix()}'")
            cursor += ffprobe_dur(silences[key])

    listfile.write_text("\n".join(lines), encoding="utf-8")

    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0",
           "-i", str(listfile), "-c:a", "libmp3lame", "-b:a", "96k", str(out_path)]
    if subprocess.run(cmd).returncode != 0:
        print("  stream copy failed, re-encoding…")
        cmd[-3:-1] = ["-c:a", "libmp3lame", "-b:a", "96k"]
        subprocess.run(cmd, check=True)

    return offsets


# ---------------------------------------------------------------- captions

def ts(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def write_srt(chunks, workdir, offsets, out_path):
    cues, n = [], 0
    for i in range(len(chunks)):
        meta = workdir / f"{i:05d}.json"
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
                cues.append(f"{n}\n{ts(start)} --> {ts(end)}\n{' '.join(line)}\n")
                line, start = [], None
        if line:
            n += 1
            cues.append(f"{n}\n{ts(start)} --> {ts(end)}\n{' '.join(line)}\n")
    out_path.write_text("\n".join(cues), encoding="utf-8")


# ---------------------------------------------------------------- cli

async def list_voices(filter_):
    voices = await edge_tts.list_voices()
    for v in sorted(voices, key=lambda x: x["ShortName"]):
        if filter_ and filter_.lower() not in v["ShortName"].lower():
            continue
        print(f"{v['ShortName']:<34} {v['Gender']:<8} {v.get('Locale','')}")


def main():
    p = argparse.ArgumentParser(description="Long-form edge-tts narration.")
    p.add_argument("script", nargs="?", help="path to the .txt script")
    p.add_argument("-o", "--out", default="narration.mp3")
    p.add_argument("--voice", default="en-US-BrianNeural")
    p.add_argument("--rate", default="-15%", help='e.g. "-15%%"')
    p.add_argument("--pitch", default="-2Hz", help='e.g. "-2Hz"')
    p.add_argument("--volume", default="+0%")
    p.add_argument("--concurrency", type=int, default=3)
    p.add_argument("--preview", type=int, metavar="N",
                   help="render only the first N chunks (voice auditioning)")
    p.add_argument("--srt", action="store_true", help="also write an .srt")
    p.add_argument("--list-voices", nargs="?", const="", metavar="FILTER")
    args = p.parse_args()

    if args.list_voices is not None:
        asyncio.run(list_voices(args.list_voices))
        return

    if not args.script:
        p.error("give me a script file (or use --list-voices)")

    blocks = load_blocks(args.script)
    chunks = build_chunks(blocks)
    if args.preview:
        chunks = chunks[: args.preview]

    chars = sum(len(c["text"]) for c in chunks)
    words = sum(len(c["text"].split()) for c in chunks)
    print(f"{len(chunks)} chunks · {words:,} words · {chars:,} chars")
    print(f"rough runtime ≈ {words / 115 / 60:.1f} h at sleep pace\n")

    out_path = Path(args.out).resolve()
    workdir = out_path.parent / f".{out_path.stem}_chunks"
    workdir.mkdir(parents=True, exist_ok=True)

    print("synthesising…")
    asyncio.run(run_synthesis(chunks, args, workdir))

    print("\nstitching…")
    offsets = stitch(chunks, workdir, out_path)

    if args.srt:
        srt = out_path.with_suffix(".srt")
        write_srt(chunks, workdir, offsets, srt)
        print(f"captions → {srt}")

    print(f"\ndone → {out_path}  ({ffprobe_dur(out_path) / 3600:.2f} h)")
    print(f"chunk cache kept at {workdir} (delete it to force a full re-render)")


if __name__ == "__main__":
    main()
