from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Assignment, Classroom, Material, Profile

CONCEPTS = [
    ("What photosynthesis does", "Plants turn light energy into chemical energy stored in sugar."),
    ("Inputs and outputs", "CO2 and water go in; glucose and oxygen come out, using light."),
    ("Chloroplasts and chlorophyll", "Where it happens and why leaves look green."),
    ("Light reactions vs. Calvin cycle", "The two stages, where they happen, and how ATP/NADPH link them."),
    ("Where a plant's mass comes from", "Most dry mass comes from CO2 in the air, not from soil."),
    ("Limiting factors", "Light, CO2 and temperature; the scarcest one limits the rate."),
]

TEST = [
    {"question": "A friend says a tree gets heavier because it eats soil. Use what you know about photosynthesis to explain where most of a tree's mass really comes from.",
     "type": "short", "options": [], "concept": "Where a plant's mass comes from",
     "answer_key": "From carbon dioxide in the air, fixed into sugar in the Calvin cycle.",
     "rubric": "Names CO2 from air as the source; links to carbon fixation/sugar; addresses the soil misconception."},
    {"question": "Why do most leaves look green?", "type": "mcq", "concept": "Chloroplasts and chlorophyll",
     "options": ["A. Chlorophyll absorbs green light", "B. Chlorophyll reflects green light and absorbs red and blue",
                 "C. Leaves contain green sugar", "D. Oxygen is green"],
     "answer_key": "B", "rubric": "Picks B and explains absorption vs. reflection."},
    {"question": "A greenhouse has bright lights but the plants are not growing faster. Suggest what might be limiting photosynthesis and how you would test your idea.",
     "type": "problem", "options": [], "concept": "Limiting factors",
     "answer_key": "CO2 concentration or temperature may be limiting; change one factor at a time and measure the rate.",
     "rubric": "Identifies another limiting factor; proposes a fair test changing one variable."},
    {"question": "Explain how the light-dependent reactions and the Calvin cycle depend on each other.",
     "type": "short", "options": [], "concept": "Light reactions vs. Calvin cycle",
     "answer_key": "Light reactions make ATP and NADPH that the Calvin cycle uses to fix CO2 into sugar.",
     "rubric": "Mentions ATP/NADPH as the link and what each stage produces/uses."},
]


class Command(BaseCommand):
    help = "Create demo accounts (password: demo1234), a class, sample material and two homework types."

    def handle(self, *args, **opts):
        def mk(username, first, role, **extra):
            u, created = User.objects.get_or_create(username=username, defaults={"first_name": first})
            if created:
                u.set_password("demo1234")
                u.save()
            Profile.objects.get_or_create(user=u, defaults={"role": role, **extra})
            return u

        teacher = mk("teacher", "Ms. Rivera", Profile.TEACHER)
        maya = mk("maya", "Maya", Profile.STUDENT, grade_level="Grade 8")
        leo = mk("leo", "Leo", Profile.STUDENT, grade_level="Grade 8", read_aloud=True, large_text=True)
        ava = mk("ava", "Ava", Profile.STUDENT, grade_level="Grade 8", dyslexia_font=True)
        parent = mk("parent", "Maya's parent", Profile.PARENT)
        parent.profile.children.add(maya)

        cls, _ = Classroom.objects.get_or_create(teacher=teacher, name="Biology, Period 3",
                                                 defaults={"subject": "Life science", "join_code": "BIO8P3"})
        cls.students.add(maya, leo, ava)

        text = (Path(settings.BASE_DIR) / "sample_materials" / "photosynthesis.md").read_text()
        mat, _ = Material.objects.get_or_create(owner=teacher, title="Photosynthesis", defaults={
            "text": text, "summary": "How plants capture light energy to make sugar, and what limits the process.",
            "concepts": [{"name": n, "description": d} for n, d in CONCEPTS]})

        now = timezone.now()
        Assignment.objects.get_or_create(
            created_by=teacher, classroom=cls, title="Learn: how plants make food", defaults={
                "material": mat, "kind": Assignment.CONCEPTS, "status": Assignment.PUBLISHED, "published_at": now,
                "target_concepts": [c[0] for c in CONCEPTS[:5]], "due_at": now + timedelta(days=2),
                "instructions": "Spend extra time on where a plant's mass comes from."})
        Assignment.objects.get_or_create(
            created_by=teacher, classroom=cls, title="Photosynthesis check (test sheet)", defaults={
                "material": mat, "kind": Assignment.TEST, "status": Assignment.PUBLISHED, "published_at": now,
                "exam_mode": Assignment.WRITTEN, "num_questions": len(TEST), "questions": TEST,
                "due_at": now + timedelta(days=4)})
        Assignment.objects.get_or_create(
            created_by=teacher, classroom=cls, title="Photosynthesis oral check", defaults={
                "material": mat, "kind": Assignment.TEST, "status": Assignment.PUBLISHED, "published_at": now,
                "exam_mode": Assignment.ORAL, "num_questions": 2, "questions": [TEST[0], TEST[2]],
                "due_at": now + timedelta(days=5)})
        self.stdout.write(self.style.SUCCESS(
            "Demo ready. Log in as teacher / maya / leo / ava / parent with password demo1234. Class code: BIO8P3"))
