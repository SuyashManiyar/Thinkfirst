import secrets

from django.conf import settings
from django.db import models
from django.utils import timezone

User = settings.AUTH_USER_MODEL


def make_join_code():
    return secrets.token_hex(3).upper()


class Profile(models.Model):
    """Role and accessibility preferences for every account."""

    STUDENT, TEACHER, PARENT = "student", "teacher", "parent"
    ROLES = [(STUDENT, "Student"), (TEACHER, "Teacher"), (PARENT, "Parent")]

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    role = models.CharField(max_length=10, choices=ROLES, default=STUDENT)
    grade_level = models.CharField(max_length=40, blank=True)
    children = models.ManyToManyField(User, blank=True, related_name="parents")  # parent -> students
    large_text = models.BooleanField(default=False)
    dyslexia_font = models.BooleanField(default=False)
    read_aloud = models.BooleanField(default=False)
    high_contrast = models.BooleanField(default=False)
    # Set by a teacher or parent (never inferred by the AI). Keys from agents/accommodations.py NEEDS.
    learning_needs = models.JSONField(default=list, blank=True)
    support_notes = models.TextField(blank=True, default="")
    # Teacher/parent-set: skip the webcam hands-visible check (e.g. signs, uses an assistive device).
    proctor_exempt = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.user.username} ({self.role})"


class Classroom(models.Model):
    teacher = models.ForeignKey(User, on_delete=models.CASCADE, related_name="classrooms_taught")
    name = models.CharField(max_length=120)
    subject = models.CharField(max_length=80, blank=True)
    join_code = models.CharField(max_length=8, unique=True, default=make_join_code)
    students = models.ManyToManyField(User, blank=True, related_name="classrooms")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class StudentPersona(models.Model):
    """Long-lived learner model, updated by the Profiler agent after each homework."""

    student = models.OneToOneField(User, on_delete=models.CASCADE, related_name="persona")
    summary = models.TextField(blank=True, default="New learner. No history yet.")
    learning_preferences = models.JSONField(default=list, blank=True)
    strengths = models.JSONField(default=list, blank=True)
    misconceptions = models.JSONField(default=list, blank=True)
    independence = models.FloatField(default=0.5)  # 0 = needs heavy hints, 1 = solves alone
    # Profiler notes on observed patterns for a teacher/parent to review. Never a diagnosis; never turns on supports.
    support_observations = models.JSONField(default=list, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def as_context(self):
        mastery = {c.concept: round(c.mastery, 2) for c in self.student.concept_progress.all()[:30]}
        return {"summary": self.summary, "learning_preferences": self.learning_preferences,
                "strengths": self.strengths, "misconceptions": self.misconceptions,
                "concept_mastery": mastery, "independence": self.independence,
                "support_observations": self.support_observations}


class Material(models.Model):
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="materials")
    title = models.CharField(max_length=200)
    file = models.FileField(upload_to="materials/", blank=True)
    text = models.TextField(help_text="Extracted plain text used by the agents.")
    summary = models.TextField(blank=True)
    concepts = models.JSONField(default=list, blank=True)  # syllabus: [{"name", "description"}]
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.title

    @property
    def concept_names(self):
        return [c["name"] for c in self.concepts]


class Assignment(models.Model):
    """Homework. Teacher homework belongs to a classroom; self-study practice has no classroom."""

    WRITTEN, ORAL = "written", "oral"
    EXAM_MODES = [(WRITTEN, "Written"), (ORAL, "Oral")]
    DRAFT, PUBLISHED = "draft", "published"
    CONCEPTS, TEST = "concepts", "test"
    KINDS = [(CONCEPTS, "Guided concepts: the student learns a list of concepts with the AI tutor"),
             (TEST, "Test sheet: a fixed set of questions the student answers")]

    created_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="assignments_created")
    classroom = models.ForeignKey(Classroom, null=True, blank=True, on_delete=models.CASCADE, related_name="assignments")
    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="assignments")
    title = models.CharField(max_length=200)
    instructions = models.TextField(blank=True)
    kind = models.CharField(max_length=10, choices=KINDS, default=CONCEPTS)
    target_concepts = models.JSONField(default=list, blank=True)  # concept names for guided homework
    exam_mode = models.CharField(max_length=10, choices=EXAM_MODES, default=WRITTEN)
    num_questions = models.PositiveSmallIntegerField(default=5)
    # Oral final with a webcam hands-visible check run on the student's device (nothing recorded or uploaded).
    proctored = models.BooleanField(default=False)
    questions = models.JSONField(default=list, blank=True)  # [{question,type,options,answer_key,rubric,concept}]
    status = models.CharField(max_length=10, default=DRAFT, choices=[(DRAFT, "Draft"), (PUBLISHED, "Assigned")])
    due_at = models.DateTimeField(null=True, blank=True)
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_at", "-created_at"]

    def __str__(self):
        return self.title

    @property
    def is_practice(self):
        return self.classroom_id is None

    @property
    def is_guided(self):
        return self.kind == self.CONCEPTS

    @property
    def overdue(self):
        return bool(self.due_at and timezone.now() > self.due_at)


