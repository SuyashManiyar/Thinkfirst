# Research behind ThinkFirst

Every agent's skill file (`agents/skills/*.md`, sent to the model as its system prompt) opens with a short
"Research this skill is built on" section citing the sources below. Only cited sources are used.

## Why ThinkFirst exists

In a field experiment with about 1,000 high school maths students, unrestricted GPT-4 access raised practice
performance, but students then did worse on their own (17% lower grades). A tutor with learning safeguards largely
removed that harm (Bastani et al., 2025). Learning comes from the learner's own effort: difficulties that make practice
feel harder often improve long-term learning (Bjork, 1994).

## Pedagogy each agent follows

| Agent | Principle | How it shows up | Source |
|---|---|---|---|
| Material Teacher | Productive struggle before instruction | Student attempts first; tutor never hands over the answer | Kapur 2008; Sinha & Kapur 2021; Bjork 1994 |
| Material Teacher | Scaffolding within the zone of proximal development, then fading | 4-step hint ladder that rises when stuck and falls when progressing | Wood, Bruner & Ross 1976; Vygotsky 1978 |
| Material Teacher | Self-explanation | A concept counts only when the student explains it in their own words (enforced in code) | Chi et al. 1994 |
| Material Teacher | Constructive and interactive engagement | Student generates ideas; tutor asks, doesn't lecture | Chi & Wylie 2014 |
| Material Teacher | Step-level tutoring | One small reasoning step per turn | VanLehn 2011 |
| Material Teacher | Worked examples, faded | At hint level 2 only: an example of a *different* problem | Sweller 1988; Renkl & Atkinson 2003 |
| Material Teacher, Evaluator, Reports | Feedback about task and process, aimed at the next step | Specific feedback; "what to think about next" | Hattie & Timperley 2007 |
| Homework Generator | Retrieval practice | Questions require recall and application, not recognition | Roediger & Karpicke 2006 |
| Homework Generator, Evaluator, Syllabus | Formative assessment and shared learning intentions | Every question tagged to a plain-language concept; results show what to teach next | Black & Wiliam 1998 |
| Profiler | Zone of proximal development | Tracks what the student does alone vs. with help | Vygotsky 1978; Wood, Bruner & Ross 1976 |
| Report Generator | Autonomy-supportive parent involvement | Parent report ends with a dinner-table conversation: open questions where the child teaches the parent, a stuck prompt, and "don't give the answer" | Pomerantz, Moorman & Litwack 2007; Patall, Cooper & Robinson 2008; Chi et al. 1994 |

## Learning support

ThinkFirst adapts **how** it teaches and assesses for students with learning needs, never **what** they have to
figure out. Every adaptation below is in [`agents/accommodations.py`](agents/accommodations.py), tagged with its source,
and injected into the Material Teacher, Homework Generator and Evaluator prompts.

## How it works

- **A teacher or parent records needs** on the student's page (*Edit learning support*): dyslexia / reading difficulty,
  ADHD / attention, dyscalculia / maths difficulty, low vision, deaf / hard of hearing, plus free-text notes
  (for example from an IEP). There is no "normal" label: a student without needs simply has no supports set.
- **Students never learn they have been tagged.** Labels, notes and the Profiler's observations appear only on teacher
  and parent views. The prompts forbid mentioning a need, and as a code-level backstop every student-visible text
  (tutor replies, feedback, the learner profile) has any sentence naming a need removed (`scrub_labels`). A test logs in
  as a tagged student and checks every page they can open.
