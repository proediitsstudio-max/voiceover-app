# Voiceover Studio

Turns a written script into a narrated mp3, in your browser, on your own computer.
Nothing is uploaded anywhere except the text itself, which goes to Microsoft's free
Edge voice service to be spoken.

You never need to type a command. You double-click one file.

---

## Windows — the quick version

1. Double-click **`start.bat`**.
2. Wait. A black window appears and your browser opens at `http://127.0.0.1:8787`.
3. Paste your script, press **Full render**, wait for the bar to fill.
4. Play it in the page, or press **Download mp3**.

If something else on your machine is already using port 8787, the app quietly
moves to the next free one (8788, 8789, and so on), opens your browser there, and
prints the address it settled on — so just read the black window if you're unsure.

To stop the app, close the black window.

The very first run takes a minute or two while it sets itself up. Every run after
that starts in a couple of seconds.

---

## Windows — the first time, in full

### Step 1: Do you have Python?

`start.bat` will tell you if you don't. If it does, install Python:

- **Easiest:** open the **Microsoft Store**, search for **Python 3.12**, click Get.
- **Or:** go to <https://www.python.org/downloads/>, click the big yellow
  "Download Python" button, run the installer, and — this bit matters —
  **tick the box that says "Add python.exe to PATH"** on the very first screen
  before clicking Install.

Then double-click `start.bat` again.

### Step 2: Do you have ffmpeg?

ffmpeg is the tool that glues the spoken pieces into one mp3. Without it the app
still opens, but it shows a red message at the top and won't finish a render.

To install it:

1. Click the Start button, type **PowerShell**, and open it.
2. Paste this line in and press Enter:

   ```
   winget install --id Gyan.FFmpeg -e
   ```

3. Wait for it to say it succeeded. Close PowerShell.
4. Close the app's black window if it's open, and double-click `start.bat` again.

The red message should be gone.

### Step 3: Use it

Double-click `start.bat`. That's the whole routine from now on.

---

## Mac

Double-click **`start.command`**.

If macOS refuses to open it, open Terminal once, drag the folder in after typing
`cd `, press Enter, then run:

```
chmod +x start.command
```

After that the double-click works.

