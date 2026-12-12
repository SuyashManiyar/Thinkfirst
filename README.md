# ThinkFirst

**AI that guides the thinking, never hands over the answer.**

An AI tutor that **guides students to answers instead of handing them over**. Django + a multi-agent harness on
Google Gemini. Built for the Applied AI in Education Hackathon.

> In a trial with nearly 1,000 high school students, an unrestricted ChatGPT-style tutor raised practice scores
> by 48% but lowered exam scores by 17%. ThinkFirst is built on the opposite principle: the effort of thinking is
> what builds learning. AI is for accessibility, not effortlessness.
<img width="999" height="567" alt="image" src="https://github.com/user-attachments/assets/85ca741c-8e69-4c72-a050-52ce46f6d82d" />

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

## Roadmap

### Understand handwriting and sketches
Let students work with a tablet stylus, or photograph pen-and-paper work, so the tutor can read their working,
diagrams and scribbles and aim its hint at the exact step that went off track. It still never gives the answer.

The research is promising but mixed, so this will be offered as a choice and measured, not assumed to help:
- Drawing your own representation is one of eight generative strategies that improve understanding
  (Fiorella & Mayer, 2016).
- In young children, practising handwriting builds letter-processing brain networks more than typing
  (James & Engelhardt, 2012), and handwriting shows wider brain connectivity than typing in EEG (Askvik et al., 2020).
- Longhand notes beat laptop notes in one study (Mueller & Oppenheimer, 2014), but a direct replication found no
  reliable advantage (Morehead et al., 2019).

References:
- Askvik, E. O., van der Weel, F. R., & van der Meer, A. L. H. (2020). The importance of cursive handwriting over
  typewriting for learning in the classroom: A high-density EEG study of 12-year-old children and young adults.
  *Frontiers in Psychology, 11*, 1810. https://doi.org/10.3389/fpsyg.2020.01810
- Fiorella, L., & Mayer, R. E. (2016). Eight ways to promote generative learning. *Educational Psychology Review,
  28*(4), 717–741. https://doi.org/10.1007/s10648-015-9348-9
- James, K. H., & Engelhardt, L. (2012). The effects of handwriting experience on functional brain development in
  pre-literate children. *Trends in Neuroscience and Education, 1*(1), 32–42. https://pmc.ncbi.nlm.nih.gov/articles/PMC4274624/
- Morehead, K., Dunlosky, J., & Rawson, K. A. (2019). How much mightier is the pen than the keyboard for note-taking?
  A replication and extension of Mueller and Oppenheimer (2014). *Educational Psychology Review, 31*(3), 753–780.
  https://doi.org/10.1007/s10648-019-09468-2
- Mueller, P. A., & Oppenheimer, D. M. (2014). The pen is mightier than the keyboard: Advantages of longhand over
  laptop note taking. *Psychological Science, 25*(6), 1159–1168. https://doi.org/10.1177/0956797614524581

### Escalate to a video or a game, only when needed
"Don't use a sword for what can be done with a needle." Hints and smaller steps come first. Only when a student is
still stuck at the top of the hint ladder would ThinkFirst generate a short explainer video for that concept from the
teacher's material, and then a learning game. The final step still belongs to the student.

The evidence is promising but mixed, so this will be measured:
- Across studies, digital games improved learning compared with non-game instruction (Clark, Tanner-Smith &
  Killingsworth, 2016).
- Serious games improved learning and retention, but were not more motivating than conventional instruction
  (Wouters et al., 2013).
- Video only helps when it keeps extra cognitive load low, such as narration with visuals and no decoration
  (Mayer & Moreno, 2003; see RESEARCH.md).

References:
- Clark, D. B., Tanner-Smith, E. E., & Killingsworth, S. S. (2016). Digital games, design, and learning: A systematic
  review and meta-analysis. *Review of Educational Research, 86*(1), 79–122. https://pmc.ncbi.nlm.nih.gov/articles/PMC4748544/
- Wouters, P., van Nimwegen, C., van Oostendorp, H., & van der Spek, E. D. (2013). A meta-analysis of the cognitive and
  motivational effects of serious games. *Journal of Educational Psychology, 105*(2), 249–265.
  https://research-portal.uu.nl/en/publications/a-meta-analysis-of-the-cognitive-and-motivational-effects-of-seri/

### After the hackathon
Embedding retrieval, OCR for scanned PDFs, Google Classroom/LTI, emailed parent reports, multilingual tutoring,
a classroom study comparing independence and exam outcomes against unrestricted AI help, and a privacy review for
minors (COPPA/FERPA).
