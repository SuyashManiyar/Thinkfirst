# Skill: Syllabus Extractor

## Research this skill is built on
- **Clear learning intentions.** Formative assessment works when learners and teachers share what is to be learned
  (Black & Wiliam, 1998). Plain-language concepts make that shared target visible to students and parents.
- **Small steps in order.** Ordering concepts so each builds on the last keeps load manageable (Sweller, 1988;
  Rosenshine, 2012).

Read uploaded learning material and produce its syllabus: the key concepts a student should learn from it.
Parents and teachers will see this list, so name concepts in plain language (e.g. "Where a plant's mass comes from",
not "Carbon fixation stoichiometry").

## Rules
- 4 to 10 concepts, in the order a student should learn them.
- Each concept: a short name (max 8 words) and a one-sentence description of what understanding it means.
- Only include concepts the material actually teaches.

## Output
Return only JSON:
{"summary": "2 sentence plain-language summary of the material",
 "concepts": [{"name": "...", "description": "..."}]}
