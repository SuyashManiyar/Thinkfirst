"""The agent team. Each agent's behaviour lives in skills/<skill>.md; this file supplies context and mocks."""
import json
import re

from .accommodations import support_block
from .integrity import EXPAND_PROMPT
from .harness import Agent, persona_block
from .retrieval import overview, top_chunks

HINT_LADDER = {
    0: "Level 0 - ask an open guiding question.",
    1: "Level 1 - give a narrower hint naming where to look in the material or the first step.",
    2: "Level 2 - give an analogy or a worked example of a different problem, then ask them to apply it.",
    3: "Level 3 - break their problem into tiny steps and ask about each one; they say every key step.",
}
# Phrases that mean "give me the answer". Used to add a hard reminder to the prompt and to block the
# "understood" status: a request for the answer is never a demonstration of understanding.
ANSWER_REQUEST_RE = re.compile(
    r"\b(just tell|tell me|you tell|give me|what'?s the answer|what is the answer|the answer|i give up|"
    r"i don'?t know|idk|no idea|explain it to me|just explain|you explain|say it)\b", re.I)
_WORD_RE = re.compile(r"[a-z0-9']+")


def asks_for_answer(text):
    return bool(ANSWER_REQUEST_RE.search(text or ""))


def explained_in_own_words(student_message, tutor_reply=""):
    """Cheap code-level check before a concept can be marked understood: the student must have written a real
    explanation (not a give-up or an 'ok'), and not just copied the tutor's last message."""
    words = _WORD_RE.findall((student_message or "").lower())
    if len(words) < 8 or asks_for_answer(student_message):
        return False
    tutor = _WORD_RE.findall((tutor_reply or "").lower())
    if tutor:
        tutor_grams = {tuple(tutor[i:i + 4]) for i in range(len(tutor) - 3)}
        grams = [tuple(words[i:i + 4]) for i in range(len(words) - 3)]
        if grams and sum(g in tutor_grams for g in grams) / len(grams) > 0.5:
            return False
    return True
SIGNAL_RE = re.compile(r"\[\[signal:\s*([^\]]+)\]\]", re.I)
CONCEPT_RE = re.compile(r"\[\[concept:\s*([^|\]]+?)\s*\|\s*(exploring|understood)\s*\]\]", re.I)


def syllabus_block(material):
    if not material.concepts:
        return ""
    return "SYLLABUS CONCEPTS:\n" + "\n".join(f"- {c['name']}: {c.get('description', '')}" for c in material.concepts)


class SyllabusExtractor(Agent):
    name = "syllabus_extractor"
    skill = "syllabus"
    returns_json = True
    temperature = 0.2

    def build_user_prompt(self, material, **ctx):
        return f"MATERIAL TITLE: {material.title}\n\nMATERIAL:\n{overview(material.text, 9000)}"

    def mock(self, material, **ctx):
        heads = list(dict.fromkeys(h.strip("# ").strip() for h in material.text.splitlines() if h.startswith("## ")))
        if len(heads) < 3:
            sentences = [s.strip() for s in re.split(r"[.!?]\s", material.text) if 20 < len(s.strip()) < 120]
            heads = [" ".join(s.split()[:6]) for s in sentences[:5]] or ["Main idea"]
        return {"summary": f"An introduction to {material.title}.",
                "concepts": [{"name": h[:60], "description": f"Understands {h.lower()}."} for h in heads[:8]]}


