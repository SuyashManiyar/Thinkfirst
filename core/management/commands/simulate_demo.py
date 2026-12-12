"""Populate the demo with SIMULATED learning activity, so the dashboards have something to show.

Everything here is hand-written fixture data, not output from a model and not real students. The transcripts
illustrate the cited methods in agents/skills and RESEARCH.md: productive struggle, the scaffolding hint ladder,
self-explanation, refusing to hand over answers, and the learning-support adaptations for Leo (dyslexia: chunked text,
read-aloud), Omar (ADHD: short steps, progress markers, a break) and Zoe (low vision: everything described in words).

Run after seed_demo:  python manage.py simulate_demo     (re-running replaces the previous simulation)
"""
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from core.models import (Assignment, ChatMessage, ConceptProgress, Evaluation, Report, StudentPersona, StudySession,
                         Submission)

BIO_GUIDED = "Learn: how plants make food"
BIO_TEST = "Photosynthesis check (test sheet)"
MATH_GUIDED = "Learn: ratios and unit rates"
MATH_TEST = "Ratios check (test sheet)"

C_WHAT, C_IO, C_CHLORO, C_STAGES, C_MASS = ("What photosynthesis does", "Inputs and outputs",
                                           "Chloroplasts and chlorophyll", "Light reactions vs. Calvin cycle",
                                           "Where a plant's mass comes from")

# ----- Hand-written transcripts: (role, text, meta) ------------------------------------------------------------
T, S = "tutor", "student"


def t(text, signal="progressing", hint=0):
    return (T, text, {"signal": signal, "hint_level": hint})


def s(text):
    return (S, text, {})


PRIYA_BIO = [  # a typical learner; shows the refusal + hint ladder + self-explanation
    s("hi, let's start"),
    t(f"Hi Priya! Today's first idea is **{C_WHAT}**. Before I say anything: what do you think a plant is *doing* "
      "when it sits in the sun all day?"),
    s("I don't know, you tell me"),
    t("Totally fair to feel stuck. I won't hand it over, because working it out is what makes it stick. Smaller step: "
      "the material says plants turn light energy into something. Is that something **food** or **water**?",
      "stuck", 1),
    s("food? like sugar"),
    t("Yes, sugar. Now put the pieces together in your own words: what goes in, and what comes out?", hint=1),
    s("the plant takes the energy from light and stores it in sugar so it can use it later, kind of like charging a battery"),
    t("That's a clear explanation in your own words, and the battery analogy is a good one. Why do you think the plant "
      "needs to *store* the energy instead of using light directly at night?"),
    s("because there is no light at night so it needs a stash"),
    t(f"Exactly. On to **{C_MASS}**. A big oak weighs tons. Where do you think all that mass came from?"),
    s("from the soil"),
    t("Lots of people think that. Here's a puzzle: a famous experiment grew a tree in a pot for 5 years. The tree "
      "gained about 74 kg, but the soil lost only about 0.06 kg. What does that tell you?", "misconception: mass from soil", 1),
    s("so the mass didn't come from the soil. maybe from the air? the CO2?"),
    t("Keep going: how could a gas from the air become solid wood?", hint=1),
    s("the plant grabs CO2 and turns the carbon into sugar in the Calvin cycle, and then builds the sugar into wood, "
      "so most of the tree is really made from air"),
    t("You reasoned your way there from evidence. That's exactly it. Press **Finish homework** when you're ready.",
      "ready_for_quiz"),
]

