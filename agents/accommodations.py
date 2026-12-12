"""Research-based learning-support adaptations.

A teacher or parent records a student's learning needs on their profile. Each need maps to concrete adaptations for
how the agents teach and assess. Every adaptation carries the short key of its source; full citations and links are
in RESEARCH.md. The Profiler never diagnoses: it can only note observed patterns for a teacher or parent to review,
and those notes do not switch adaptations on.
"""
import re

# Applied to every student (Universal Design for Learning: design for the margins, and everyone benefits).
UNIVERSAL = [
    ("Present one idea at a time in short steps, and check understanding after each step.", "Rosenshine 2012; Sweller 1988"),
    ("Use plain language and short sentences; explain any new term the first time it appears.", "CAST 2024"),
    ("Offer more than one way in: a line from the material, a concrete example, or a described picture.", "CAST 2024"),
    ("Let the student show understanding in the way that works for them: typed, spoken, or by example.", "CAST 2024"),
]

NEEDS = {
    "dyslexia": {
        "label": "Dyslexia / reading difficulty",
        "teach": [
            ("Keep reading load low: at most 3 short sentences per paragraph, bullet points, key words in bold.", "Mayer & Moreno 2003; CAST 2024"),
            ("Remind the student they can turn on Read aloud; text-to-speech supports comprehension for students with reading disabilities.", "Wood et al. 2018"),
            ("Be explicit and structured: name the step you are on and what comes next.", "Rosenshine 2012; Lyon et al. 2003"),
            ("Accept spoken answers (the microphone) as fully as written ones.", "CAST 2024"),
            ("Never correct or comment on spelling or grammar unless the material is about spelling.", "Sireci et al. 2005"),
        ],
        "assess": [
            ("Write questions with short, plain wording and no unnecessary reading; keep the same thinking demand.", "Sireci et al. 2005; CAST 2024"),
            ("Do not deduct for spelling, grammar or transcription errors; judge the ideas.", "Sireci et al. 2005"),
        ],
    },
    "adhd": {
        "label": "ADHD / attention",
        "teach": [
            ("Keep each reply very short (about 60 words) with exactly one question at the end.", "Sweller 1988; Rosenshine 2012"),
            ("State a clear mini-goal and show progress, e.g. 'Step 2 of 4'.", "DuPaul et al. 2012"),
            ("Give immediate, specific feedback on every answer.", "DuPaul et al. 2012"),
            ("After about 6 exchanges on one concept, offer a 1-minute stretch break before continuing.", "CAST 2024"),
        ],
        "assess": [
            ("Keep each question to a single task; split multi-part questions into separate questions.", "Sweller 1988"),
            ("The work is untimed: do not reward or penalise speed.", "Sireci et al. 2005"),
        ],
    },
    "dyscalculia": {
        "label": "Dyscalculia / maths difficulty",
        "teach": [
            ("Use the concrete-representational-abstract sequence: start with real objects or a story, then a picture, "
             "table or number line described in words, and only then symbols.", "Witzel et al. 2003"),
            ("Use explicit, systematic steps and ask the student to say their strategy out loud as they go.", "Gersten et al. 2009; Fuchs et al. 2021"),
            ("Use visual representations (tables, number lines, bar models) described in text.", "Gersten et al. 2009; Fuchs et al. 2021"),
            ("Separate the idea from the arithmetic: if the reasoning is right, point out a calculation slip gently and let them fix it.", "Gersten et al. 2009"),
        ],
        "assess": [
            ("Use friendly numbers unless computation is the skill being tested.", "Fuchs et al. 2021"),
            ("Give credit for correct reasoning even when there is an arithmetic slip; note the slip separately.", "Sireci et al. 2005"),
        ],
    },
    "low_vision": {
        "label": "Low vision",
        "teach": [
            ("Never rely on something only visible: describe any diagram, graph or table fully in words.", "CAST 2024"),
            ("Use clear structure (short headings and lists) so text is easy to follow with zoom or a screen reader.", "CAST 2024"),
            ("Remind the student they can use Larger text, High contrast and Read aloud.", "CAST 2024; Wood et al. 2018"),
        ],
        "assess": [
            ("Do not use questions that depend on reading a picture; give the same information in words.", "Sireci et al. 2005; CAST 2024"),
        ],
    },
    "hearing": {
        "label": "Deaf / hard of hearing",
        "teach": [
            ("Everything must work in text: never rely on audio, and always offer to type instead of speak.", "CAST 2024; Gernsbacher 2015"),
            ("Use clear written structure and define vocabulary in writing, with an example.", "CAST 2024"),
        ],
        "assess": [
            ("If the homework is oral, the student may type their answers; judge them exactly as spoken answers.", "Sireci et al. 2005"),
        ],
    },
}

CHOICES = [(k, v["label"]) for k, v in NEEDS.items()]


def _lines(items):
    return "\n".join(f"- {text} [{src}]" for text, src in items)


def support_block(student, assess=False):
    """Prompt section listing the adaptations this student should get. Empty-needs students get the universal ones."""
    profile = getattr(student, "profile", None)
    needs = [n for n in (getattr(profile, "learning_needs", None) or []) if n in NEEDS]
    notes = (getattr(profile, "support_notes", "") or "").strip()
    key = "assess" if assess else "teach"
    out = ["LEARNING SUPPORT (research-based; apply these silently, never mention a diagnosis to the student):",
           "Universal design for every student:", _lines(UNIVERSAL)]
    for n in needs:
        out += [f"Recorded need: {NEEDS[n]['label']}. Adaptations:", _lines(NEEDS[n][key])]
    if notes:
        out.append(f"Notes from the teacher or parent: {notes}")
    return "\n".join(out)


# Students must never learn they have been tagged. The prompts forbid it; this is the code-level backstop for any text
# a student can see (tutor replies, their feedback, their learner profile): drop any sentence that names a need.
LABEL_RE = re.compile(
    r"\b(dyslexi\w*|adhd|attention[- ]deficit|dyscalcul\w*|low[- ]vision|visual(ly)? impair\w*|deaf\w*|"
    r"hard[- ]of[- ]hearing|hearing (loss|impair\w*)|disabilit\w*|diagnos\w*|iep|504 plan|"
    r"learning (need|support|difficult)\w*|special needs?)\b", re.I)
_SENTENCE_RE = __import__("re").compile(r"(?<=[.!?])\s+|\n")


def scrub_labels(text):
    if not isinstance(text, str) or not LABEL_RE.search(text):
        return text
    parts = [p for p in _SENTENCE_RE.split(text) if p and not LABEL_RE.search(p)]
    return " ".join(parts).strip()
