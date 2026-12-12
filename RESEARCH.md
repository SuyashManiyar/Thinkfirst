# Research behind ThinkFirst's learning support

ThinkFirst adapts **how** it teaches and assesses for students with learning needs, never **what** they have to
figure out. Every adaptation below is in [`agents/accommodations.py`](agents/accommodations.py), tagged with its source,
and injected into the Material Teacher, Homework Generator and Evaluator prompts.

## How it works

- **A teacher or parent records needs** on the student's page (*Edit learning support*): dyslexia / reading difficulty,
  ADHD / attention, dyscalculia / maths difficulty, low vision, deaf / hard of hearing, plus free-text notes
  (for example from an IEP). Students cannot set or see these labels.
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
| Dyslexia | Explicit, structured steps ("this step, then that") | Rosenshine 2012; Lyon et al. 2003 |
| Dyslexia | Spoken answers accepted fully; spelling and grammar never penalised | Sireci et al. 2005; CAST 2024 |
| ADHD | Very short replies with exactly one question; one task per quiz item | Sweller 1988; Rosenshine 2012 |
| ADHD | Clear mini-goals with progress ("Step 2 of 4") and immediate, specific feedback | DuPaul et al. 2012 |
| ADHD | Offer a short movement break after a run of exchanges | CAST 2024 |
| Dyscalculia | Concrete, then representational, then abstract (CRA) sequence | Witzel et al. 2003 |
| Dyscalculia | Explicit, systematic instruction; student says their strategy aloud; visual representations | Gersten et al. 2009; Fuchs et al. 2021 |
| Dyscalculia | Friendly numbers unless computation is the skill; credit right reasoning despite slips | Fuchs et al. 2021; Sireci et al. 2005 |
| Low vision | Every diagram, graph or table described in words; clear headings; large text, high contrast, read-aloud | CAST 2024; Wood et al. 2018 |
| Deaf / hard of hearing | Everything works in text; oral homework can be typed; vocabulary defined in writing | CAST 2024; Gernsbacher 2015 |

**What we deliberately do not claim.** ThinkFirst offers a dyslexia-friendly font because some students prefer it,
but controlled research finds no reading benefit from such fonts (Wery & Diliberto, 2017), so it is presented as a
preference, not an intervention.

## References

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
  79*(3), 1202–1242. https://www.jstor.org/stable/40469093
- Lyon, G. R., Shaywitz, S. E., & Shaywitz, B. A. (2003). A definition of dyslexia. *Annals of Dyslexia, 53*, 1–14.
  https://doi.org/10.1007/s11881-003-0001-9
- Mayer, R. E., & Moreno, R. (2003). Nine ways to reduce cognitive load in multimedia learning. *Educational
  Psychologist, 38*(1), 43–52. https://doi.org/10.1207/S15326985EP3801_6
- Rosenshine, B. (2012). Principles of instruction: Research-based strategies that all teachers should know.
  *American Educator, 36*(1), 12–19, 39. https://www.aft.org/sites/default/files/media/2014/ae_spring2012.pdf
- Sireci, S. G., Scarpati, S. E., & Li, S. (2005). Test accommodations for students with disabilities: An analysis of
  the interaction hypothesis. *Review of Educational Research, 75*(4), 457–490.
  Earlier version: https://nceo.umn.edu/docs/onlinepubs/testaccommlitreview.pdf
- Sweller, J. (1988). Cognitive load during problem solving: Effects on learning. *Cognitive Science, 12*(2), 257–285.
  https://doi.org/10.1207/s15516709cog1202_4
- Wery, J. J., & Diliberto, J. A. (2017). The effect of a specialized dyslexia font, OpenDyslexic, on reading rate and
  accuracy. *Annals of Dyslexia, 67*(2), 114–127. https://doi.org/10.1007/s11881-016-0127-1
- Witzel, B. S., Mercer, C. D., & Miller, M. D. (2003). Teaching algebra to students with learning difficulties: An
  investigation of an explicit instruction model. *Learning Disabilities Research & Practice, 18*(2), 121–131.
  https://www.ovid.com/journals/ldrap/abstract/00012204-200301820-00011~teaching-algebra-to-students-with-learning-difficulties-an
- Wood, S. G., Moxley, J. H., Tighe, E. L., & Wagner, R. K. (2018). Does use of text-to-speech and related read-aloud
  tools improve reading comprehension for students with reading disabilities? A meta-analysis. *Journal of Learning
  Disabilities, 51*(1), 73–84. https://doi.org/10.1177/0022219416688170