LEO_BIO = [  # dyslexia: short chunks, bold key words, read-aloud reminder, spoken answers welcome
    s("hi"),
    t(f"Hi Leo! Today: **{C_WHAT}**.\n\n- Tip: press 🔊 to hear any reply.\n- You can also answer out loud with 🎤.\n\n"
      "First question: what do you think plants need from the **sun**?"),
    s("light i think. they need light to grow"),
    t("Yes, **light**. One more step.\n\n- Light is a kind of **energy**.\n- The plant keeps that energy.\n\n"
      "Where do you think the plant **keeps** it?", hint=0),
    s("in the leafs? or like in food it makes"),
    t("Good thinking. The material says it is stored in **sugar**.\n\nCan you say the whole idea in your own words? "
      "Start with: *Plants use light to...*", hint=1),
    s("plants use light to make sugar and the sugar keeps the energy so the plant can grow and use it later"),
    t(f"That's it, in your own words. 🎉\n\nNext: **{C_IO}**.\n\n- What goes **in**?\n- What comes **out**?\n\n"
      "Pick just one to start."),
    s("water goes in from the roots"),
    t("Yes, **water** comes in through the roots. What other thing comes in, through tiny holes in the leaf?", hint=1),
    s("carbon dioxide from the air. and oxygen comes out, thats what we breathe"),
    t("Great, you named both inputs and one output. What is the *other* thing that comes out?"),
    s("the sugar, glucose"),
    t("All four, all yours. Press **Finish homework** when you're ready.", "ready_for_quiz"),
]

OMAR_BIO = [  # ADHD: ~60 words, one question, progress markers, immediate feedback, offered break
    s("ok start"),
    t(f"**Step 1 of 3: {C_WHAT}.** Quick one: plants sit in sunlight. What do you think they *make* with it?"),
    s("food"),
    t("✅ Right direction. **Step 1, part 2:** what *kind* of food? Look at the first line of the material."),
    s("sugar. it turns light energy into sugar that stores energy"),
    t(f"✅ Nailed it, in your own words. **Step 2 of 3: {C_IO}.** Name *one* thing that goes in."),
    s("co2"),
    t("✅ One more input?"),
    s("water from the roots"),
    t("✅ Two inputs. You've been at it a while: want a 1-minute stretch break? Then **one** question: what comes out?"),
    s("im good. glucose and oxygen come out, the oxygen goes out through the stomata"),
    t(f"✅ All of it. **Step 3 of 3: {C_CHLORO}.** Why do you think leaves look green?"),
    s("because they are green lol"),
    t("Ha, fair. Smaller step: the material says chlorophyll **absorbs** some colours. Does a leaf *keep* green light "
      "or *bounce it back* to your eyes?", "stuck", 1),
    s("bounce it back. so it absorbs red and blue and reflects the green, thats why we see green"),
    t("✅ Exactly, and you explained why. All 3 steps done. Press **Finish homework**.", "ready_for_quiz"),
]

ZOE_BIO = [  # low vision: everything described in words, clear structure
    s("hello"),
    t(f"Hi Zoe! Topic one: **{C_CHLORO}**.\n\nThe material describes a leaf cell. In words: it is a box-shaped cell "
      "filled with many small, oval, green structures called **chloroplasts**.\n\nWhat do you think those green ovals do?"),
    s("they do the photosynthesis part?"),
    t("Yes. Here is a description of one chloroplast: inside are flat stacked discs (the **thylakoids**), surrounded by "
      "fluid (the **stroma**). Based on the name, which part might hold the green pigment, chlorophyll?", hint=1),
    s("the discs probably because they catch the light"),
    t("Good reasoning. Now explain in your own words why the leaf looks green."),
    s("chlorophyll in the chloroplasts soaks up red and blue light but reflects green light back so we see green"),
    t(f"Clear and correct. Next: **{C_STAGES}**. The two stages happen in the two parts you just met. Which stage do "
      "you think needs the discs that catch light?"),
    s("the light reactions in the discs, and then the calvin cycle in the fluid uses the ATP and NADPH to make sugar"),
    t("You connected both stages yourself. Press **Finish homework** when ready.", "ready_for_quiz"),
]

NOAH_PASTE = ("Photosynthesis is the process by which autotrophic organisms convert light energy into chemical energy. "
              "In the light-dependent reactions, photolysis of water in the thylakoid membranes generates ATP and NADPH, "
              "releasing oxygen as a by-product. These energy carriers then power the Calvin cycle in the stroma, where "
              "RuBisCO fixes atmospheric carbon dioxide into three-carbon sugars that are assembled into glucose.")

