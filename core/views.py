import io
import json

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from agents import orchestrator as orch
from agents.llm import LLMError

from agents.accommodations import NEEDS

from .forms import AccessibilityForm, LearningSupportForm, ClassroomForm, HomeworkForm, MaterialForm, SignupForm
from .models import Assignment, ChatMessage, Classroom, ConceptProgress, Material, Profile, StudySession, Submission


# ---------- helpers ----------
def role(user):
    return user.profile.role


def require_role(user, *roles):
    if role(user) not in roles:
        raise PermissionDenied


def can_view_student(user, student):
    r = role(user)
    if user == student:
        return True
    if r == Profile.PARENT:
        return user.profile.children.filter(id=student.id).exists()
    if r == Profile.TEACHER:
        return Classroom.objects.filter(teacher=user, students=student).exists()
    return False


def extract_text(upload):
    data = upload.read()
    upload.seek(0)
    if upload.name.lower().endswith(".pdf"):
        from pypdf import PdfReader

        return "\n\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(data)).pages)
    return data.decode("utf-8", errors="ignore")


def student_can_do(user, a):
    if a.is_practice:
        return a.created_by_id == user.id
    return a.status == Assignment.PUBLISHED and a.classroom.students.filter(id=user.id).exists()


# ---------- public ----------
def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "core/home.html")


def signup(request):
    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        p = Profile.objects.create(user=user, role=form.cleaned_data["role"],
                                   grade_level=form.cleaned_data.get("grade_level", ""))
        if p.role == Profile.PARENT:
            p.children.add(User.objects.get(username=form.cleaned_data["child_username"].strip()))
        code = (form.cleaned_data.get("class_code") or "").strip().upper()
        if p.role == Profile.STUDENT and code:
            Classroom.objects.get(join_code=code).students.add(user)
        login(request, user)
        return redirect("dashboard")
    return render(request, "core/signup.html", {"form": form})


