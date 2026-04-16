"""
workflow.py — 5-step Moodsters asset analysis pipeline
"""
import base64
from pathlib import Path
from openai import OpenAI

# PDF extraction — uses pypdf (pure Python, no native deps)
try:
    from pypdf import PdfReader
    def extract_pdf_text(path: str) -> str:
        reader = PdfReader(path)
        return "\n".join(
            page.extract_text() or "" for page in reader.pages
        )
except ImportError:
    def extract_pdf_text(path: str) -> str:
        return f"[PDF at {path} — pypdf not installed]"

MOODSTERS_GUIDE = """
MOODSTERS CHARACTER & EMOTION GUIDE:
- Coz      = Happy          | Color: Yellow  #FFD700 | Personality: Energetic, sunny, loves to dance and cheer
- Lolly    = Loving         | Color: Pink    #FF69B4 | Personality: Warm, nurturing, loves hugs and kind words
- Tully    = Calm           | Color: Green   #4CAF50 | Personality: Peaceful, slow-breathing, loves nature and quiet
- Razzy    = Angry          | Color: Red     #E53935 | Personality: Hot-headed but learns to cool down, stomp & shake
- Quigly   = Scared/Afraid  | Color: Orange  #FF9800 | Personality: Nervous but brave, wide-eyed, loves comfort
- Snorf    = Sad            | Color: Blue    #1976D2 | Personality: Gentle, tearful, feels better with hugs

TONE: Warm, encouraging, playful — like Bluey or Daniel Tiger.
Short sentences. Big feelings. Lots of celebration.
"""

SYSTEM = f"""You are a children's digital game designer specializing in early childhood education (ages 3–6)
and social-emotional learning, working exclusively with the Moodsters brand.
{MOODSTERS_GUIDE}"""


def encode_image(path: str):
    ext = Path(path).suffix.lower()
    mt = {".jpg": "image/jpeg", ".jpeg": "image/jpeg",
          ".png": "image/png", ".gif": "image/gif",
          ".webp": "image/webp"}.get(ext, "image/png")
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode(), mt


def _chat(client, user, max_tokens=2500):
    resp = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user",   "content": user}],
        temperature=0.7, max_tokens=max_tokens,
    )
    return resp.choices[0].message.content.strip()


def _chat_vision(client, prompt, b64, media_type, max_tokens=2500):
    resp = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "system", "content": SYSTEM},
                  {"role": "user", "content": [
                      {"type": "text", "text": prompt},
                      {"type": "image_url",
                       "image_url": {"url": f"data:{media_type};base64,{b64}"}},
                  ]}],
        temperature=0.7, max_tokens=max_tokens,
    )
    return resp.choices[0].message.content.strip()


def run_workflow(api_key: str, asset_text: str = None,
                 image_b64: str = None, image_type: str = None,
                 progress_cb=None):
    client = OpenAI(api_key=api_key)

    def emit(n, label):
        if progress_cb:
            progress_cb(n, label)

    # Step 1
    p1 = """Analyze this Moodsters asset and extract clearly labeled sections:
1. CORE EMOTIONAL THEME
2. KEY ACTIVITIES / MECHANICS
3. TARGET AGE GROUP
4. CHARACTER APPEARANCES (map to guide)
5. ASSET SUMMARY (2–3 sentences)"""

    s1 = (_chat_vision(client, p1, image_b64, image_type)
          if image_b64 else _chat(client, f"{p1}\n\nASSET:\n{asset_text}"))
    emit(1, "Asset Analysis")

    # Step 2
    s2 = _chat(client, f"""Reframe content for children ages 3–6.
Output:
1. SIMPLIFIED EMOTIONAL CONCEPT (max 5-word sentences)
2. INTERACTION ADAPTATIONS (tap/drag/swipe/press & hold, under 30s each)
3. VISUAL CUE REPLACEMENTS (emoji / color codes)
4. SENSORY HOOKS (2–3 sounds / animations / haptic moments)
5. PACING NOTES

ASSET ANALYSIS:\n{s1}""")
    emit(2, "Simplified for Young Children")

    # Step 3
    s3 = _chat(client, f"""Write a complete interactive game script.
Include:
GAME TITLE (3–5 words)
CONCEPT SUMMARY (1 sentence)
SCENES (4–6): scene name, setting, child action, Moodster dialogue, transition
WIN CONDITION
CELEBRATION MOMENT

Dialogue: warm Bluey/Daniel Tiger style. Short sentences.

ASSET ANALYSIS:\n{s1}
SIMPLIFIED PLAN:\n{s2}""", max_tokens=2800)
    emit(3, "Game Script")

    # Step 4
    s4 = _chat(client, f"""Screen-by-screen digitization plan.
For EACH scene:
--- SCREEN [N]: [Name] ---
📐 LAYOUT:
🎯 MECHANIC:
🎭 CHARACTER:
🗣️ CHARACTER ACTION:
🌄 BACKGROUND:
✨ ANIMATIONS:
♿ ACCESSIBILITY NOTE:

GAME SCRIPT:\n{s3}""", max_tokens=2800)
    emit(4, "Digitization Plan")

    # Step 5
    s5 = _chat(client, f"""Character integration notes for every screen.
For EACH screen:
--- CHARACTER NOTES: Screen [N] ---
🌟 LEAD CHARACTER (+ why)
🎬 ANIMATION BRIEF: idle / correct / encourage / transition-out
💬 INTRO PROMPT (≤10 words)
🎁 REWARD RESPONSE (≤12 words)
🔊 VOICE DIRECTION
🎨 COLOR ACCENT (hex + name)

GAME SCRIPT:\n{s3}
DIGITIZATION PLAN:\n{s4}""", max_tokens=2800)
    emit(5, "Character Integration")

    return dict(s1=s1, s2=s2, s3=s3, s4=s4, s5=s5)