class StudySession(models.Model):
    """A learning conversation with the Teacher agent, optionally tied to a homework."""

    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="study_sessions")
    material = models.ForeignKey(Material, on_delete=models.CASCADE)
    assignment = models.ForeignKey(Assignment, null=True, blank=True, on_delete=models.SET_NULL, related_name="study_sessions")
    hint_level = models.PositiveSmallIntegerField(default=0)
    peak_hint_level = models.PositiveSmallIntegerField(default=0)
    concept_status = models.JSONField(default=dict, blank=True)  # concept -> "exploring" | "understood"
    memory = models.TextField(blank=True)  # rolling summary of older turns
    summarized_count = models.PositiveIntegerField(default=0)  # how many messages the summary covers
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    @property
    def minutes(self):
        return max(1, round((self.updated_at - self.created_at).total_seconds() / 60))

    @property
    def student_turns(self):
        return self.messages.filter(role="student").count()


class ChatMessage(models.Model):
    session = models.ForeignKey(StudySession, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10)  # "student" | "tutor"
    content = models.TextField()
    meta = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Submission(models.Model):
    """One student's homework attempt."""

    IN_PROGRESS, SUBMITTED = "in_progress", "submitted"
    assignment = models.ForeignKey(Assignment, on_delete=models.CASCADE, related_name="submissions")
    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="submissions")
    answers = models.JSONField(default=list, blank=True)  # [{"answer", "mode"}]
    status = models.CharField(max_length=12, default=IN_PROGRESS)
    # Proctored oral finals only: a summary signal computed on the student's device. No video is stored or sent.
    integrity = models.JSONField(default=dict, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("assignment", "student")]

    @property
    def late(self):
        return bool(self.submitted_at and self.assignment.due_at and self.submitted_at > self.assignment.due_at)


class Evaluation(models.Model):
    submission = models.OneToOneField(Submission, on_delete=models.CASCADE, related_name="evaluation")
    score = models.FloatField(default=0)  # 0..100
    understanding = models.FloatField(default=0)  # 0..5
    reasoning = models.FloatField(default=0)
    problem_solving = models.FloatField(default=0)
    independence = models.FloatField(default=0)
    per_question = models.JSONField(default=list)
    concept_scores = models.JSONField(default=dict)  # concept -> 0..1 for this homework
    strengths = models.JSONField(default=list)
    gaps = models.JSONField(default=list)
    summary = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Report(models.Model):
    submission = models.OneToOneField(Submission, on_delete=models.CASCADE, related_name="report")
    parent_report = models.TextField()
    teacher_report = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)


class ConceptProgress(models.Model):
    """Per-student mastery of each syllabus concept, updated from homework results."""

    student = models.ForeignKey(User, on_delete=models.CASCADE, related_name="concept_progress")
    material = models.ForeignKey(Material, on_delete=models.CASCADE, related_name="concept_progress")
    concept = models.CharField(max_length=160)
    mastery = models.FloatField(default=0)  # 0..1
    attempts = models.PositiveIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("student", "material", "concept")]
        ordering = ["material_id", "concept"]

    LEARNED = 0.7

    @property
    def state(self):
        return "learned" if self.mastery >= self.LEARNED else "in progress"


class AgentRun(models.Model):
    """Audit trail: every agent call is recorded so teachers can see what the AI did."""

    session = models.ForeignKey(StudySession, null=True, blank=True, on_delete=models.CASCADE, related_name="agent_runs")
    submission = models.ForeignKey(Submission, null=True, blank=True, on_delete=models.CASCADE, related_name="agent_runs")
    agent = models.CharField(max_length=40)
    input_summary = models.TextField(blank=True)
    output = models.TextField(blank=True)
    mocked = models.BooleanField(default=False)
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