NOAH_BIO = [  # answer dumping: pasted, polished, far beyond his usual messages -> tutor asks him to expand
    s("hi"),
    t(f"Hi Noah! Let's start with **{C_WHAT}**. What do you already think it means?"),
    s("idk plants and sun"),
    t("Good start: plants and sun. What do you think the plant *gets* from the sun?", "stuck", 1),
    (S, NOAH_PASTE, {"answer_dump": ["pasted 432 characters rather than typing",
                                     "62 words, about 15x longer than this student's usual 4",
                                     "vocabulary much more technical than this student's earlier messages"]}),
    t("That's a detailed answer! Let's make sure it's really yours to keep. Pick one idea from it: *why* does the "
      "plant need to turn light into chemical energy at all? Explain it the way you'd tell a friend.", hint=1),
    s("um because the plant cant eat so it needs to make its own food from the light"),
    t("Yes, that's the heart of it, in your words. What would happen to the plant if you put it in a dark cupboard "
      "for a week? Why?"),
    s("it would run out of sugar because no light means it cant make more, so it would use up what it stored and get weak"),
    t(f"That's a clear explanation in your own words. Next: **{C_IO}**. What goes in and what comes out?"),
    s("co2 and water go in and glucose and oxygen come out, and you need light"),
    t("All four, well done. Press **Finish homework** when you're ready.", "ready_for_quiz"),
]

PRIYA_MATH = [
    s("hi"),
    t("Hi Priya! First: **What a ratio is**. A class has 12 girls and 8 boys. What do you think a ratio tells us here?"),
    s("you give me the answer"),
    t("I get it, but you'll own this one. Smaller step: are we **adding** the two groups, or **comparing** them?",
      "stuck", 1),
    s("comparing"),
    t("Yes. So in your own words: what is a ratio?", hint=1),
    s("a ratio compares two amounts, like 12 girls to 8 boys, and you can simplify it to 3 to 2 like a fraction"),
    t("That's it, and you even simplified it. Next: **Unit rates**. 6 apples cost $3. What would *one* apple cost, "
      "and how did you work it out?"),
    s("50 cents because 3 divided by 6 is 0.5"),
    t("Right, and you showed your method. Press **Finish homework** when you're ready.", "ready_for_quiz"),
]

GENERIC_BIO = [  # shorter pattern for the other students, varied by name
    s("hi"),
    t(f"Hi {{name}}! Let's start with **{C_WHAT}**. What do you already think it means?"),
    s("plants make their food from sunlight"),
    t("Good start. What *kind* of food, and where does the energy go?"),
    s("{explain}"),
    t(f"That's a clear explanation in your own words. Next: **{C_IO}**. What goes in and what comes out?"),
    s("co2 and water go in, glucose and oxygen come out, using light energy"),
    t("All four, well done. Press **Finish homework** when you're ready.", "ready_for_quiz"),
]

EXPLAIN = {
    "maya": "it makes sugar, and the light energy gets stored in the sugar so the plant can use it later",
    "ava": "glucose, it stores the energy from the light inside the sugar molecules",
    "noah": "sugar. the energy from light is kind of saved inside the sugar for later",
    "ethan": "it changes light energy into chemical energy in glucose",
    "lily": "sugar, which is like a battery that keeps the energy from the sun",
    "sam": "glucose. the plant stores the light energy as chemical energy",
}

