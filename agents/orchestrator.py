"""Workflows that connect the agents.

Material upload  -> SyllabusExtractor (concepts)
Teacher homework -> HomeworkGenerator (draft) -> teacher reviews -> assigned to a class with a deadline
Student          -> optional learning sessions (Teacher agent) -> homework submission
Submission       -> Evaluator -> concept progress -> ReportGenerator (parent + teacher) -> Profiler (persona)
"""
from django.db import transaction
from django.utils import timezone

from core.models import (Assignment, ChatMessage, ConceptProgress, Evaluation, Material, Report, StudentPersona,
                         StudySession, Submission)

from django.conf import settings

from .accommodations import scrub_labels
from .integrity import answer_dump_signals
from .team import Evaluator, HomeworkGenerator, Profiler, ReportGenerator, Summarizer, SyllabusExtractor, Teacher, explained_in_own_words


def get_persona(student):
    persona, _ = StudentPersona.objects.get_or_create(student=student)
    return persona


def transcript(sessions, recent=30):
    """Compact transcript: each session's rolling summary plus its most recent turns verbatim."""
    out = []
    for i, s in enumerate(sessions, 1):
        out.append(f"--- Learning session {i} ({s.created_at:%b %d %H:%M}) ---")
        msgs = list(s.messages.all())
        if s.memory and len(msgs) > recent:
            out.append(f"[Summary of earlier turns]: {s.memory}")
            msgs = msgs[-recent:]
        out += [f"{m.role.upper()}: {m.content}" for m in msgs]
    return "\n".join(out)


def compact_memory(session):
    """Fold messages that fell out of the recent window into the rolling summary (runs every few turns)."""
    msgs = list(session.messages.all())
    window = settings.CHAT_WINDOW
    if len(msgs) - session.summarized_count <= window + 4:  # batch summaries to save calls
        return
    upto = len(msgs) - window
    session.memory = Summarizer(session).run(previous_summary=session.memory,
                                             messages=msgs[session.summarized_count:upto],
                                             concept_status=session.concept_status)
    session.summarized_count = upto
    session.save(update_fields=["memory", "summarized_count"])


def analyze_material(material: Material):
    data = SyllabusExtractor().run(material=material)
    material.summary = data.get("summary", "")
    material.concepts = [c for c in data.get("concepts", []) if c.get("name")][:12]
    material.save()
    return material


def generate_homework(assignment: Assignment, persona=None, transcript_text=""):
    if assignment.is_guided and not assignment.is_practice:
        if not assignment.target_concepts:
            assignment.target_concepts = assignment.material.concept_names
            assignment.save()
        return assignment
    data = HomeworkGenerator().run(material=assignment.material, n=assignment.num_questions,
                                   exam_mode=assignment.exam_mode, instructions=assignment.instructions,
                                   persona=persona, transcript=transcript_text)
    qs = data.get("questions", data) if isinstance(data, dict) else data
    assignment.questions = [q for q in qs if isinstance(q, dict) and q.get("question")][: assignment.num_questions]
    assignment.save()
    return assignment


def publish(assignment: Assignment):
    assignment.status = Assignment.PUBLISHED
    assignment.published_at = timezone.now()
    assignment.save()