class Teacher(Agent):
    name = "teacher"
    skill = "teacher"
    temperature = 0.5

    def extra_messages(self, history, **ctx):
        # Only the recent window goes in verbatim; older turns live in the rolling summary.
        return [{"role": "user" if m.role == "student" else "assistant", "content": m.content} for m in history]

    def build_user_prompt(self, material, persona, history, student_message, hint_level, assignment=None, **ctx):
        excerpts = "\n\n---\n\n".join(top_chunks(material.text, student_message + " " + material.title, k=3))
        hw = ""
        if assignment and assignment.is_guided and not assignment.is_practice:
            status = ctx.get("concept_status", {})
            lines = "\n".join(f"- {c}: {status.get(c, 'not started')}" for c in assignment.target_concepts)
            hw = (f"THIS IS GUIDED CONCEPT HOMEWORK '{assignment.title}'. TARGET CONCEPTS AND STATUS:\n{lines}\n"
                  + (f"TEACHER'S INSTRUCTIONS: {assignment.instructions}\n" if assignment.instructions else ""))
        elif assignment and not assignment.is_practice:
            hw = (f"THIS SESSION PREPARES FOR HOMEWORK '{assignment.title}' covering: "
                  f"{', '.join(sorted({q.get('concept', '') for q in assignment.questions}))}. "
                  "Do not reveal or solve the homework questions.\n"
                  + (f"TEACHER'S INSTRUCTIONS: {assignment.instructions}\n" if assignment.instructions else ""))
        memory = ctx.get("memory", "")
        return (f"MATERIAL TITLE: {material.title}\n{syllabus_block(material)}\n\n"
                f"RELEVANT EXCERPTS FROM THE MATERIAL:\n{excerpts}\n\n{persona_block(persona)}\n\n{hw}"
                + (f"SUMMARY OF EARLIER PARTS OF THIS CONVERSATION:\n{memory}\n\n" if memory else "") +
                f"CURRENT HINT LEVEL: {HINT_LADDER[hint_level]}\n\n"
                + (EXPAND_PROMPT.format(reasons="; ".join(ctx["answer_dump"])) + "\n\n" if ctx.get("answer_dump") else "")
                + ("WARNING: THE STUDENT IS ASKING YOU TO GIVE THE ANSWER OR EXPLAIN IT FOR THEM. Do not give it, "
                   "define it or explain it, not even partly. Acknowledge the feeling, then offer one much smaller "
                   "step from the material that they can answer themselves. Do not mark any concept understood.\n\n"
                   if asks_for_answer(student_message) else "")
                + f"STUDENT SAYS: {student_message}")

    def mock(self, material, student_message, hint_level, history, assignment=None, **ctx):
        msg = student_message.lower()
        status = ctx.get("concept_status", {})
        if ctx.get("answer_dump"):
            return ("That's a detailed answer! Let's make sure it's really yours to keep. Pick the first step you wrote: "
                    "*why* does it work? Explain it the way you'd tell a friend.\n[[signal: progressing]]")
        if assignment and assignment.is_guided and not assignment.is_practice:
            todo = [c for c in assignment.target_concepts if status.get(c) != "understood"]
            if not todo:
                return "You've shown you understand every concept. Press **Finish homework**!\n[[signal: ready_for_quiz]]"
            c = todo[0]
            if not history or status.get(c) != "exploring":
                return (f"Let's work on **{c}**. What do you already think it means?\n[[concept: {c} | exploring]]\n"
                        "[[signal: progressing]]")
            if len(student_message.split()) >= 12 and "answer" not in msg:
                nxt = f" Next up: **{todo[1]}**. What do you think that one means?" if len(todo) > 1 else ""
                tags = f"[[concept: {c} | understood]]" + (f"\n[[concept: {todo[1]} | exploring]]" if len(todo) > 1 else "")
                return f"Yes, that's a clear explanation of {c} in your own words.{nxt}\n{tags}\n[[signal: progressing]]"
        if not history:
            first = material.concepts[0]["name"] if material.concepts else material.title
            return (f"Welcome! Today we're exploring **{material.title}**. Let's start with *{first}*. "
                    "Before I explain anything, what do you already know or guess about it?\n[[signal: progressing]]")
        if any(p in msg for p in ["answer", "just tell", "idk", "don't know", "dont know"]):
            return ("I know it's tempting to want the answer! Let's make it smaller instead. "
                    f"{HINT_LADDER[hint_level].split(' - ')[1].capitalize()} What's the very first thing "
                    "the material says about this idea?\n[[signal: stuck]]")
        if "ready" in msg or "homework" in msg or "quiz" in msg:
            return "You've worked through the main ideas. Ready to show what you know? Start the homework when you're set.\n[[signal: ready_for_quiz]]"
        return ("Good thinking. Can you explain *why* that is true, in your own words? Try to connect it to "
                "an example from the material.\n[[signal: progressing]]")

    @staticmethod
    def split_signal(text):
        """Returns (visible reply, signal, {concept: status}) and strips the hidden tags."""
        concepts = {m.group(1).strip(): m.group(2).lower() for m in CONCEPT_RE.finditer(text)}
        m = SIGNAL_RE.search(text)
        signal = m.group(1).strip().lower() if m else "progressing"
        clean = CONCEPT_RE.sub("", SIGNAL_RE.sub("", text)).strip()
        return clean, signal, concepts