# ----- Outcomes per student ---------------------------------------------------------------------------------
# concept statuses, concept scores (0..1), rubric dims (0..5), submitted? late? peak hint
BIO_OUTCOMES = {
    "maya": dict(status={C_WHAT: "understood", C_IO: "understood", C_CHLORO: "understood", C_STAGES: "exploring"},
                 scores={C_WHAT: .9, C_IO: .85, C_CHLORO: .8, C_STAGES: .45, C_MASS: 0}, dims=(4, 4, 3.5, 4), hint=1),
    "priya": dict(status={C_WHAT: "understood", C_MASS: "understood"},
                  scores={C_WHAT: .9, C_IO: .5, C_CHLORO: .4, C_STAGES: .3, C_MASS: .9}, dims=(4, 4.5, 4, 3.5), hint=1),
    "leo": dict(status={C_WHAT: "understood", C_IO: "understood"},
                scores={C_WHAT: .85, C_IO: .9, C_CHLORO: .3, C_STAGES: .2, C_MASS: .3}, dims=(4, 3.5, 3, 3.5), hint=1),
    "omar": dict(status={C_WHAT: "understood", C_IO: "understood", C_CHLORO: "understood"},
                 scores={C_WHAT: .9, C_IO: .9, C_CHLORO: .85, C_STAGES: .3, C_MASS: .2}, dims=(4, 3.5, 3.5, 4), hint=1),
    "zoe": dict(status={C_CHLORO: "understood", C_STAGES: "understood"},
                scores={C_WHAT: .7, C_IO: .6, C_CHLORO: .9, C_STAGES: .85, C_MASS: .4}, dims=(4.5, 4.5, 4, 4.5), hint=1),
    "ava": dict(status={C_WHAT: "understood", C_IO: "understood"},
                scores={C_WHAT: .85, C_IO: .8, C_CHLORO: .5, C_STAGES: .4, C_MASS: .3}, dims=(3.5, 3.5, 3, 4), hint=0),
    "noah": dict(status={C_WHAT: "understood", C_IO: "understood"},
                 scores={C_WHAT: .8, C_IO: .75, C_CHLORO: .4, C_STAGES: .3, C_MASS: .2}, dims=(3.5, 3, 3, 3), hint=2,
                 late=True),
    "ethan": dict(status={C_WHAT: "understood", C_IO: "understood"},
                  scores={C_WHAT: .9, C_IO: .85, C_CHLORO: .6, C_STAGES: .5, C_MASS: .4}, dims=(4, 4, 3.5, 4.5), hint=0),
    "lily": dict(status={C_WHAT: "understood", C_IO: "understood"},
                 scores={C_WHAT: .85, C_IO: .8, C_CHLORO: .45, C_STAGES: .35, C_MASS: .3}, dims=(3.5, 3.5, 3, 3.5),
                 hint=1),
    "sam": dict(status={C_WHAT: "exploring"}, scores=None, dims=None, hint=2),  # started, never submitted: missing
}

PERSONAS = {
    "maya": ("Curious and willing to guess. Explains ideas clearly once she has a foothold.",
             ["Concrete examples", "Being asked 'why?'"], ["Clear explanations", "Makes analogies"],
             ["Two stages of photosynthesis"]),
    "priya": ("Asks for the answer when unsure, but reasons well from evidence once given a smaller step.",
              ["Evidence and puzzles", "Small steps"], ["Reasons from evidence", "Simplifies ratios"],
              ["Inputs and outputs", "Chloroplasts and chlorophyll"]),
    "leo": ("Engaged and persistent. Understands well when ideas come one at a time; often answers out loud.",
            ["Short chunks", "Listening to replies", "Speaking answers"], ["Persistence", "Names inputs and outputs"],
            ["Chloroplasts and chlorophyll"]),
    "omar": ("Quick and energetic. Does his best work in short, clearly marked steps with fast feedback.",
             ["Short steps", "Seeing progress"], ["Fast recall", "Explains why leaves are green"],
             ["Light reactions vs. Calvin cycle"]),
    "zoe": ("Thoughtful and precise. Builds strong mental models from verbal descriptions.",
            ["Verbal descriptions", "Clear structure"], ["Connects stages", "Precise vocabulary"],
            ["Where a plant's mass comes from"]),
}

