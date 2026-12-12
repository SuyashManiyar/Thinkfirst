# ThinkFirst

**AI that guides the thinking, never hands over the answer.**

An AI tutor that **guides students to answers instead of handing them over**. Django + a multi-agent harness on
Google Gemini. Built for the Applied AI in Education Hackathon.

> In a trial with nearly 1,000 high school students, an unrestricted ChatGPT-style tutor raised practice scores
> by 48% but lowered exam scores by 17%. ThinkFirst is built on the opposite principle: the effort of thinking is
> what builds learning. AI is for accessibility, not effortlessness.

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
# put your Gemini key in .env (LLM_API_KEY=...). If .env is missing: cp .env.example .env
python manage.py migrate
python manage.py seed_demo  # demo class, accounts, material, homework
python manage.py runserver
```

Open http://127.0.0.1:8000 and log in (password `demo1234` for every account):

- Teachers: `teacher` (Ms. Rivera, "Biology, Period 3", join code `BIO8P3`) and `teacher2` (Mr. Okafor, "Math, Period 5", join code `MATH8P5`).
- Students, all enrolled in both classes: `maya`, `leo`, `ava`, `noah`, `zoe`, `ethan`, `priya`, `omar`, `lily`, `sam`.
- Parents, one per student: `parent` (Maya's) and `<student>_parent` for the rest, such as `leo_parent`.

`python manage.py createsuperuser` gives you `/admin/`.

Learning support: leo (dyslexia), omar (ADHD) and zoe (low vision) have needs recorded, so the agents adapt for them. Only teachers and parents can see these; students never see a label. Run `python manage.py simulate_demo` after `seed_demo` to fill the dashboards with simulated (hand-written) activity. See [RESEARCH.md](RESEARCH.md) for every adaptation and its source.

Without a key the app runs in **demo mode** (header badge) with canned agent replies, so the UI always works.

## LLM configuration (`.env`)

| Variable | Meaning |
|---|---|
| `LLM_API_KEY` | Your Gemini API key. Leave the placeholder for demo mode. |
| `LLM_BASE_URL` | Preset to Gemini's OpenAI-compatible endpoint. Any OpenAI-compatible endpoint works. |
| `LLM_MODEL` | Preset to `gemini-3.5-flash` (verified working). `gemini-flash-latest` also works. |
| `LLM_REASONING_EFFORT` | `low` keeps Gemini's thinking fast for chat. |
| `LLM_MAX_TOKENS` | Output limit. Gemini thinking tokens count toward it, so keep it generous (8192). |
| `LLM_CONTEXT_BUDGET`, `CHAT_WINDOW` | Context management for long chats (see below). |

## Two kinds of homework (teacher chooses)

1. **Guided concepts.** The teacher picks syllabus concepts (AI-extracted from the material, editable, custom ones
   allowed). The homework *is* a conversation: the AI tutor knows the material and walks the student through each
   concept with check questions. A live checklist turns green only when the student explains or applies a concept
   **in their own words**. On finish, the Evaluator scores each concept from the transcript.
2. **Test sheet.** The AI drafts a fixed set of questions (short answer, MCQ, applied problems) tagged to concepts;
   the teacher edits, removes or regenerates them before assigning. Written or **oral** (voice in, voice out).
   Students may open a learning session with the tutor first, or go straight to the sheet. That choice is tracked.

Homework is assigned to a **class** with a **deadline**; every student in the class gets it. Late and missing work
is flagged.

## Interfaces

- **Teacher**: classes with join codes and rosters; upload material (syllabus auto-extracted); AI homework drafting
  and review; class progress grid; class concept mastery; per-homework table (learning time, hint dependence, live
  concept progress, scores, thinking profile); full transcripts; teacher reports; AI activity log.
- **Student**: homework list with deadlines; guided homework chat with live concept checklist; test sheets with
  optional learn-first; feedback; own syllabus progress and learner profile; self-study with adaptive practice quizzes.
- **Parent**: the syllabus (every concept in the child's assigned material); which concepts are learned, in progress
  or not yet assessed; homework completion and on-time rate; average score; tutor time; plain-language reports.

## The agent team

| Agent | Skill file | Job |
|---|---|---|
| Syllabus Extractor | `agents/skills/syllabus.md` | Turns uploaded material into plain-language concepts that teachers, students and parents all see. |
| Material Teacher | `agents/skills/teacher.md` | Socratic tutoring grounded in the material with a 4-step hint ladder. Never gives final answers. Emits hidden tags (`[[signal: ...]]`, `[[concept: name \| understood]]`) that drive the hint ladder and the live checklist. |
| Homework Generator | `agents/skills/homework_generator.md` | Drafts concept-tagged test sheets for teacher review; adaptive practice quizzes for self-study. |
| Evaluator | `agents/skills/evaluator.md` | Scores **thinking**, not just answers: understanding, reasoning, problem solving, independence (0-5), per question or per concept, using answers and transcripts as evidence. |
| Report Generator | `agents/skills/report_generator.md` | Plain-language parent report ("how you can help at home") and an actionable teacher report. |
| Profiler | `agents/skills/profiler.md` | Maintains the long-term student persona (summary, strengths, misconceptions, preferences, independence). |
| Summarizer | `agents/skills/summarizer.md` | Context manager: folds older chat turns into a rolling memory. |

All agents share `agents/skills/_principles.md`. Change behaviour by editing the Markdown skills, no code needed.

- **Harness** (`agents/harness.py`): each agent = skill file + context builder + output contract (text or JSON, with
  one automatic JSON repair retry) + an offline mock. Every call is logged to `AgentRun` (teachers see it).
- **Orchestrator** (`agents/orchestrator.py`): upload → syllabus; homework → draft → teacher review → assign;
  learning turns; submission → evaluate → concept progress → reports → persona update.
- **Concept progress** (`ConceptProgress`): per-student mastery of every syllabus concept, blended across homework
  (60% latest, 40% history). "Learned" means at least 70%.

## Handling context growth

Interactive sessions get long, so no agent ever receives the full history:

- **Rolling memory.** Only the last `CHAT_WINDOW` messages go in verbatim. Older turns are folded in batches by the
  Summarizer into `StudySession.memory`: concepts covered, misconceptions, where the student got stuck, where they
  left off.
- **Retrieval, not the whole document.** Each tutor turn gets only the 3 most relevant chunks of the material
  (`agents/retrieval.py`); generators get an evenly sampled overview.
- **Compact state instead of history.** Concept status, hint level and a short persona are injected as structured state.
- **Hard token budget.** The harness estimates tokens and drops the oldest verbatim turns if a prompt would exceed
  `LLM_CONTEXT_BUDGET`.
- **Compact transcripts for grading.** Evaluator, Reporter and Profiler get each session's summary plus recent turns.

## Accessibility

Read-aloud of tutor replies, voice input in chat, oral test sheets (browser speech-to-text and text-to-speech),
larger text, dyslexia-friendly font, high contrast, skip link and ARIA labels. Voice works best in Chrome or Edge.

## Tests

```bash
python manage.py test core
```
Covers teacher homework creation and assignment, guided concept homework, test sheets with optional learning,
self-study practice, class joining, permissions, and context compaction on a long chat, all in mock mode.

See `DEMO.md` for a 3-minute demo script mapped to the judging focus areas.

## After the hackathon
Embedding retrieval, OCR for scanned PDFs, Google Classroom/LTI, emailed parent reports, multilingual tutoring,
a classroom study comparing independence and exam outcomes against unrestricted AI help, and a privacy review for
minors (COPPA/FERPA).