- **The AI never diagnoses.** The Profiler may note *observed patterns with evidence* ("reasoning is right but
  arithmetic slips are frequent") for an adult to review. Those notes never switch adaptations on.
- **Universal design for everyone.** Students with no recorded need still get the UDL basics: small steps, plain
  language, more than one way in, and a choice of typed or spoken answers.
- **Accommodations remove barriers, not rigour.** Following the "interaction hypothesis" of test accommodations, an
  adaptation should remove a barrier that is not what the question measures (spelling in a science answer, an
  arithmetic slip in a reasoning question, typing instead of speaking). The concept being tested stays the same, and
  the tutor still never gives the answer.

## Adaptations and their sources

| Who | Adaptation | Source |
|---|---|---|
| Everyone | One idea at a time in small steps, checking understanding after each | Rosenshine 2012; Sweller 1988 |
| Everyone | Plain language, multiple representations, choice of how to respond (typed, spoken, example) | CAST 2024 |
| Everyone | Untimed homework, so no student is penalised for speed | Sireci et al. 2005 |
| Dyslexia | Low reading load: short paragraphs, bullets, key words in bold | Mayer & Moreno 2003; CAST 2024 |
| Dyslexia | Read-aloud (text-to-speech) of tutor replies and questions | Wood et al. 2018 |
| Dyslexia | Explicit, structured steps ("this step, then that") | Rosenshine 2012 |
| Dyslexia | Spoken answers accepted fully; spelling and grammar never penalised | Sireci et al. 2005; CAST 2024 |
| ADHD | Very short replies with exactly one question; one task per quiz item | Sweller 1988; Rosenshine 2012 |
| ADHD | Clear mini-goals with progress ("Step 2 of 4") and immediate, specific feedback | DuPaul et al. 2012 |
| ADHD | Offer a short movement break after a run of exchanges | CAST 2024 |
| Dyscalculia | Concrete, then representational, then abstract (CRA) sequence | Witzel et al. 2003 |
| Dyscalculia | Explicit, systematic instruction; student says their strategy aloud; visual representations | Gersten et al. 2009; Fuchs et al. 2021 |
| Dyscalculia | Friendly numbers unless computation is the skill; credit right reasoning despite slips | Sireci et al. 2005 |
| Low vision | Every diagram, graph or table described in words; clear headings; large text, high contrast, read-aloud | CAST 2024; Wood et al. 2018 |
| Deaf / hard of hearing | Everything works in text; oral homework can be typed; vocabulary defined in writing | CAST 2024; Gernsbacher 2015 |

**What we deliberately do not claim.** ThinkFirst offers a dyslexia-friendly font as a personal
display setting, but a controlled study of 12 students with dyslexia found that OpenDyslexic did not improve reading
rate or accuracy (Wery & Diliberto, 2017), so it is presented as a preference, not an intervention.

## Demo data

`python manage.py simulate_demo` fills the dashboards with **simulated, hand-written fixture data** (no model output, no
real students). Its transcripts illustrate the methods above: Priya (no supports set) asks for the answer and is guided
by the hint ladder and a piece of evidence; Leo gets chunked text, bold key words and read-aloud; Omar gets short steps,
progress markers and a break offer; Zoe gets every structure described in words.

## References

- Bastani, H., Bastani, O., Sungu, A., Ge, H., Kabakcı, Ö., & Mariman, R. (2025). Generative AI without guardrails can
  harm learning: Evidence from high school mathematics. *Proceedings of the National Academy of Sciences, 122*(26),
  e2422633122. https://doi.org/10.1073/pnas.2422633122
- Bjork, R. A. (1994). Memory and metamemory considerations in the training of human beings. In J. Metcalfe &
  A. Shimamura (Eds.), *Metacognition: Knowing about knowing* (pp. 185–205). MIT Press.
- Black, P., & Wiliam, D. (1998). Assessment and classroom learning. *Assessment in Education: Principles, Policy &
  Practice, 5*(1), 7–74. https://doi.org/10.1080/0969595980050102
- Chi, M. T. H., de Leeuw, N., Chiu, M.-H., & LaVancher, C. (1994). Eliciting self-explanations improves understanding.
  *Cognitive Science, 18*(3), 439–477. https://doi.org/10.1207/s15516709cog1803_3
- Chi, M. T. H., & Wylie, R. (2014). The ICAP framework: Linking cognitive engagement to active learning outcomes.
  *Educational Psychologist, 49*(4), 219–243. https://doi.org/10.1080/00461520.2014.965823
- Hattie, J., & Timperley, H. (2007). The power of feedback. *Review of Educational Research, 77*(1), 81–112.
  https://doi.org/10.3102/003465430298487
- Kapur, M. (2008). Productive failure. *Cognition and Instruction, 26*(3), 379–424.
  https://doi.org/10.1080/07370000802212669
- Patall, E. A., Cooper, H., & Robinson, J. C. (2008). Parent involvement in homework: A research synthesis. *Review of Educational Research, 78*(4), 1039–1101.
- Pomerantz, E. M., Moorman, E. A., & Litwack, S. D. (2007). The how, whom, and why of parents' involvement in children's academic lives: More is not always better. *Review of Educational Research, 77*(3), 373–410.
- Renkl, A., & Atkinson, R. K. (2003). Structuring the transition from example study to problem solving in cognitive
  skill acquisition: A cognitive load perspective. *Educational Psychologist, 38*(1), 15–22.
  https://doi.org/10.1207/S15326985EP3801_3
- Roediger, H. L., & Karpicke, J. D. (2006). Test-enhanced learning: Taking memory tests improves long-term retention.
  *Psychological Science, 17*(3), 249–255. https://doi.org/10.1111/j.1467-9280.2006.01693.x
- Sinha, T., & Kapur, M. (2021). When problem solving followed by instruction works: Evidence for productive failure.
  *Review of Educational Research, 91*(5), 761–798. https://doi.org/10.3102/00346543211019105
- VanLehn, K. (2011). The relative effectiveness of human tutoring, intelligent tutoring systems, and other tutoring
  systems. *Educational Psychologist, 46*(4), 197–221. https://doi.org/10.1080/00461520.2011.611369
- Vygotsky, L. S. (1978). *Mind in society: The development of higher psychological processes*. Harvard University Press.
- Wood, D., Bruner, J. S., & Ross, G. (1976). The role of tutoring in problem solving. *Journal of Child Psychology and
  Psychiatry, 17*(2), 89–100. https://doi.org/10.1111/j.1469-7610.1976.tb00381.x

- CAST. (2024). *Universal Design for Learning Guidelines version 3.0*. https://udlguidelines.cast.org/
- DuPaul, G. J., Eckert, T. L., & Vilardo, B. (2012). The effects of school-based interventions for attention deficit
  hyperactivity disorder: A meta-analysis 1996–2010. *School Psychology Review, 41*(4), 387–412.
  https://doi.org/10.1080/02796015.2012.12087496
- Fuchs, L. S., et al. (2021). *Assisting students struggling with mathematics: Intervention in the elementary grades*
  (WWC 2021006). Institute of Education Sciences, U.S. Department of Education.
  https://ies.ed.gov/ncee/wwc/PracticeGuide/26
- Gernsbacher, M. A. (2015). Video captions benefit everyone. *Policy Insights from the Behavioral and Brain Sciences,
  2*(1), 195–202. https://doi.org/10.1177/2372732215602130
- Gersten, R., Chard, D. J., Jayanthi, M., Baker, S. K., Morphy, P., & Flojo, J. (2009). Mathematics instruction for
  students with learning disabilities: A meta-analysis of instructional components. *Review of Educational Research,
  79*(3), 1202–1242. https://doi.org/10.3102/0034654309334431
- Mayer, R. E., & Moreno, R. (2003). Nine ways to reduce cognitive load in multimedia learning. *Educational
  Psychologist, 38*(1), 43–52. https://doi.org/10.1207/S15326985EP3801_6
- Rosenshine, B. (2012). Principles of instruction: Research-based strategies that all teachers should know.
  *American Educator, 36*(1), 12–19, 39. https://www.aft.org/sites/default/files/media/2014/ae_spring2012.pdf
- Sireci, S. G., Scarpati, S. E., & Li, S. (2005). Test accommodations for students with disabilities: An analysis of
  the interaction hypothesis. *Review of Educational Research, 75*(4), 457–490.
  https://doi.org/10.3102/00346543075004457
- Sweller, J. (1988). Cognitive load during problem solving: Effects on learning. *Cognitive Science, 12*(2), 257–285.
  https://doi.org/10.1207/s15516709cog1202_4
- Wery, J. J., & Diliberto, J. A. (2017). The effect of a specialized dyslexia font, OpenDyslexic, on reading rate and
  accuracy. *Annals of Dyslexia, 67*(2), 114–127. https://doi.org/10.1007/s11881-016-0127-1
- Witzel, B. S., Mercer, C. D., & Miller, M. D. (2003). Teaching algebra to students with learning difficulties: An
  investigation of an explicit instruction model. *Learning Disabilities Research & Practice, 18*(2), 121–131.
  https://doi.org/10.1111/1540-5826.00068
- Wood, S. G., Moxley, J. H., Tighe, E. L., & Wagner, R. K. (2018). Does use of text-to-speech and related read-aloud
  tools improve reading comprehension for students with reading disabilities? A meta-analysis. *Journal of Learning
  Disabilities, 51*(1), 73–84. https://doi.org/10.1177/0022219416688170