SUPPORT_OBS = {
    "leo": ["Answers are stronger when spoken than typed (3 of 5 answers by voice)."],
    "omar": ["Accuracy stays high in short exchanges; replies get shorter after about 8 turns."],
    "noah": ["Pasted a polished textbook-style answer early on; once asked to explain, reasoned well in his own words."],
}


class Command(BaseCommand):
    help = "Fill the demo with SIMULATED sessions, homework results and reports (hand-written fixtures, no LLM)."

    @transaction.atomic  # no model calls in here, so a single short transaction is fine
    def handle(self, *args, **opts):
        now = timezone.now()
        users = {u.username: u for u in User.objects.filter(profile__role="student")}
        bio_g = Assignment.objects.get(title=BIO_GUIDED)
        bio_t = Assignment.objects.get(title=BIO_TEST)
        math_g = Assignment.objects.get(title=MATH_GUIDED)

        # Make the biology concept homework a past-due assignment so on-time / late / missing all show.
        Assignment.objects.filter(pk=bio_g.pk).update(due_at=now - timedelta(hours=20),
                                                      published_at=now - timedelta(days=4))
        bio_g.refresh_from_db()

        # Replace any previous simulation for these assignments.
        Submission.objects.filter(assignment__in=[bio_g, bio_t, math_g]).delete()
        StudySession.objects.filter(assignment__in=[bio_g, bio_t, math_g]).delete()
        ConceptProgress.objects.filter(material__in=[bio_g.material, math_g.material]).delete()

        for name, out in BIO_OUTCOMES.items():
            st = users[name]
            script = {"priya": PRIYA_BIO, "leo": LEO_BIO, "omar": OMAR_BIO, "zoe": ZOE_BIO, "noah": NOAH_BIO}.get(name)
            if script is None:
                script = [(r, x.replace("{name}", st.first_name).replace("{explain}", EXPLAIN.get(name, "")), m)
                          for r, x, m in GENERIC_BIO]
                if name == "sam":
                    script = script[:3]
            started = bio_g.due_at - timedelta(days=2, hours=3) + timedelta(minutes=17 * len(name))
            if out.get("late"):
                started = bio_g.due_at + timedelta(hours=2)
            self._session(st, bio_g, script, out["status"], out["hint"], started)
            if out["scores"]:
                self._submit(st, bio_g, out, started + timedelta(minutes=4 * len(script)))

        # A biology test sheet result for two students, and a maths learning session for Priya.
        for name, score in [("maya", 0.75), ("ethan", 0.9)]:
            self._test_sheet(users[name], bio_t, score, now - timedelta(hours=3))
        self._session(users["priya"], math_g, PRIYA_MATH, {"What a ratio is": "understood", "Unit rates": "understood"},
                      1, now - timedelta(hours=1))

        for name, (summary, prefs, strengths, working) in PERSONAS.items():
            p, _ = StudentPersona.objects.get_or_create(student=users[name])
            p.summary, p.learning_preferences, p.strengths, p.misconceptions = summary, prefs, strengths, working
            p.independence = 0.7 if name in ("zoe", "omar") else 0.6
            p.support_observations = SUPPORT_OBS.get(name, [])
            p.save()
        for name, obs in SUPPORT_OBS.items():
            p, _ = StudentPersona.objects.get_or_create(student=users[name])
            p.support_observations = obs
            p.save()
        self.stdout.write(self.style.SUCCESS(
            "Simulated demo activity created (fixture data, no LLM): 10 biology sessions, 9 submissions "
            "(1 late, Sam missing, Noah flagged for a check-in), 2 test sheets, Priya's maths session."))

    # ----- helpers -------------------------------------------------------------------------------------------
    def _session(self, student, assignment, script, status, peak_hint, started):
        sess = StudySession.objects.create(student=student, material=assignment.material, assignment=assignment,
                                           concept_status=status, peak_hint_level=peak_hint,
                                           hint_level=0)
        for i, (role, text, meta) in enumerate(script):
            m = ChatMessage.objects.create(session=sess, role=role, content=text, meta=meta)
            ChatMessage.objects.filter(pk=m.pk).update(created_at=started + timedelta(minutes=i))
        StudySession.objects.filter(pk=sess.pk).update(created_at=started,
                                                       updated_at=started + timedelta(minutes=len(script)))
        return sess

    def _submit(self, student, a, out, when):
        sub = Submission.objects.create(assignment=a, student=student, status=Submission.SUBMITTED, submitted_at=when)
        scores = out["scores"]
        u, r, ps, ind = out["dims"]
        score = round(100 * sum(scores.values()) / len(scores), 1)
        learned = [c for c, v in scores.items() if v >= 0.7]
        growing = [c for c, v in scores.items() if v < 0.7]
        name = student.first_name
        Evaluation.objects.create(
            submission=sub, score=score, understanding=u, reasoning=r, problem_solving=ps, independence=ind,
            per_question=[], concept_scores=scores, strengths=[f"Explained {c.lower()} in own words" for c in learned[:2]],
            gaps=growing[:2],
            summary=f"{name} explained {len(learned)} of {len(scores)} concepts in their own words and reached most "
                    "ideas with light hints.")
        for c, v in scores.items():
            ConceptProgress.objects.update_or_create(student=student, material=a.material, concept=c,
                                                     defaults={"mastery": v, "attempts": 1})
        Report.objects.create(
            submission=sub,
            parent_report=(f"**What they studied:** how plants make food.\n\n**How they did:** {name} has learned "
                           f"{', '.join(c[0].lower() + c[1:] for c in learned) or 'the first ideas'}. Still in progress: {', '.join(c[0].lower() + c[1:] for c in growing) or 'nothing'}.\n\n"
                           f"**How they think:** {name} worked ideas out in their own words, with "
                           f"{'very little' if out['hint'] == 0 else 'some'} help from hints.\n\n"
                           f"**How you can help at home: a dinner-table conversation**\n\n"
                           f"Five minutes is plenty. You don't need to know the answers; {name} is the teacher here.\n\n"
                           f"- *\"A tree weighs tons. Where does all that wood actually come from?\"* (Most people say "
                           "soil. Let them explain why it's mostly air.)\n"
                           f"- *\"Teach me what a plant needs to make its own food.\"*\n"
                           + (f"- *\"You're still working on {growing[0].lower()}. What part feels tricky?\"*\n" if growing else
                              "- *\"Why do plants grow slower in winter?\"*\n") +
                           "\n**If they get stuck:** ask *\"What do you think happens next?\"* and wait. "
                           "Resist giving the answer; working it out is how it sticks.\n\n"
                           "**Praise the explaining, not being right:** *\"I like how you worked that out.\"*"),
            teacher_report=(f"- Score {score:.0f}%{' (late)' if sub.late else ''}; peak hint level {out['hint']}\n"
                            f"- Learned: {', '.join(learned)}\n- Next: {', '.join(growing[:2])}"))

    def _test_sheet(self, student, a, frac, when):
        sub = Submission.objects.create(assignment=a, student=student, status=Submission.SUBMITTED, submitted_at=when,
                                        answers=[{"answer": "(simulated answer)", "mode": "written"}] * len(a.questions))
        per = [{"score": frac, "feedback": "Good reasoning; now connect it to the Calvin cycle.",
                "reasoning_shown": "some"} for _ in a.questions]
        Evaluation.objects.create(submission=sub, score=round(100 * frac, 1), understanding=4, reasoning=3.5,
                                  problem_solving=3.5, independence=4, per_question=per,
                                  concept_scores={q["concept"]: frac for q in a.questions},
                                  summary="Solid understanding with room to explain the two stages more precisely.")
        Report.objects.create(submission=sub, parent_report="Solid work on the photosynthesis check.",
                              teacher_report=f"- Score {100 * frac:.0f}%")
