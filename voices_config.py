"""
voices_config.py -- which voice belongs in which group, and how each group sounds.

EDIT THIS FILE to reorganise the voice picker. Nothing else needs changing.

  * To move a voice, cut its name out of one list in VOICE_GROUPS and paste it
    into another. Order inside a list is the order shown.
  * To change how a group sounds by default, edit its rate/pitch in CATEGORIES.
  * To reword a voice's label, edit VOICE_INFO.

Any English voice that Microsoft offers but that isn't listed in VOICE_GROUPS
shows up under "Other" automatically -- nothing disappears. Any voice listed
here that Microsoft stops offering is skipped silently.

The groupings follow the personality tags Microsoft publishes for each voice
(Authority, Rational, Casual, Passion, Cheerful, and so on), not guesswork.
"""

# ---------------------------------------------------------------- groups
# name   -- the heading shown in the picker
# rate   -- default speed (%) applied when you pick a voice from this group
# pitch  -- default pitch (Hz) applied at the same time
# blurb  -- one line shown under the heading

CATEGORIES = [
    {
        "name": "Deep / Authoritative",
        "rate": -8, "pitch": -3,
        "blurb": "Weighty and certain. For anything that needs to sound true.",
    },
    {
        "name": "Documentary / Narration",
        "rate": -5, "pitch": -2,
        "blurb": "Even, unhurried, invisible. The default for long-form telling.",
    },
    {
        "name": "Sleep & Calm",
        "rate": -15, "pitch": -3,
        "blurb": "Slow and low, to be half-listened to in the dark.",
    },
    {
        "name": "Motivational / Energetic",
        "rate": 15, "pitch": 4,
        "blurb": "Forward-leaning and bright. Keeps a listener awake.",
    },
    {
        "name": "Conversational / Casual",
        "rate": 0, "pitch": 0,
        "blurb": "Natural, unperformed, like someone talking to you.",
    },
    {
        "name": "British & Other Accents",
        "rate": -5, "pitch": 0,
        "blurb": "Male voices from outside the US.",
    },
    {
        "name": "Female: Deep / Authoritative",
        "rate": -8, "pitch": -3,
        "blurb": "Weighty and certain.",
    },
    {
        "name": "Female: Documentary / Narration",
        "rate": -5, "pitch": -2,
        "blurb": "Even and unhurried, built for long-form.",
    },
    {
        "name": "Female: Sleep & Calm",
        "rate": -15, "pitch": -3,
        "blurb": "Slow and low, for night listening.",
    },
    {
        "name": "Female: Motivational / Energetic",
        "rate": 15, "pitch": 4,
        "blurb": "Bright and forward-leaning.",
    },
    {
        "name": "Female: Conversational / Casual",
        "rate": 0, "pitch": 0,
        "blurb": "Natural and unperformed.",
    },
    {
        "name": "Female: British & Other Accents",
        "rate": -5, "pitch": 0,
        "blurb": "Female voices from outside the US.",
    },
    {
        "name": "Other",
        "rate": 0, "pitch": 0,
        "blurb": "Everything that doesn't sit cleanly in a group above.",
    },
]

DEFAULT_VOICE = "en-US-BrianNeural"

# The sentence used for the little preview buttons. Long enough to hear a
# voice settle, short enough to generate in a second or two.
SAMPLE_TEXT = (
    "The fog came in just after midnight, and the whole town went quiet. "
    "Nobody remembers who noticed the light first."
)


# ---------------------------------------------------------------- mapping

