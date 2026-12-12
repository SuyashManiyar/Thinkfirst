import json
from datetime import timedelta

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from agents.llm import llm_client
from agents.team import Teacher
from core.models import Assignment, Classroom, ConceptProgress, Material, StudySession, Submission


def chat(client, sid, msg):
    r = client.post(f"/session/{sid}/chat/", json.dumps({"message": msg}), content_type="application/json")
    assert r.status_code == 200, r.content
    return r.json()


@override_settings(LLM_MOCK="true")
class Flows(TestCase):
    def setUp(self):
        llm_client.cache_clear()
        call_command("seed_demo", stdout=open("/dev/null", "w"))

    def test_teacher_creates_and_assigns_homework(self):
        self.client.login(username="teacher", password="demo1234")
        cls = Classroom.objects.get(join_code="BIO8P3")
        mat = Material.objects.get(title="Photosynthesis")
        due = (timezone.now() + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M")
        r = self.client.post("/homework/new/", {"classroom": cls.id, "material": mat.id, "title": "Guided HW",
                                                "kind": "concepts", "exam_mode": "written", "num_questions": 3, "due_at": due})
        a = Assignment.objects.get(title="Guided HW")
        self.assertRedirects(r, f"/homework/{a.id}/edit/")
        self.assertEqual(a.status, "draft")
        self.assertEqual(len(a.target_concepts), 6)
        self.client.post(f"/homework/{a.id}/edit/", {"action": "publish", "c::Limiting factors": "on",
                                                     "custom": "Photosynthesis and climate"})
        a.refresh_from_db()
        self.assertEqual(a.status, "published")
        self.assertEqual(a.target_concepts, ["Limiting factors", "Photosynthesis and climate"])
        # test sheet: AI drafts questions
        self.client.post("/homework/new/", {"classroom": cls.id, "material": mat.id, "title": "Test HW",
                                            "kind": "test", "exam_mode": "oral", "num_questions": 3, "due_at": due})
        t = Assignment.objects.get(title="Test HW")
        self.assertEqual(len(t.questions), 3)
        self.assertContains(self.client.get(f"/classes/{cls.id}/"), "BIO8P3")
        # students see only published homework
        self.client.login(username="maya", password="demo1234")
        page = self.client.get("/dashboard/")
        self.assertContains(page, "Guided HW")
        self.assertNotContains(page, "Test HW")

    def test_guided_concept_homework(self):
        a = Assignment.objects.get(kind="concepts", classroom__join_code="BIO8P3")
        self.client.login(username="maya", password="demo1234")
        r = self.client.get(f"/homework/{a.id}/learn/", follow=True)
        s = StudySession.objects.get(student__username="maya", assignment=a)
        self.assertContains(r, "Finish homework")
        self.assertEqual(s.concept_status, {a.target_concepts[0]: "exploring"})
        d = chat(self.client, s.id, "just tell me the answer")
        self.assertEqual(d["hint_level"], 1)
        d = chat(self.client, s.id, "Photosynthesis is how a plant uses light energy to build sugar from carbon dioxide and water")
        self.assertEqual(d["concept_status"][a.target_concepts[0]], "understood")
        self.assertEqual(d["concept_status"][a.target_concepts[1]], "exploring")
        self.assertNotIn("[[", d["reply"])
        self.client.post(f"/session/{s.id}/finish/")
        sub = Submission.objects.get(assignment=a, student__username="maya")
        self.assertEqual(sub.status, "submitted")
        self.assertEqual(sub.evaluation.concept_scores[a.target_concepts[0]], 0.9)
        self.assertTrue(ConceptProgress.objects.get(student__username="maya", concept=a.target_concepts[0]).mastery >= 0.7)
        self.assertContains(self.client.get(f"/submissions/{sub.id}/"), "Learning conversation")
        # teacher and parent views
        self.client.login(username="teacher", password="demo1234")
        self.assertContains(self.client.get(f"/homework/{a.id}/"), "Concepts (live)")
        self.assertContains(self.client.get(f"/submissions/{sub.id}/"), "Teacher report")
        self.client.login(username="parent", password="demo1234")
        page = self.client.get("/dashboard/")
        self.assertContains(page, "concepts learned")
        self.assertContains(page, "Learned")
        self.assertContains(page, "How you can help at home")
        self.client.login(username="leo", password="demo1234")
        self.assertEqual(self.client.get(f"/submissions/{sub.id}/").status_code, 403)

    def test_test_sheet_with_optional_learning(self):
        a = Assignment.objects.get(title="Photosynthesis check (test sheet)")
        self.client.login(username="leo", password="demo1234")
        self.client.get(f"/homework/{a.id}/learn/")
        s = StudySession.objects.get(student__username="leo")
        chat(self.client, s.id, "what is the calvin cycle")
        answers = {f"q{i}": "Most of the mass comes from carbon dioxide in the air that is fixed into sugar " * 2 for i in range(4)}
        self.assertContains(self.client.get(f"/homework/{a.id}/do/"), "Q4.")
        self.client.post(f"/homework/{a.id}/do/", answers)
        sub = Submission.objects.get(assignment=a, student__username="leo")
        self.assertEqual(sub.evaluation.score, 100.0)
        self.assertEqual(sub.agent_runs.count(), 3)  # evaluator, reporter, profiler
        self.assertContains(self.client.get(f"/submissions/{sub.id}/"), "Answer key")

    def test_self_study_practice_and_join(self):
        self.client.login(username="ava", password="demo1234")
        self.client.post("/materials/new/", {"title": "Gravity", "pasted_text": "## Mass\nMass is matter.\n## Weight\nWeight is a force.\n## Gravity\nGravity pulls masses together. " * 3}, follow=True)
        m = Material.objects.get(title="Gravity")
        self.assertEqual(len(m.concepts), 3)
        s = StudySession.objects.filter(student__username="ava").latest("id")
        chat(self.client, s.id, "mass is how much stuff")
        chat(self.client, s.id, "weight depends on gravity")
        r = self.client.post(f"/session/{s.id}/practice/", {"mode": "written"})
        a = Assignment.objects.get(title="Practice: Gravity")
        self.assertRedirects(r, f"/homework/{a.id}/do/")
        self.client.post(f"/homework/{a.id}/do/", {"q0": "x"})
        self.assertEqual(Submission.objects.get(assignment=a).status, "submitted")
        r = self.client.post("/join/", {"code": "nope"}, follow=True)
        self.assertContains(r, "No class with that code")

    def test_long_chat_context_is_compacted(self):
        from core.models import AgentRun
        a = Assignment.objects.get(kind="concepts", classroom__join_code="BIO8P3")
        self.client.login(username="maya", password="demo1234")
        self.client.get(f"/homework/{a.id}/learn/")
        s = StudySession.objects.get(student__username="maya")
        for i in range(20):
            chat(self.client, s.id, f"short reply {i}")
        s.refresh_from_db()
        self.assertGreater(s.summarized_count, 0)
        self.assertTrue(s.memory)
        self.assertTrue(AgentRun.objects.filter(agent="summarizer", session=s).exists())
        # the tutor's verbatim history never exceeds the window plus one batch
        from django.conf import settings
        self.assertLessEqual(s.messages.count() - s.summarized_count, settings.CHAT_WINDOW + 6)

    def test_signal_parsing(self):
        text, sig, concepts = Teacher.split_signal(
            "Nice!\n[[concept: Limiting factors | understood]]\n[[signal: misconception: mass from soil]]")
        self.assertEqual(text, "Nice!")
        self.assertTrue(sig.startswith("misconception"))
        self.assertEqual(concepts, {"Limiting factors": "understood"})


class OwnWordsCheck(TestCase):
    def test_requests_and_copies_are_not_understanding(self):
        from agents.team import asks_for_answer, explained_in_own_words
        tutor = "Central tendency is a single number that describes the middle or typical value of a data set."
        self.assertTrue(asks_for_answer("I don't know, you tell me"))
        self.assertTrue(asks_for_answer("You give me the answer"))
        self.assertFalse(explained_in_own_words("ok that makes sense", tutor))
        self.assertFalse(explained_in_own_words("idk just tell me what central tendency means already please", tutor))
        self.assertFalse(explained_in_own_words(tutor, tutor))
        self.assertTrue(explained_in_own_words(
            "It's like picking one number that sums up where most of the scores sit, like the average test score.", tutor))


@override_settings(LLM_MOCK="true")
class LearningSupport(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=open("/dev/null", "w"))

    def test_needs_reach_the_prompt_and_adults_can_edit(self):
        from django.contrib.auth.models import User
        from agents.accommodations import support_block
        omar, maya = User.objects.get(username="omar"), User.objects.get(username="maya")
        self.assertIn("Step 2 of 4", support_block(omar))
        self.assertIn("DuPaul et al. 2012", support_block(omar))
        self.assertNotIn("Recorded need", support_block(maya))  # universal design only
        self.assertEqual(User.objects.get(username="priya").profile.learning_needs, [])
        maya.profile.learning_needs = ["dyscalculia"]
        self.assertIn("arithmetic slip", support_block(maya, assess=True))
        url = f"/students/{maya.id}/support/"
        self.client.login(username="maya", password="demo1234")
        self.assertEqual(self.client.get(url).status_code, 403)  # students can't edit their own needs
        self.client.login(username="parent", password="demo1234")
        self.client.post(url, {"learning_needs": ["adhd"], "support_notes": "short bursts"})
        maya.profile.refresh_from_db()
        self.assertEqual(maya.profile.learning_needs, ["adhd"])
        self.client.login(username="leo_parent", password="demo1234")
        self.assertEqual(self.client.get(url).status_code, 403)  # not their child


@override_settings(LLM_MOCK="true")
class StudentsNeverSeeTheirLabel(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=open("/dev/null", "w"))
        call_command("simulate_demo", stdout=open("/dev/null", "w"))

    def test_no_label_on_any_student_page(self):
        import re
        from django.contrib.auth.models import User
        from agents.accommodations import NEEDS, scrub_labels
        labels = re.compile(r"dyslexi|adhd|attention|low vision|deaf|hearing|learning support|patterns the ai noticed|"
                            r"no supports|normal", re.I)
        leo = User.objects.get(username="leo")
        self.client.login(username="leo", password="demo1234")
        pages = ["/dashboard/", f"/students/{leo.id}/"]
        pages += [f"/session/{s.id}/" for s in leo.study_sessions.all()]
        pages += [f"/submissions/{s.id}/" for s in leo.submissions.all()]
        for url in pages:
            html = self.client.get(url, follow=True).content.decode()
            body = html[html.find("<main"):] if "<main" in html else html
            self.assertIsNone(labels.search(re.sub(r"<[^>]+>", " ", body)), url)
        # adults do see it
        self.client.login(username="teacher", password="demo1234")
        self.assertContains(self.client.get(f"/students/{leo.id}/"), NEEDS["dyslexia"]["label"])
        # code backstop strips any sentence naming a need from student-facing text
        self.assertEqual(scrub_labels("Nice work. Since you have dyslexia, I kept it short. Next step?"),
                         "Nice work. Next step?")


@override_settings(LLM_MOCK="true")
class ProctoredOralFinal(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=open("/dev/null", "w"))

    def test_summary_only_teacher_sees_it_and_exemption(self):
        from django.contrib.auth.models import User
        from core.views import parse_integrity
        a = Assignment.objects.get(title="Photosynthesis oral check")
        self.assertTrue(a.proctored)
        # only a validated summary is kept, never media
        d = parse_integrity(json.dumps({"consent": True, "detector": "on-device", "hands_visible_pct": 140,
                                        "seconds": 90, "flags": [{"t": 12, "reason": "hands out of view"}],
                                        "video": "data:..."}), exempt=False)
        self.assertEqual(d["hands_visible_pct"], 100.0)
        self.assertNotIn("video", d)
        self.assertEqual(parse_integrity("{}", exempt=True), {"exempt": True})
        self.client.login(username="maya", password="demo1234")
        page = self.client.get(f"/homework/{a.id}/do/").content.decode()
        self.assertIn("Nothing is recorded or sent anywhere", page)
        self.client.post(f"/homework/{a.id}/do/", {"q0": "From CO2 in the air", "q1": "Change one factor at a time",
                                                   "integrity": json.dumps({"consent": True, "detector": "on-device",
                                                                            "hands_visible_pct": 92, "seconds": 60})})
        sub = Submission.objects.get(assignment=a, student__username="maya")
        self.assertEqual(sub.status, "submitted")
        self.assertNotContains(self.client.get(f"/submissions/{sub.id}/"), "Proctoring summary")
        self.client.login(username="teacher", password="demo1234")
        self.assertContains(self.client.get(f"/submissions/{sub.id}/"), "Hands visible")
        # exempt student gets no camera step
        leo = User.objects.get(username="leo"); leo.profile.proctor_exempt = True; leo.profile.save()
        self.client.login(username="leo", password="demo1234")
        self.assertNotIn("Turn on camera", self.client.get(f"/homework/{a.id}/do/").content.decode())


class OfflineFallback(TestCase):
    def test_agent_falls_back_when_provider_fails(self):
        from unittest import mock
        from agents.llm import LLMError
        from agents.team import SyllabusExtractor
        agent = SyllabusExtractor()
        mat = type("M", (), {"title": "X", "text": "## Alpha\n## Beta\n## Gamma\n"})()
        with mock.patch.object(agent.client, "mock", False), \
             mock.patch.object(agent.client, "chat", side_effect=LLMError("429")):
            out = agent.run(material=mat)
        self.assertEqual([c["name"] for c in out["concepts"]], ["Alpha", "Beta", "Gamma"])


@override_settings(LLM_MOCK="true")
class AnswerDumping(TestCase):
    def setUp(self):
        call_command("seed_demo", stdout=open("/dev/null", "w"))

    def test_pasted_answer_is_flagged_for_teacher_and_not_accepted(self):
        from agents.integrity import answer_dump_signals
        self.assertEqual(answer_dump_signals("plants make sugar from light so they can grow", ["hi", "idk"]), [])
        a = Assignment.objects.get(kind="concepts", classroom__join_code="BIO8P3")
        self.client.login(username="maya", password="demo1234")
        self.client.get(f"/homework/{a.id}/learn/", follow=True)
        s = StudySession.objects.get(student__username="maya", assignment=a)
        chat(self.client, s.id, "hi")
        chat(self.client, s.id, "plants and sun")
        polished = ("Photosynthesis is the process by which autotrophic organisms convert light energy into chemical "
                    "energy stored in glucose. In the light-dependent reactions in the thylakoid membranes, photolysis "
                    "of water generates ATP and NADPH while oxygen is released, and the Calvin cycle fixes carbon "
                    "dioxide using RuBisCO in the stroma to build three-carbon sugars that become glucose for growth.")
        r = self.client.post(f"/session/{s.id}/chat/", json.dumps({"message": polished, "pasted_chars": len(polished)}),
                             content_type="application/json").json()
        self.assertIn("why", r["reply"].lower())
        for word in ("cheat", "copied", "paste", "suspect"):
            self.assertNotIn(word, r["reply"].lower())
        s.refresh_from_db()
        self.assertNotIn("understood", s.concept_status.values())
        flagged = s.messages.get(content=polished)
        self.assertTrue(flagged.meta["answer_dump"])
        # the student's own pages never show the flag
        self.client.post(f"/session/{s.id}/finish/")
        sub = Submission.objects.get(assignment=a, student__username="maya")
        self.assertNotContains(self.client.get(f"/submissions/{sub.id}/"), "Worth a conversation")
        self.client.login(username="teacher", password="demo1234")
        self.assertContains(self.client.get(f"/submissions/{sub.id}/"), "Worth a conversation")
        self.assertContains(self.client.get(f"/classes/{a.classroom_id}/"), "check in")
