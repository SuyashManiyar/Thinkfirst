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


MATH_CONCEPTS = [
    ("What a ratio is", "A ratio compares two quantities; it can be simplified like a fraction."),
    ("Equivalent ratios", "Multiply or divide both parts by the same number; use a ratio table."),
    ("Unit rates", "How much of one quantity for exactly one of the other, e.g. miles per hour."),
    ("Proportional relationships", "y = kx, a constant ratio, and a straight line through the origin."),
    ("Solving proportions", "Find a missing value by scaling or cross-multiplying, then check it makes sense."),
]

MATH_TEST = [
    {"question": "Store A sells 6 apples for $3. Store B sells 10 apples for $4.50. Which is the better buy? Show how you decided.",
     "type": "problem", "options": [], "concept": "Unit rates",
     "answer_key": "Store B: $0.45 per apple vs. $0.50 per apple at Store A.",
     "rubric": "Computes both unit prices correctly; compares them; states Store B."},
    {"question": "Which equation shows a proportional relationship?", "type": "mcq", "concept": "Proportional relationships",
     "options": ["A. y = 2x + 3", "B. y = 4x", "C. y = x + 1", "D. y = 5"],
     "answer_key": "B", "rubric": "Picks B and explains the line passes through the origin with a constant ratio."},
    {"question": "Solve 3/4 = x/20 and explain your method.", "type": "short", "options": [], "concept": "Solving proportions",
     "answer_key": "x = 15 (scale 4 by 5 to get 20, so 3 times 5 = 15; or cross-multiply).",
     "rubric": "Correct value 15; a valid method (scaling or cross-multiplying) explained."},
]

# 10 students: (username, first name, grade, accessibility settings). Each gets one parent "<username>_parent",
# except Maya, whose parent keeps the original "parent" login.
STUDENTS = [
    ("maya", "Maya", {}),
    ("leo", "Leo", {"read_aloud": True, "large_text": True, "learning_needs": ["dyslexia"]}),
    ("ava", "Ava", {"dyslexia_font": True}),
    ("noah", "Noah", {}),
    ("zoe", "Zoe", {"large_text": True, "high_contrast": True, "learning_needs": ["low_vision"]}),
    ("ethan", "Ethan", {}),
    ("priya", "Priya", {}),
    ("omar", "Omar", {"read_aloud": True, "learning_needs": ["adhd"], "support_notes": "Works best in short bursts."}),
    ("lily", "Lily", {}),
    ("sam", "Sam", {"dyslexia_font": True}),
]


class Command(BaseCommand):
    help = "Create demo accounts (password: demo1234): 2 teachers, 2 classes, 10 students in both, one parent each."

    def handle(self, *args, **opts):
        def mk(username, first, role, **extra):
            u, created = User.objects.get_or_create(username=username, defaults={"first_name": first})
            if created:
                u.set_password("demo1234")
                u.save()
            Profile.objects.get_or_create(user=u, defaults={"role": role, **extra})
            return u

        teacher = mk("teacher", "Ms. Rivera", Profile.TEACHER)
        teacher2 = mk("teacher2", "Mr. Okafor", Profile.TEACHER)

        students = []
        for username, first, extra in STUDENTS:
            student = mk(username, first, Profile.STUDENT, grade_level="Grade 8", **extra)
            if extra.get("learning_needs") and not student.profile.learning_needs:  # older seeded DBs
                for k, v in extra.items():
                    setattr(student.profile, k, v)
                student.profile.save()
            parent_username = "parent" if username == "maya" else f"{username}_parent"
            parent = mk(parent_username, f"{first}'s parent", Profile.PARENT)
            parent.profile.children.add(student)
            students.append(student)

        cls, _ = Classroom.objects.get_or_create(teacher=teacher, name="Biology, Period 3",
                                                 defaults={"subject": "Life science", "join_code": "BIO8P3"})
        cls.students.add(*students)
        math_cls, _ = Classroom.objects.get_or_create(teacher=teacher2, name="Math, Period 5",
                                                      defaults={"subject": "Mathematics", "join_code": "MATH8P5"})
        math_cls.students.add(*students)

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
        # The oral check is the proctored final: explain the basics, then walk through a problem out loud.
        Assignment.objects.filter(created_by=teacher, title="Photosynthesis oral check").update(proctored=True)

        math_text = (Path(settings.BASE_DIR) / "sample_materials" / "ratios.md").read_text()
        math_mat, _ = Material.objects.get_or_create(owner=teacher2, title="Ratios and proportions", defaults={
            "text": math_text, "summary": "Comparing quantities with ratios, unit rates and proportional relationships.",
            "concepts": [{"name": n, "description": d} for n, d in MATH_CONCEPTS]})
        Assignment.objects.get_or_create(
            created_by=teacher2, classroom=math_cls, title="Learn: ratios and unit rates", defaults={
                "material": math_mat, "kind": Assignment.CONCEPTS, "status": Assignment.PUBLISHED, "published_at": now,
                "target_concepts": [c[0] for c in MATH_CONCEPTS], "due_at": now + timedelta(days=3),
                "instructions": "Explain your reasoning for every unit-rate comparison."})
        Assignment.objects.get_or_create(
            created_by=teacher2, classroom=math_cls, title="Ratios check (test sheet)", defaults={
                "material": math_mat, "kind": Assignment.TEST, "status": Assignment.PUBLISHED, "published_at": now,
                "exam_mode": Assignment.WRITTEN, "num_questions": len(MATH_TEST), "questions": MATH_TEST,
                "due_at": now + timedelta(days=5)})

        names = ", ".join(u for u, _, _ in STUDENTS)
        self.stdout.write(self.style.SUCCESS(
            "Demo ready (password demo1234 for everyone).\n"
            "  Teachers: teacher (Biology, code BIO8P3), teacher2 (Math, code MATH8P5)\n"
            f"  Students (in both classes): {names}\n"
            "  Parents: parent (Maya's), and <student>_parent for the others, e.g. leo_parent\n"
            "  Learning needs: leo (dyslexia), omar (ADHD), zoe (low vision)"))