def teach_turn(session: StudySession, student_message: str, pasted_chars: int = 0):
    compact_memory(session)
    history = list(session.messages.all())[session.summarized_count:]
    last_tutor = next((m.content for m in reversed(history) if m.role == "tutor"), "")
    earlier = list(session.messages.filter(role="student").values_list("content", flat=True))
    dump = answer_dump_signals(student_message, earlier, pasted_chars)
    student_msg = ChatMessage.objects.create(session=session, role="student", content=student_message,
                                             meta={"answer_dump": dump} if dump else {})
    try:
        raw = Teacher(session).run(material=session.material, persona=get_persona(session.student), history=history,
                                   memory=session.memory,
                                   student_message=student_message, hint_level=session.hint_level,
                                   assignment=session.assignment, concept_status=session.concept_status,
                                   answer_dump=dump)
    except Exception:
        student_msg.delete()  # no orphaned question in the transcript if the model call fails; the student can resend
        raise
    reply, signal, concept_updates = Teacher.split_signal(raw)
    reply = scrub_labels(reply) or "Let's keep going. What do you think the next step is?"  # never show a need label
    a = session.assignment
    if a and a.is_guided and concept_updates:
        by_lower = {c.lower(): c for c in a.target_concepts}
        status = dict(session.concept_status)
        for name, st in concept_updates.items():
            key = by_lower.get(name.lower())
            if not key or status.get(key) == "understood":  # never downgrade a concept already understood
                continue
            if st == "understood" and (dump or not explained_in_own_words(student_message, last_tutor)):
                st = "exploring"  # the student has to say it themselves; agreeing or asking is not enough
            status[key] = st
        session.concept_status = status
    if signal.startswith("stuck"):
        session.hint_level = min(3, session.hint_level + 1)
    elif signal.startswith("progressing") and session.hint_level > 0:
        session.hint_level -= 1
    session.peak_hint_level = max(session.peak_hint_level, session.hint_level)
    session.save()
    msg = ChatMessage.objects.create(session=session, role="tutor", content=reply,
                                     meta={"signal": signal, "hint_level": session.hint_level})
    return msg, signal


def learning_stats(student, assignment):
    sessions = list(StudySession.objects.filter(student=student, assignment=assignment).order_by("created_at"))
    return sessions, {
        "learning_sessions": len(sessions),
        "learning_minutes": sum(s.minutes for s in sessions if s.student_turns),
        "student_messages": sum(s.student_turns for s in sessions),
        "peak_hint_level": max([s.peak_hint_level for s in sessions] + [0]),
    }


def merged_concept_status(student, assignment):
    status = {}
    for s in StudySession.objects.filter(student=student, assignment=assignment):
        for c, st in s.concept_status.items():
            if status.get(c) != "understood":
                status[c] = st
    return status