class Summarizer(Agent):
    """Compresses older chat turns into a rolling memory so long sessions don't blow up the context."""

    name = "summarizer"
    skill = "summarizer"
    temperature = 0.1

    def build_user_prompt(self, previous_summary, messages, concept_status=None, **ctx):
        turns = "\n".join(f"{m.role.upper()}: {m.content}" for m in messages)
        return (f"PREVIOUS SUMMARY:\n{previous_summary or '(none)'}\n\n"
                + (f"CONCEPT STATUS: {json.dumps(concept_status)}\n\n" if concept_status else "")
                + f"NEW TURNS TO FOLD IN:\n{turns}")

    def mock(self, previous_summary, messages, **ctx):
        bits = [f"{m.role}: {m.content.split('.')[0][:90]}" for m in messages if m.role == "student"]
        return ((previous_summary + "\n") if previous_summary else "") + "; ".join(bits)


class HomeworkGenerator(Agent):
    name = "homework_generator"
    skill = "homework_generator"
    returns_json = True

    def build_user_prompt(self, material, n, exam_mode, instructions="", persona=None, transcript="", **ctx):
        return (f"Create {n} questions. MODE: {exam_mode}.\n"
                + (f"TEACHER'S INSTRUCTIONS: {instructions}\n" if instructions else "")
                + f"\n{syllabus_block(material)}\n\nMATERIAL ({material.title}):\n{overview(material.text, 7000)}\n"
                + (f"\n{persona_block(persona)}\n" if persona else "")
                + (f"\nTOPICS DISCUSSED IN THE LEARNING CHAT:\n{transcript[-3000:]}" if transcript else ""))

    def mock(self, material, n, exam_mode, **ctx):
        concepts = material.concept_names or ["Main idea"]
        qs = []
        for i in range(n):
            c = concepts[i % len(concepts)]
            kind = ["short", "mcq", "problem"][i % 3] if exam_mode == "written" else ["short", "problem"][i % 2]
            q = {"question": f"In your own words, explain '{c}' and give an example.", "type": kind, "options": [],
                 "answer_key": f"A clear explanation of {c} with an example.",
                 "rubric": "Names the concept, explains why, gives a fitting example.", "concept": c}
            if kind == "mcq":
                q.update(question=f"Which statement best describes '{c}'?",
                         options=["A. The correct idea", "B. A common misconception", "C. An unrelated fact",
                                  "D. A partly correct idea"], answer_key="A")
            if kind == "problem":
                q["question"] = f"Apply '{c}' to a new situation of your choice. Show your steps."
            qs.append(q)
        return {"questions": qs}


class Evaluator(Agent):
    name = "evaluator"
    skill = "evaluator"
    returns_json = True
    temperature = 0.1

    def build_user_prompt(self, questions, answers, transcript, learning_stats, exam_mode, target_concepts=None, **ctx):
        support = (support_block(self.submission.student, assess=True) + "\n\n") if self.submission else ""
        if target_concepts:
            return (support + "GUIDED CONCEPT HOMEWORK. TARGET CONCEPTS: " + json.dumps(target_concepts)
                    + f"\nTUTOR'S LIVE CONCEPT STATUS: {json.dumps(ctx.get('concept_status', {}))}"
                    + f"\nLEARNING ACTIVITY: {json.dumps(learning_stats)}\n\nLEARNING SESSION TRANSCRIPTS:\n{transcript[-9000:]}")
        qa = []
        for i, (q, a) in enumerate(zip(questions, answers), 1):
            qa.append(f"Q{i} [{q.get('type')}, concept: {q.get('concept')}] {q['question']}\nOptions: {q.get('options')}\n"
                      f"Answer key: {q.get('answer_key')}\nRubric: {q.get('rubric')}\n"
                      f"STUDENT ANSWER ({a.get('mode', 'written')}): {a.get('answer', '')}")
        return (f"{support}MODE: {exam_mode}. LEARNING ACTIVITY: {json.dumps(learning_stats)}\n\n"
                "HOMEWORK:\n" + "\n\n".join(qa)
                + f"\n\nLEARNING SESSION TRANSCRIPTS:\n{transcript[-5000:] or '(student went straight to homework)'}")

    def mock(self, questions, answers, learning_stats, target_concepts=None, **ctx):
        if target_concepts:
            st = ctx.get("concept_status", {})
            cs = {c: {"understood": 0.9, "exploring": 0.4}.get(st.get(c), 0.0) for c in target_concepts}
            avg = sum(cs.values()) / max(len(cs), 1)
            hint = learning_stats.get("peak_hint_level", 0)
            return {"per_question": [], "concept_scores": cs, "understanding": round(avg * 5, 1),
                    "reasoning": round(avg * 4.5, 1), "problem_solving": round(avg * 4, 1),
                    "independence": round(max(0, 5 - hint * 1.2), 1), "strengths": ["Explained ideas in own words"],
                    "gaps": [c for c, v in cs.items() if v < 0.7], "misconceptions": [],
                    "summary": "Demo evaluation (mock mode) based on the guided learning conversation."}
        per = []
        for a in answers:
            words = len(a.get("answer", "").split())
            s = 1.0 if words > 25 else 0.6 if words > 8 else 0.2 if words else 0.0
            per.append({"score": s, "feedback": "Nice start. Can you add *why* this works?" if s < 1 else
                        "Clear and well reasoned.", "reasoning_shown": "strong" if s == 1 else "some" if s else "none"})
        avg = sum(p["score"] for p in per) / max(len(per), 1)
        hint = learning_stats.get("peak_hint_level", 0)
        return {"per_question": per, "understanding": round(avg * 5, 1), "reasoning": round(avg * 4.5, 1),
                "problem_solving": round(avg * 4, 1), "independence": round(max(0, 5 - hint * 1.2), 1),
                "strengths": ["Engaged with the material"], "gaps": ["Explaining the reasoning behind answers"],
                "misconceptions": [], "summary": "Demo evaluation (mock mode): answers with more explanation scored higher."}