For ffmpeg on a Mac, install [Homebrew](https://brew.sh) and then run
`brew install ffmpeg` in Terminal.

---

## What the controls do

**Script box** — paste your text, or use **load a .txt file** to pull one in.

The layout of your text matters:

- A **blank line** between paragraphs adds a short breath (0.65 s).
- A line that's just a heading or a divider — `### Chapter Two`, `[Act One]`,
  `-----`, `=====` — adds a longer pause (2.5 s) and is **not read aloud**.

**Counters** — words, characters, how many pieces the script gets split into, and
roughly how long the finished audio will be. They update as you type.

**Voice** — every English voice Microsoft offers, fetched live when the app starts
and sorted into labelled groups: Deep / Authoritative, Documentary / Narration,
Sleep & Calm, Motivational / Energetic, Conversational / Casual, British & Other
Accents, then the same groupings again for female voices, then Other. Each entry
shows a friendly name, a one-line description of how it sounds, and its locale.
There's a search box above the list. Defaults to Brian.

**The ▶ button next to each voice** plays a short sample in that voice, using
whatever the rate and pitch sliders currently say — so you can hear what −15%
actually sounds like before committing to a two-hour render. It doesn't touch
your library and doesn't save anything you'll have to delete. The first play of
a given voice-and-setting takes a second or two while Microsoft generates it;
after that it's instant, because it's kept on disk. Click ▶ again to stop.

**Picking a voice sets the sliders for you.** Each group has a recommended rate
and pitch (sleep voices go slow and low, motivational voices fast and bright),
shown in the group heading and applied automatically when you choose a voice
from it. Move the sliders afterwards if you disagree — nothing is locked. The
three preset buttons keep their own exact settings and override this.

**Rate / Pitch** — speed (−30% to +30%) and tone (−8 Hz to +8 Hz).

### Rearranging the voice groups

Open `voices_config.py` in Notepad. The lists at the top are the whole mapping:
cut a voice's name out of one list, paste it into another, save, and restart the
app. You can also change a group's default rate/pitch, or reword any voice's
description, in the same file. A voice you delete from the mapping doesn't
vanish — it just falls into "Other".

**Presets** — one click sets all three:

| Preset | Voice | Rate | Pitch |
|---|---|---|---|
| Sleep / lore | Brian | −15% | −3 Hz |
| Calm narration | Andrew | −5% | −2 Hz |
| Energetic | Guy | +15% | +4 Hz |

**Polish audio** — runs the finished mp3 through a warmth-and-loudness pass:
a high-pass at 70 Hz, a small dip at 3.4 kHz to take the harshness off, gentle
compression, a low-pass at 9 kHz, a touch of room echo, and loudness normalisation
to −19 LUFS. You get both the raw and polished versions.

**Ambient bed** — upload a fireplace/rain/noise file. It loops under the whole
narration at whatever the volume slider says (0.05 is barely there, 0.25 is
noticeable), fades in and out, and stops when the narration stops.

**Generate .srt captions** — writes a subtitle file with correct timings for the
whole piece, not just per-piece.

**Preview** — renders only the first 3 chunks. Use it to audition a voice in
seconds instead of waiting for a full render.

**Full render** — the whole thing.

**Clear cache** — see below. It tells you how much space it freed.

**Library** — every past render, with its voice and settings, length, size and
date. Play, download or delete each one.

---

## Things worth knowing

**Every render gets its own filename.** The name is built from the voice, the
rate, the pitch and the exact time, so a new render can never hand you the
previous one's audio by mistake.

**It resumes.** Each spoken chunk is cached as it finishes. If a render dies
halfway — you closed the window, the wifi dropped, the power went — just press
render again with the same script and settings. The finished chunks are reused
instantly and it picks up where it stopped. Half-written chunks are thrown away
and redone.

**The cache grows.** Roughly 1 MB per minute of audio. Press **Clear cache** when
you want the space back; it only deletes the working chunks, never your finished
renders in `output/`.

**Long scripts take a while.** It generates 3 chunks at a time. A 3-hour script is
roughly 80 chunks and takes a good half hour. The window stays usable throughout —
the progress bar, chunk count and elapsed time keep updating.

**If a chunk fails** — a dropped connection, usually — it retries 3 times before
giving up, and tells you in plain English which part failed.

**It needs internet.** The voices come from Microsoft's service. The audio
processing is local, but the speech is not.

---

## Where things end up

```
output/     finished mp3s, .srt files, and a small .json per render
cache/      working chunks, safe to delete (that's what Clear cache does)
uploads/    ambient beds you've uploaded
.venv/      the Python environment, created on first run
```

`narrate.py` is the original command-line version. The app doesn't use it, but its
chunking, pause, caching and caption logic is what the app is built on.

---

## If something goes wrong

**Nothing happens when I double-click start.bat** — Python probably isn't
installed. See Step 1 above.

**Red message about ffmpeg** — see Step 2 above.

**"The voice service was unreachable"** — check your internet. If you're on a
VPN or a work network, try turning the VPN off.

**The browser opens but the page won't load** — give the black window a few more
seconds, then refresh the page.

**The page redirects somewhere else** — if refreshing sends you to a different
site (a dev server on port 3000, say) instead of this app, an old service worker
registered on `localhost` is hijacking it. Service workers capture `localhost` on
*every* port, which is exactly why this app uses `127.0.0.1` and never the word
"localhost". To clear the culprit out for good:

1. Open a new Chrome tab and go to `chrome://serviceworker-internals`
2. Find any entry whose scope starts with `http://localhost`
3. Click **Unregister** next to it
4. Reload `http://127.0.0.1:8787`

(In Edge the same page is `edge://serviceworker-internals`. In Firefox it's
`about:debugging#/runtime/this-firefox`, under Service Workers.)

Always use the `127.0.0.1` address, never `localhost`, and this can't come back.

**I'm not sure which address to use** — read the black window. It always prints
the real one, like `Voiceover app running at http://127.0.0.1:8788`. You don't
have to do anything when the port moves; the page works the same on any port.

**I want to pin it to one specific port** — set a `PORT` environment variable
before starting and the app will use exactly that, with no searching. If that
port turns out to be taken it says so plainly instead of wandering off to
another one.

**I want to start completely fresh** — delete the `.venv` folder and double-click
`start.bat` again. It will rebuild itself.