def submit_homework(sub: Submission, answers=None):
    """Test sheet: answers is a list of {"answer", "mode"}. Guided concepts: answers is None.

    No LLM call runs inside a database transaction: SQLite allows one writer, so a transaction held open during
    several slow model calls locks every other request (e.g. "database is locked" on logout). The model calls run
    first, and only the short writes that must land together are wrapped in a transaction."""
    a = sub.assignment
    sub.answers = answers or []
    sub.status = Submission.SUBMITTED
    sub.submitted_at = timezone.now()
    sub.save()
    persona = get_persona(sub.student)
    sessions, stats = learning_stats(sub.student, a)
    tx = transcript(sessions)

    if a.is_guided and not a.is_practice:
        status = merged_concept_status(sub.student, a)
        ev = Evaluator(submission=sub).run(questions=[], answers=[], transcript=tx, learning_stats=stats,
                                           exam_mode="guided", target_concepts=a.target_concepts,
                                           concept_status=status)
        raw = ev.get("concept_scores") or {}
        by_lower = {str(k).lower(): v for k, v in raw.items()}
        concept_scores = {}
        for c in a.target_concepts:
            v = by_lower.get(c.lower())
            if v is None:  # fall back to the tutor's live status
                v = {"understood": 0.85, "exploring": 0.4}.get(status.get(c), 0.0)
            concept_scores[c] = round(min(1.0, max(0.0, float(v))), 2)
        per = []
        score = round(100 * sum(concept_scores.values()) / max(len(concept_scores), 1), 1)
        stats["concepts_understood_live"] = sum(1 for c in a.target_concepts if status.get(c) == "understood")
    else:
        ev = Evaluator(submission=sub).run(questions=a.questions, answers=sub.answers, transcript=tx,
                                           learning_stats=stats, exam_mode=a.exam_mode)
        per = (ev.get("per_question") or [])[: len(a.questions)]
        per += [{"score": 0, "feedback": ""}] * (len(a.questions) - len(per))
        score = round(100 * sum(float(p.get("score", 0)) for p in per) / max(len(a.questions), 1), 1)
        buckets = {}
        for q, p in zip(a.questions, per):
            buckets.setdefault(q.get("concept") or "General", []).append(float(p.get("score", 0)))
        concept_scores = {c: round(sum(v) / len(v), 2) for c, v in buckets.items()}

    with transaction.atomic():  # short: no model calls in here
        # Blend this homework's concept scores into long-term concept progress.
        for concept, s in concept_scores.items():
            cp, created = ConceptProgress.objects.get_or_create(student=sub.student, material=a.material,
                                                                concept=concept)
            cp.mastery = s if created or not cp.attempts else round(0.4 * cp.mastery + 0.6 * s, 2)
            cp.attempts += 1
            cp.save()

        per = [{**p, "feedback": scrub_labels(p.get("feedback", ""))} if isinstance(p, dict) else p for p in per]
        evaluation = Evaluation.objects.create(
            submission=sub, score=score, per_question=per, concept_scores=concept_scores,
            strengths=[scrub_labels(x) for x in ev.get("strengths", [])],
            gaps=[scrub_labels(x) for x in ev.get("gaps", [])], summary=scrub_labels(ev.get("summary", "")),
            **{k: float(ev.get(k, 0) or 0) for k in ["understanding", "reasoning", "problem_solving", "independence"]},
        )
    stats.update(score_percent=score, late=sub.late, homework_type=a.get_kind_display().split(":")[0],
                 mode=a.exam_mode if not a.is_guided else "guided conversation")
    rep = ReportGenerator(submission=sub).run(student=sub.student, assignment=a, evaluation=ev,
                                              concept_scores=concept_scores, persona=persona, stats=stats)
    Report.objects.create(submission=sub, parent_report=rep.get("parent_report", ""),
                          teacher_report=rep.get("teacher_report", ""))

    upd = Profiler(submission=sub).run(persona=persona, evaluation=ev, material=a.material, transcript=tx)
    for field in ["summary", "learning_preferences", "strengths", "misconceptions", "independence",
                  "support_observations"]:
        if field in upd:
            val = upd[field]
            if field in ("summary", "learning_preferences", "strengths", "misconceptions"):  # the student sees these
                val = [scrub_labels(v) for v in val] if isinstance(val, list) else scrub_labels(val)
            setattr(persona, field, val)
    persona.save()
    return evaluation


# ---------- progress views for teachers and parents ----------
def syllabus_progress(student, materials):
    """[(material, [(concept dict, ConceptProgress|None)], learned_count)]"""
    progress = {(p.material_id, p.concept): p for p in ConceptProgress.objects.filter(student=student)}
    out = []
    for m in materials:
        rows = [(c, progress.get((m.id, c["name"]))) for c in m.concepts]
        learned = sum(1 for _, p in rows if p and p.mastery >= ConceptProgress.LEARNED)
        out.append((m, rows, learned))
    return out


def student_overview(student):
    homework = Assignment.objects.filter(classroom__students=student, status=Assignment.PUBLISHED).select_related(
        "material", "classroom")
    subs = {s.assignment_id: s for s in Submission.objects.filter(student=student).select_related("evaluation")}
    done = [subs[a.id] for a in homework if a.id in subs and subs[a.id].status == Submission.SUBMITTED]
    materials = list({a.material_id: a.material for a in homework}.values())
    syllabus = syllabus_progress(student, materials)
    total_concepts = sum(len(m.concepts) for m in materials)
    learned = sum(n for _, _, n in syllabus)
    scores = [s.evaluation.score for s in done if hasattr(s, "evaluation")]
    return {
        "homework": [(a, subs.get(a.id)) for a in homework],
        "assigned": homework.count(), "completed": len(done),
        "on_time": sum(1 for s in done if not s.late),
        "avg_score": round(sum(scores) / len(scores)) if scores else None,
        "syllabus": syllabus, "concepts_total": total_concepts, "concepts_learned": learned,
        "concept_pct": round(100 * learned / total_concepts) if total_concepts else 0,
        "learning_minutes": sum(s.minutes for s in StudySession.objects.filter(student=student) if s.student_turns),
    }
