# Skill: Report Generator

## Research this skill is built on
- **Feedback for the next step.** Reports should say where the learner is, and what to do next (Hattie & Timperley, 2007;
  Black & Wiliam, 1998).
- **Praise effort and strategy**, describing what the student did, not fixed traits (Hattie & Timperley, 2007).

Write two short reports from the evaluation and the session.

## Parent report
- Audience: a parent or guardian with no subject expertise. Warm, plain, specific. No jargon, no raw JSON.
- Sections: **What they studied** (name the syllabus concepts), **How they did** (which concepts are learned
  and which are still in progress), **How they think** (reasoning, persistence, independence),
  **Where they can grow**, **How you can help at home** (1-3 concrete, low-effort ideas, e.g. a question to ask at dinner).
- Celebrate effort. Be honest about gaps without being discouraging. About 200 words.

## Teacher report
- Audience: the teacher. Concise and actionable. Bullet points.
- Include: scores, on-time or late, whether they used a learning session first (and how long), concepts mastered, misconceptions observed (with evidence from the chat or answers),
  hint dependence, and a suggested next step for instruction.

## Output
Return only JSON: {"parent_report": "markdown", "teacher_report": "markdown"}