VOICE_GROUPS = {
    "Deep / Authoritative": [
        "en-US-ChristopherNeural",
        "en-US-SteffanNeural",
    ],
    "Documentary / Narration": [
        "en-US-AndrewNeural",
        "en-US-EricNeural",
    ],
    "Sleep & Calm": [
        "en-US-BrianNeural",
    ],
    "Motivational / Energetic": [
        "en-US-GuyNeural",
        "en-US-RogerNeural",
    ],
    "Conversational / Casual": [
        "en-US-BrianMultilingualNeural",
        "en-US-AndrewMultilingualNeural",
    ],
    "British & Other Accents": [
        "en-GB-RyanNeural",
        "en-GB-ThomasNeural",
        "en-IE-ConnorNeural",
        "en-AU-WilliamMultilingualNeural",
        "en-NZ-MitchellNeural",
        "en-CA-LiamNeural",
        "en-ZA-LukeNeural",
        "en-IN-PrabhatNeural",
        "en-HK-SamNeural",
        "en-SG-WayneNeural",
        "en-PH-JamesNeural",
        "en-KE-ChilembaNeural",
        "en-NG-AbeoNeural",
        "en-TZ-ElimuNeural",
    ],
    "Female: Deep / Authoritative": [
        "en-US-AriaNeural",
    ],
    "Female: Documentary / Narration": [
        "en-US-MichelleNeural",
    ],
    "Female: Sleep & Calm": [
        "en-US-JennyNeural",
    ],
    "Female: Motivational / Energetic": [
        "en-US-EmmaNeural",
        "en-US-EmmaMultilingualNeural",
    ],
    "Female: Conversational / Casual": [
        "en-US-AvaNeural",
        "en-US-AvaMultilingualNeural",
    ],
    "Female: British & Other Accents": [
        "en-GB-SoniaNeural",
        "en-GB-LibbyNeural",
        "en-GB-MaisieNeural",
        "en-IE-EmilyNeural",
        "en-AU-NatashaNeural",
        "en-NZ-MollyNeural",
        "en-CA-ClaraNeural",
        "en-ZA-LeahNeural",
        "en-IN-NeerjaNeural",
        "en-IN-NeerjaExpressiveNeural",
        "en-HK-YanNeural",
        "en-SG-LunaNeural",
        "en-PH-RosaNeural",
        "en-KE-AsiliaNeural",
        "en-NG-EzinneNeural",
        "en-TZ-ImaniNeural",
    ],
    "Other": [
        # Genuinely hard to place: a deliberately child-like cartoon voice,
        # no use for narration, so it isn't forced into a narration group.
        "en-US-AnaNeural",
    ],
}


# ---------------------------------------------------------------- labels
# short name -> (friendly name, one-line character description)
# Descriptions follow Microsoft's published personality tags.

VOICE_INFO = {
    # -- US male
    "en-US-ChristopherNeural": ("Christopher", "Reliable and authoritative; the classic news baritone."),
    "en-US-SteffanNeural": ("Steffan", "Dark and rational; serious without being cold."),
    "en-US-AndrewNeural": ("Andrew", "Warm, confident and honest. Very easy to listen to for hours."),
    "en-US-AndrewMultilingualNeural": ("Andrew (Multilingual)", "The same warm confidence, on the smoother multilingual engine."),
    "en-US-EricNeural": ("Eric", "Level and rational. Steps out of the way of the words."),
    "en-US-BrianNeural": ("Brian", "Approachable, casual and sincere. The sleep-and-lore standard."),
    "en-US-BrianMultilingualNeural": ("Brian (Multilingual)", "Brian's casual sincerity, noticeably smoother."),
    "en-US-GuyNeural": ("Guy", "Passionate and driving. Built for momentum."),
    "en-US-RogerNeural": ("Roger", "Lively and quick on its feet."),
    # -- US female
    "en-US-AriaNeural": ("Aria", "Positive and confident; the most commanding US female voice."),
    "en-US-MichelleNeural": ("Michelle", "Friendly and pleasant, with a newsreader's evenness."),
    "en-US-JennyNeural": ("Jenny", "Considerate and comforting. Settles a listener down."),
    "en-US-EmmaNeural": ("Emma", "Cheerful and clear. Bright without being shrill."),
    "en-US-EmmaMultilingualNeural": ("Emma (Multilingual)", "Emma's brightness on the smoother multilingual engine."),
    "en-US-AvaNeural": ("Ava", "Expressive, caring and pleasant. Sounds like a real conversation."),
    "en-US-AvaMultilingualNeural": ("Ava (Multilingual)", "Ava's warmth, smoother and more natural still."),
    "en-US-AnaNeural": ("Ana", "Deliberately child-like cartoon voice. Not a narration voice."),
    # -- male accents
    "en-GB-RyanNeural": ("Ryan", "British. Friendly and level."),
    "en-GB-ThomasNeural": ("Thomas", "British. Drier and more clipped than Ryan."),
    "en-IE-ConnorNeural": ("Connor", "Irish. Warm and easy."),
    "en-AU-WilliamMultilingualNeural": ("William (Multilingual)", "Australian. Relaxed, on the smoother engine."),
    "en-NZ-MitchellNeural": ("Mitchell", "New Zealand. Friendly and unhurried."),
    "en-CA-LiamNeural": ("Liam", "Canadian. Neutral and pleasant."),
    "en-ZA-LukeNeural": ("Luke", "South African. Steady and positive."),
    "en-IN-PrabhatNeural": ("Prabhat", "Indian. Clear and measured."),
    "en-HK-SamNeural": ("Sam", "Hong Kong. Crisp and friendly."),
    "en-SG-WayneNeural": ("Wayne", "Singaporean. Even and clear."),
    "en-PH-JamesNeural": ("James", "Filipino. Warm and open."),
    "en-KE-ChilembaNeural": ("Chilemba", "Kenyan. Rich and friendly."),
    "en-NG-AbeoNeural": ("Abeo", "Nigerian. Full and positive."),
    "en-TZ-ElimuNeural": ("Elimu", "Tanzanian. Calm and clear."),
    # -- female accents
    "en-GB-SoniaNeural": ("Sonia", "British. Poised and warm."),
    "en-GB-LibbyNeural": ("Libby", "British. Younger and lighter than Sonia."),
    "en-GB-MaisieNeural": ("Maisie", "British. Noticeably youthful."),
    "en-IE-EmilyNeural": ("Emily", "Irish. Bright and friendly."),
    "en-AU-NatashaNeural": ("Natasha", "Australian. Friendly and positive."),
    "en-NZ-MollyNeural": ("Molly", "New Zealand. Warm and relaxed."),
    "en-CA-ClaraNeural": ("Clara", "Canadian. Neutral and pleasant."),
    "en-ZA-LeahNeural": ("Leah", "South African. Gentle and positive."),
    "en-IN-NeerjaNeural": ("Neerja", "Indian. Clear and friendly."),
    "en-IN-NeerjaExpressiveNeural": ("Neerja (Expressive)", "Indian. More animated than standard Neerja."),
    "en-HK-YanNeural": ("Yan", "Hong Kong. Light and clear."),
    "en-SG-LunaNeural": ("Luna", "Singaporean. Soft and even."),
    "en-PH-RosaNeural": ("Rosa", "Filipino. Warm and friendly."),
    "en-KE-AsiliaNeural": ("Asilia", "Kenyan. Bright and positive."),
    "en-NG-EzinneNeural": ("Ezinne", "Nigerian. Full and friendly."),
    "en-TZ-ImaniNeural": ("Imani", "Tanzanian. Calm and warm."),
}


