"""
game_generator.py
Takes the workflow output (s3 script + s4 digitization plan + s5 character notes)
and generates a complete, self-contained HTML5 game file.
"""
from openai import OpenAI

GAME_SYSTEM = """You are an expert HTML5/CSS/JavaScript game developer specializing in
children's interactive games for ages 3–6, optimized for tablets and touchscreens.
You write complete, self-contained, bug-free code with no external dependencies."""

GAME_PROMPT_TEMPLATE = """
Using the Moodsters game script, digitization plan, and character notes below,
generate a COMPLETE, SELF-CONTAINED HTML5 interactive game.

=== GAME SCRIPT ===
{script}

=== DIGITIZATION PLAN ===
{plan}

=== CHARACTER NOTES ===
{chars}

=== REQUIREMENTS ===

OUTPUT: A single complete HTML file with all CSS and JS embedded.
NO external libraries. NO CDN links. Vanilla HTML/CSS/JS only.

GAME STRUCTURE:
- Scene-based: each scene is a full-screen div, shown one at a time
- 4–6 scenes matching the script exactly
- Final celebration scene with confetti animation

INTERACTIONS (implement each mechanic precisely as specified):
- TAP scenes: large tap targets, onClick/touchend events, visual ripple on tap
- DRAG scenes: draggable elements using mousedown/touchstart + mousemove/touchmove + mouseup/touchend
- SLIDER scenes: input[type=range] OR custom drag-based vertical/horizontal slider
- MATCH scenes: drag items to drop zones, snap on correct match

CHARACTERS:
- Represent each Moodster as a large colored emoji circle + their signature emoji
  Coz (Happy)    → 🟡 background #FFD700, emoji 😄
  Lolly (Loving) → 🩷 background #FF69B4, emoji 🥰
  Tully (Calm)   → 🟢 background #4CAF50, emoji 😌
  Razzy (Angry)  → 🔴 background #E53935, emoji 😡
  Quigly (Scared)→ 🟠 background #FF9800, emoji 😨
  Snorf (Sad)    → 🔵 background #1976D2, emoji 😢
- Characters have idle bounce animation (CSS keyframes)
- Characters show reaction animations on correct interaction (spin, jump, grow)
- Speech bubbles appear with character dialogue

VISUAL DESIGN:
- Full viewport (100vw × 100vh), no scrollbars
- Large rounded buttons (min 80px touch targets)
- Moodsters color palette throughout
- Smooth CSS transitions between scenes (fade in/out)
- Background gradients matching each scene's emotional tone
- Progress dots at top showing which scene child is on
- Big readable font (min 18px), rounded/playful typeface via CSS

AUDIO (Web Audio API — no external files):
- Simple beep tones on correct interaction (short oscillator bursts)
- Victory fanfare on completion (chord progression using oscillators)
- All sounds optional/muted if browser blocks autoplay

COMPLETION:
- After last scene: full-screen celebration
- Confetti rain animation (CSS/JS particle system)
- All Moodsters emoji characters dance (CSS bounce keyframes)
- "Great Job! ⭐" message with child's achievement
- Replay button to restart

CODE QUALITY:
- Clean, commented JavaScript
- Mobile-first CSS (works on tablet 768px+, desktop)
- No console errors
- Graceful touch + mouse support

OUTPUT THE COMPLETE HTML FILE. Start with <!DOCTYPE html> and end with </html>.
No explanation text before or after. Just the complete HTML.
"""


def generate_game(api_key: str, s3: str, s4: str, s5: str) -> str:
    """Returns complete HTML string for the game."""
    client = OpenAI(api_key=api_key)

    prompt = GAME_PROMPT_TEMPLATE.format(
        script=s3[:3000],
        plan=s4[:2500],
        chars=s5[:2000],
    )

    # Use a higher token limit for full game generation
    resp = client.chat.completions.create(
        model="gpt-4o",
        messages=[
            {"role": "system", "content": GAME_SYSTEM},
            {"role": "user",   "content": prompt},
        ],
        temperature=0.4,   # lower = more reliable code
        max_tokens=4096,
    )

    html = resp.choices[0].message.content.strip()

    # Clean up any markdown code fences if the model adds them
    if html.startswith("```"):
        lines = html.split("\n")
        html = "\n".join(lines[1:])
    if html.endswith("```"):
        html = html[:-3].rstrip()

    return html
