"""Names the page needs as much as the mining does: the moods, a drum's subtypes, how a sample's file begins. By themselves here: what mines loads
torch, essentia and librosa with it, and the app must not hold those only to answer a page."""

MOOD_PROMPTS = {
    "dark": "dark, ominous music",
    "melancholic": "sad, melancholic, mournful music",
    "ethereal": "ethereal, angelic, heavenly sound",
    "warm": "warm, soft, analog sound",
    "eerie": "eerie, haunting, ghostly sound",
    "dreamy": "dreamy, hazy, blurred sound",
    "euphoric": "euphoric, uplifting, rave music",
    "lofi": "lo-fi, dusty, degraded old recording",
    "cold": "cold, metallic, industrial sound",
    "soulful": "soulful r&b singing",
    "hypnotic": "hypnotic, repetitive, minimal",
    "dubby": "dub techno, echo and reverb chords",
    "nocturnal": "night time city, rain at night",
    "pastoral": "pastoral, organic, acoustic, forest",
    "bright": "bright, shiny, clear sound",
}

SUBTYPE_PREFIX = {
    ("Vocals", "Phrases"): "VoxPhrase", ("Vocals", "Chops"): "VoxChop",
    ("Vocals", "Spoken"): "VoxSpoken", ("Vocals", "Choir & Group"): "VoxChoir",
    "Vocal Atmospheres": "VoxAtmos", "Pads & Atmospheres": "Pad", "Strings & Orchestral": "Strings", "Chords & Keys": "Keys",
    "Melodies & Leads": "Melody", "Textures & Field": "Texture", "Bass & Sub": "Bass",
}

ONE_SHOT_SUBTYPES = ["Kick", "Snare", "Rim & Clap", "Hat Closed", "Hat Open", "Ride", "Crash", "Tom", "Hand Drum",
                     "Shaker & Tamb", "Wood & Metal", "Orchestral", "Kick + Hat", "Kick + Snare", "Snare + Hat",
                     "Kick + Cymbal", "Snare + Cymbal", "Perc + Hat", "Other Combos"]
LOOP_SUBTYPES = ["Breaks", "Full Kit", "Tops", "Percussion Loops"]
SUBTYPES = ONE_SHOT_SUBTYPES + LOOP_SUBTYPES
PREFIX = {s: s.replace(" + ", "").replace(" & ", "").replace(" ", "") for s in SUBTYPES}