# ---------------------------------------------------------------- helpers

def category_defaults():
    """group name -> {'rate': int, 'pitch': int} for the auto-applied sliders."""
    return {c["name"]: {"rate": c["rate"], "pitch": c["pitch"]} for c in CATEGORIES}


def friendly(short_name, gender=""):
    """Label + description for a voice, inventing something sane if unlisted."""
    if short_name in VOICE_INFO:
        return VOICE_INFO[short_name]
    # e.g. "en-US-SomeNewNeural" -> "SomeNew"
    bare = short_name.split("-")[-1].replace("Neural", "") or short_name
    note = "Newly added by Microsoft; not yet categorised."
    if gender:
        note = "%s voice, newly added by Microsoft; not yet categorised." % gender
    return bare, note


def group_voices(live_voices):
    """Fold the live edge-tts list into the groups above.

    live_voices: [{'name','gender','locale'}, ...] straight from edge-tts.
    Returns [{'name','blurb','rate','pitch','voices':[...]}, ...], empty
    groups dropped, and anything unlisted swept into "Other".
    """
    by_name = {v["name"]: v for v in live_voices}
    placed = set()
    out = []

    for cat in CATEGORIES:
        if cat["name"] == "Other":
            continue
        rows = []
        for short in VOICE_GROUPS.get(cat["name"], []):
            v = by_name.get(short)
            if not v:
                continue          # Microsoft dropped it; skip quietly
            label, desc = friendly(short, v.get("gender", ""))
            rows.append({
                "name": short, "label": label, "desc": desc,
                "locale": v.get("locale", ""), "gender": v.get("gender", ""),
            })
            placed.add(short)
        if rows:
            out.append({
                "name": cat["name"], "blurb": cat["blurb"],
                "rate": cat["rate"], "pitch": cat["pitch"], "voices": rows,
            })

    # whatever the mapping never mentioned
    leftovers = []
    for short in VOICE_GROUPS.get("Other", []):
        if short in by_name and short not in placed:
            placed.add(short)
            leftovers.append(short)
    for v in live_voices:
        if v["name"] not in placed:
            leftovers.append(v["name"])

    if leftovers:
        other = next(c for c in CATEGORIES if c["name"] == "Other")
        rows = []
        for short in leftovers:
            v = by_name[short]
            label, desc = friendly(short, v.get("gender", ""))
            rows.append({
                "name": short, "label": label, "desc": desc,
                "locale": v.get("locale", ""), "gender": v.get("gender", ""),
            })
        out.append({
            "name": other["name"], "blurb": other["blurb"],
            "rate": other["rate"], "pitch": other["pitch"], "voices": rows,
        })

    return out