@login_required
def accessibility(request):
    form = AccessibilityForm(request.POST or None, instance=request.user.profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Accessibility settings saved.")
        return redirect("dashboard")
    return render(request, "core/form_page.html", {"form": form, "title": "Accessibility", "button": "Save"})


@login_required
def dashboard(request):
    u = request.user
    if not hasattr(u, "profile"):
        Profile.objects.create(user=u, role=Profile.TEACHER if u.is_staff else Profile.STUDENT)
    return {Profile.STUDENT: student_dashboard, Profile.TEACHER: teacher_dashboard,
            Profile.PARENT: parent_dashboard}[role(u)](request)


# =====================================================================
# Teacher
# =====================================================================
def teacher_dashboard(request):
    u = request.user
    homework = (Assignment.objects.filter(created_by=u, classroom__isnull=False).select_related("classroom", "material")
                .annotate(done=Count("submissions", filter=Q(submissions__status=Submission.SUBMITTED)),
                          size=Count("classroom__students", distinct=True)))
    return render(request, "core/teacher/dashboard.html", {
        "classes": Classroom.objects.filter(teacher=u).annotate(n=Count("students")),
        "published": [h for h in homework if h.status == Assignment.PUBLISHED],
        "drafts": [h for h in homework if h.status == Assignment.DRAFT],
        "materials": Material.objects.filter(owner=u).order_by("-created_at"),
    })


@login_required
def class_new(request):
    require_role(request.user, Profile.TEACHER)
    form = ClassroomForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        c = form.save(commit=False)
        c.teacher = request.user
        c.save()
        messages.success(request, f"Class created. Students join with code {c.join_code}.")
        return redirect("class_detail", pk=c.id)
    return render(request, "core/form_page.html", {"form": form, "title": "New class", "button": "Create class"})


@login_required
def class_detail(request, pk):
    c = get_object_or_404(Classroom, pk=pk, teacher=request.user)
    if request.method == "POST":
        if "add" in request.POST:
            name = request.POST.get("username", "").strip()
            st = User.objects.filter(username=name, profile__role=Profile.STUDENT).first()
            if st:
                c.students.add(st)
                messages.success(request, f"Added {st.first_name or st.username}.")
            else:
                messages.error(request, f"No student with username '{name}'.")
        elif "remove" in request.POST:
            c.students.remove(request.POST["remove"])
        return redirect("class_detail", pk=pk)
    students = list(c.students.order_by("first_name"))
    homework = list(c.assignments.filter(status=Assignment.PUBLISHED).select_related("material"))
    subs = {(s.assignment_id, s.student_id): s for s in
            Submission.objects.filter(assignment__in=homework).select_related("evaluation")}
    flagged = set(ChatMessage.objects.filter(session__assignment__in=homework, role="student",
                                             meta__has_key="answer_dump")
                  .values_list("session__assignment_id", "session__student_id"))
    for sub in subs.values():
        sub.check_in = (sub.assignment_id, sub.student_id) in flagged
    grid = [(st, [subs.get((h.id, st.id)) for h in homework]) for st in students]
    # Class-wide concept mastery per material
    materials = list({h.material_id: h.material for h in homework}.values())
    concept_rows = []
    for m in materials:
        for concept in m.concept_names:
            vals = list(ConceptProgress.objects.filter(material=m, concept=concept, student__in=students)
                        .values_list("mastery", flat=True))
            learned = sum(1 for v in vals if v >= ConceptProgress.LEARNED)
            concept_rows.append((m, concept, round(100 * sum(vals) / len(vals)) if vals else None, learned, len(students)))
    return render(request, "core/teacher/class_detail.html", {
        "c": c, "students": students, "homework": homework, "grid": grid, "concept_rows": concept_rows,
        "drafts": c.assignments.filter(status=Assignment.DRAFT)})


@login_required
def material_new(request):
    require_role(request.user, Profile.STUDENT, Profile.TEACHER)
    form = MaterialForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        m = form.save(commit=False)
        m.owner = request.user
        text = (form.cleaned_data.get("pasted_text") or "").strip()
        if m.file:
            try:
                text = (extract_text(m.file) + "\n\n" + text).strip()
            except Exception:
                form.add_error("file", "Could not read that file. Try a text-based PDF, .txt or .md.")
        if not form.errors and len(text) < 50:
            form.add_error(None, "The material has too little readable text (scanned PDFs are not supported yet).")
        if form.errors:
            return render(request, "core/material_form.html", {"form": form})
        m.text = text
        m.save()
        try:
            orch.analyze_material(m)
            messages.success(request, f"Uploaded '{m.title}'. The AI found {len(m.concepts)} syllabus concepts.")
        except LLMError as e:
            messages.warning(request, f"Uploaded, but syllabus extraction failed: {e}")
        if role(request.user) == Profile.STUDENT:
            return redirect("study_material", material_id=m.id)
        return redirect(f"/homework/new/?material={m.id}")
    return render(request, "core/material_form.html", {"form": form})


@login_required
def homework_new(request):
    require_role(request.user, Profile.TEACHER)
    if not Classroom.objects.filter(teacher=request.user).exists():
        messages.info(request, "Create a class first.")
        return redirect("class_new")
    initial = {k: request.GET[k] for k in ("material", "classroom") if k in request.GET}
    form = HomeworkForm(request.POST or None, teacher=request.user, initial=initial)
    if request.method == "POST" and form.is_valid():
        a = form.save(commit=False)
        a.created_by = request.user
        a.save()
        try:
            orch.generate_homework(a)
        except LLMError as e:
            messages.error(request, str(e))
        return redirect("homework_edit", pk=a.id)
    return render(request, "core/teacher/homework_form.html", {"form": form})


@login_required
def homework_edit(request, pk):
    a = get_object_or_404(Assignment, pk=pk, created_by=request.user, classroom__isnull=False)
    if request.method == "POST":
        action = request.POST.get("action")
        if action == "regenerate":
            try:
                orch.generate_homework(a)
                messages.success(request, "Generated a fresh set of questions.")
            except LLMError as e:
                messages.error(request, str(e))
            return redirect("homework_edit", pk=pk)
        if a.is_guided:
            chosen = [c for c in a.material.concept_names if request.POST.get(f"c::{c}")]
            chosen += [c.strip() for c in request.POST.get("custom", "").split("\n") if c.strip()]
            a.target_concepts = list(dict.fromkeys(chosen))
        qs = []
        for i, q in enumerate(a.questions):
            if request.POST.get(f"del{i}"):
                continue
            q = dict(q, question=request.POST.get(f"question{i}", q["question"]).strip(),
                     answer_key=request.POST.get(f"key{i}", q.get("answer_key", "")).strip())
            qs.append(q)
        a.questions = qs
        a.save()
        if action == "publish":
            if (a.is_guided and not a.target_concepts) or (not a.is_guided and not qs):
                messages.error(request, "Add at least one concept." if a.is_guided else "Add at least one question.")
                return redirect("homework_edit", pk=pk)
            orch.publish(a)
            messages.success(request, f"Assigned to {a.classroom.name} ({a.classroom.students.count()} students).")
            return redirect("homework_detail", pk=pk)
        messages.success(request, "Saved.")
        return redirect("homework_edit", pk=pk)
    extra = [c for c in a.target_concepts if c not in a.material.concept_names]
    return render(request, "core/teacher/homework_edit.html", {"a": a, "extra_concepts": "\n".join(extra)})


@login_required
def homework_detail(request, pk):
    a = get_object_or_404(Assignment, pk=pk, created_by=request.user, classroom__isnull=False)
    rows = []
    for st in a.classroom.students.order_by("first_name"):
        sub = Submission.objects.filter(assignment=a, student=st).select_related("evaluation").first()
        _, stats = orch.learning_stats(st, a)
        if a.is_guided:
            live = orch.merged_concept_status(st, a)
            stats["understood"] = sum(1 for c in a.target_concepts if live.get(c) == "understood")
        rows.append((st, sub, stats))
    concept_avg = {}
    for sub in a.submissions.filter(status=Submission.SUBMITTED).select_related("evaluation"):
        ev = getattr(sub, "evaluation", None)
        for c, v in (ev.concept_scores.items() if ev else []):
            concept_avg.setdefault(c, []).append(v)
    concept_avg = {c: round(100 * sum(v) / len(v)) for c, v in concept_avg.items()}
    return render(request, "core/teacher/homework_detail.html", {"a": a, "rows": rows, "concept_avg": concept_avg})


# =====================================================================
# Student
# =====================================================================
def student_dashboard(request):
    u = request.user
    ov = orch.student_overview(u)
    return render(request, "core/student/dashboard.html", {
        "ov": ov, "persona": orch.get_persona(u), "classes": u.classrooms.all(),
        "started": set(StudySession.objects.filter(student=u, assignment__isnull=False).values_list("assignment_id", flat=True)),
        "materials": Material.objects.filter(owner=u).order_by("-created_at"),
        "practice": Submission.objects.filter(student=u, assignment__classroom__isnull=True).select_related("assignment"),
    })


@login_required
@require_POST
def join_class(request):
    require_role(request.user, Profile.STUDENT)
    c = Classroom.objects.filter(join_code=request.POST.get("code", "").strip().upper()).first()
    if c:
        c.students.add(request.user)
        messages.success(request, f"You joined {c.name}.")
    else:
        messages.error(request, "No class with that code.")
    return redirect("dashboard")


@login_required
def learn_for_homework(request, assignment_id):
    require_role(request.user, Profile.STUDENT)
    a = get_object_or_404(Assignment, pk=assignment_id)
    if not student_can_do(request.user, a):
        raise PermissionDenied
    s = StudySession.objects.filter(student=request.user, assignment=a).first()
    if not s or request.GET.get("new"):
        s = StudySession.objects.create(student=request.user, material=a.material, assignment=a)
    return redirect("session", pk=s.id)


@login_required
def study_material(request, material_id):
    require_role(request.user, Profile.STUDENT)
    m = get_object_or_404(Material, pk=material_id, owner=request.user)
    s = StudySession.objects.create(student=request.user, material=m)
    return redirect("session", pk=s.id)


@login_required
def session(request, pk):
    s = get_object_or_404(StudySession, pk=pk)
    if not can_view_student(request.user, s.student):
        raise PermissionDenied
    if s.student_id == request.user.id and not s.messages.exists():
        try:
            orch.teach_turn(s, "Hi! I'm ready to start learning this material.")
        except LLMError as e:
            messages.error(request, str(e))
    a = s.assignment
    guided = bool(a and a.is_guided and not a.is_practice)
    submitted = guided and Submission.objects.filter(assignment=a, student=s.student, status=Submission.SUBMITTED).exists()
    return render(request, "core/student/session_learn.html", {
        "s": s, "readonly": s.student_id != request.user.id, "guided": guided, "submitted": submitted})


@login_required
@require_POST
def session_chat(request, pk):
    s = get_object_or_404(StudySession, pk=pk, student=request.user)
    payload = json.loads(request.body or "{}")
    text = payload.get("message", "").strip()
    try:
        pasted = max(0, min(20000, int(payload.get("pasted_chars", 0) or 0)))
    except (TypeError, ValueError):
        pasted = 0
    if not text:
        return JsonResponse({"error": "Empty message"}, status=400)
    try:
        msg, signal = orch.teach_turn(s, text[:4000], pasted_chars=pasted)
    except LLMError as e:
        return JsonResponse({"error": str(e)}, status=502)
    return JsonResponse({"reply": msg.content, "signal": signal, "hint_level": s.hint_level,
                         "concept_status": s.concept_status})


@login_required
@require_POST
def finish_guided(request, pk):
    """Student finishes guided concept homework: evaluate the conversation and write reports."""
    s = get_object_or_404(StudySession, pk=pk, student=request.user, assignment__kind=Assignment.CONCEPTS)
    a = s.assignment
    sub, _ = Submission.objects.get_or_create(assignment=a, student=request.user)
    if sub.status != Submission.SUBMITTED:
        try:
            orch.submit_homework(sub)
        except LLMError as e:
            messages.error(request, str(e))
            return redirect("session", pk=pk)
    return redirect("submission", pk=sub.id)


@login_required
@require_POST
def practice_from_session(request, pk):
    """Self-study: build an adaptive practice quiz from what the student explored."""
    s = get_object_or_404(StudySession, pk=pk, student=request.user, assignment__isnull=True)
    if s.student_turns < 2:
        messages.warning(request, "Talk with the tutor a little first: the practice quiz is built from what you explore.")
        return redirect("session", pk=pk)
    a = Assignment.objects.create(created_by=request.user, material=s.material, title=f"Practice: {s.material.title}",
                                  exam_mode=request.POST.get("mode", Assignment.WRITTEN), num_questions=4,
                                  kind=Assignment.TEST,
                                  status=Assignment.PUBLISHED)
    s.assignment = a
    s.save()
    try:
        orch.generate_homework(a, persona=orch.get_persona(request.user), transcript_text=orch.transcript([s]))
    except LLMError as e:
        messages.error(request, str(e))
        return redirect("session", pk=pk)
    return redirect("homework_do", assignment_id=a.id)


@login_required
def homework_do(request, assignment_id):
    require_role(request.user, Profile.STUDENT)
    a = get_object_or_404(Assignment, pk=assignment_id)
    if not student_can_do(request.user, a):
        raise PermissionDenied
    if a.is_guided and not a.is_practice:
        return redirect("learn_for_homework", assignment_id=a.id)
    sub, _ = Submission.objects.get_or_create(assignment=a, student=request.user)
    if sub.status == Submission.SUBMITTED:
        return redirect("submission", pk=sub.id)
    if request.method == "POST":
        answers = [{"answer": request.POST.get(f"q{i}", "").strip()[:4000],
                    "mode": request.POST.get(f"mode{i}", a.exam_mode)} for i in range(len(a.questions))]
        if a.proctored:
            sub.integrity = parse_integrity(request.POST.get("integrity", ""), request.user.profile.proctor_exempt)
        try:
            orch.submit_homework(sub, answers)
        except LLMError as e:
            sub.status = Submission.IN_PROGRESS
            sub.save()
            messages.error(request, str(e))
            return redirect("homework_do", assignment_id=a.id)
        return redirect("submission", pk=sub.id)
    _, stats = orch.learning_stats(request.user, a)
    return render(request, "core/student/homework_do.html", {
        "a": a, "stats": stats, "exempt": request.user.profile.proctor_exempt})


def parse_integrity(raw, exempt):
    """The browser sends only a summary it computed on-device. Keep a small, validated subset; never any media."""
    if exempt:
        return {"exempt": True}
    try:
        d = json.loads(raw or "{}")
    except ValueError:
        d = {}
    flags = []
    for f in (d.get("flags") or [])[:20]:
        if isinstance(f, dict):
            flags.append({"t": int(max(0, min(36000, float(f.get("t", 0) or 0)))), "reason": str(f.get("reason", ""))[:60]})
    pct = d.get("hands_visible_pct")
    return {
        "consent": bool(d.get("consent")),
        "detector": str(d.get("detector", ""))[:20],  # "on-device" or "unavailable"
        "hands_visible_pct": None if pct is None else round(max(0.0, min(100.0, float(pct))), 1),
        "seconds": int(max(0, min(36000, float(d.get("seconds", 0) or 0)))),
        "flags": flags,
    }


# =====================================================================
# Shared: submission review and student profile
# =====================================================================
@login_required
def submission(request, pk):
    sub = get_object_or_404(Submission.objects.select_related("assignment__material", "student"), pk=pk)
    if not can_view_student(request.user, sub.student):
        raise PermissionDenied
    ev = getattr(sub, "evaluation", None)
    per = ev.per_question if ev else []
    qa = [(q, sub.answers[i] if i < len(sub.answers) else {}, per[i] if i < len(per) else {})
          for i, q in enumerate(sub.assignment.questions)]
    sessions, stats = orch.learning_stats(sub.student, sub.assignment)
    return render(request, "core/submission.html", {
        "sub": sub, "a": sub.assignment, "ev": ev, "qa": qa, "sessions": sessions, "stats": stats,
        "viewer_role": role(request.user), "persona": orch.get_persona(sub.student),
        "agent_runs": sub.agent_runs.all() if role(request.user) == Profile.TEACHER else [],
        "dump_flags": [m for se in sessions for m in se.messages.all() if m.meta.get("answer_dump")]
        if role(request.user) == Profile.TEACHER else [],
    })


@login_required
def student_detail(request, user_id):
    student = get_object_or_404(User, pk=user_id, profile__role=Profile.STUDENT)
    if not can_view_student(request.user, student):
        raise PermissionDenied
    return render(request, "core/student_detail.html", {
        "student": student, "ov": orch.student_overview(student), "persona": orch.get_persona(student),
        "viewer_role": role(request.user),
        "support_labels": [NEEDS[n]["label"] for n in student.profile.learning_needs if n in NEEDS]})


@login_required
def student_support(request, user_id):
    """Teacher or parent records learning needs; the agents then adapt (see agents/accommodations.py, RESEARCH.md)."""
    student = get_object_or_404(User, pk=user_id, profile__role=Profile.STUDENT)
    if role(request.user) not in (Profile.TEACHER, Profile.PARENT) or not can_view_student(request.user, student):
        raise PermissionDenied
    form = LearningSupportForm(request.POST or None, instance=student.profile)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Learning support saved. The tutor, quizzes and grading will adapt.")
        return redirect("student_detail", user_id=student.id)
    return render(request, "core/form_page.html", {
        "form": form, "button": "Save",
        "title": f"Learning support for {student.first_name or student.username}"})


# =====================================================================
# Parent
# =====================================================================
def parent_dashboard(request):
    kids = []
    for child in request.user.profile.children.all():
        kids.append({"child": child, "ov": orch.student_overview(child), "persona": orch.get_persona(child),
                     "reports": Submission.objects.filter(student=child, status=Submission.SUBMITTED)
                     .select_related("assignment", "report", "evaluation").order_by("-submitted_at")[:5]})
    return render(request, "core/parent/dashboard.html", {"kids": kids, "viewer_role": Profile.PARENT})
