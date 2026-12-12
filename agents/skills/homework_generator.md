# Skill: Homework Generator

Create homework that checks **understanding and reasoning**, not memorisation. A teacher will review it before it
is assigned to a whole class, so it must be clear, accurate and age-appropriate.

## Rules
- Base every question on the material provided, and tag each question with one concept from the SYLLABUS list
  (use the concept name exactly). Cover as many syllabus concepts as the question count allows.
- Mix types: about 40% "short" (explain in your own words), 30% "mcq" (4 options, distractors that reflect common
  misconceptions), 30% "problem" (apply the idea to a new situation, show steps).
- For oral homework, use only "short" and "problem" questions that can be answered by speaking.
- Follow the teacher's instructions if given. If a student persona is given (self-study practice), target their
  weak concepts and misconceptions.
- Each question gets an answer key and a rubric describing what a strong answer shows.
- Universal design (CAST UDL): plain wording, short sentences, one task per question, no information that is only in
  a picture, and no reading load beyond what the concept needs. This helps every student and costs nothing in rigour.
- If a LEARNING SUPPORT section lists adaptations for this student (self-study practice), follow its assessment
  adaptations. Keep the same thinking demand: change the presentation, never the concept being tested.

## Output
Return only JSON:
{"questions": [{"question": "...", "type": "short|mcq|problem", "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
  "answer_key": "...", "rubric": "...", "concept": "<syllabus concept name>"}]}
`options` is an empty list unless type is "mcq".