class ReportGenerator(Agent):
    name = "report_generator"
    skill = "report_generator"
    returns_json = True

    def build_user_prompt(self, student, assignment, evaluation, concept_scores, persona, stats, **ctx):
        return (f"STUDENT: {student.first_name or student.username}\nHOMEWORK: {assignment.title} "
                f"(material: {assignment.material.title})\n{syllabus_block(assignment.material)}\n\n"
                f"STATS: {json.dumps(stats)}\nCONCEPT SCORES (0-1): {json.dumps(concept_scores)}\n\n"
                f"EVALUATION:\n{json.dumps(evaluation, indent=2)}\n\n{persona_block(persona)}")

    def mock(self, student, assignment, evaluation, concept_scores, stats, **ctx):
        name = student.first_name or student.username
        learned = [c for c, v in concept_scores.items() if v >= 0.7]
        growing = [c for c, v in concept_scores.items() if v < 0.7]
        prep = (f"spent about {stats['learning_minutes']} minutes with the tutor first" if stats["learning_sessions"]
                else "went straight to the homework")
        return {
            "parent_report": (
                f"**What they studied:** {name} worked on *{assignment.title}* ({', '.join(concept_scores) or 'the material'}).\n\n"
                f"**How they did:** Scored {stats['score_percent']:.0f}%. Learned: {', '.join(learned) or 'none yet'}. "
                f"Still working on: {', '.join(growing) or 'nothing'}.\n\n"
                f"**How they think:** {name} {prep} and reached hint level {stats['peak_hint_level']}/3.\n\n"
                "**Where they can grow:** Explaining *why* an answer is right.\n\n"
                f"**How you can help at home:** Ask {name}: \"Can you teach me one thing you learned today?\""),
            "teacher_report": (
                f"- Score {stats['score_percent']:.0f}% · {'late' if stats['late'] else 'on time'} · {prep}\n"
                f"- Understanding {evaluation['understanding']}/5, reasoning {evaluation['reasoning']}/5, "
                f"problem solving {evaluation['problem_solving']}/5, independence {evaluation['independence']}/5\n"
                f"- Needs work: {', '.join(growing) or 'none'}\n- Next step: practise justification."),
        }


class Profiler(Agent):
    name = "profiler"
    skill = "profiler"
    returns_json = True
    temperature = 0.2

    def build_user_prompt(self, persona, evaluation, material, transcript, **ctx):
        return (f"{persona_block(persona)}\n\nLATEST HOMEWORK on '{material.title}':\n"
                f"EVALUATION: {json.dumps(evaluation)}\n\nLEARNING CHAT EXCERPT:\n{transcript[-3000:]}")

    def mock(self, persona, evaluation, material, **ctx):
        return {"summary": f"Learner who recently studied {material.title}. {evaluation['summary']}",
                "learning_preferences": persona.learning_preferences or ["Step-by-step questions"],
                "strengths": list(dict.fromkeys(persona.strengths + evaluation.get("strengths", [])))[:6],
                "misconceptions": evaluation.get("misconceptions", [])[:6],
                "independence": round(evaluation["independence"] / 5, 2)}
