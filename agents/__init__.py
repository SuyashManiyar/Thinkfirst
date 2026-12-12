"""ThinkFirst agent team.

harness.py      Agent base class: loads a skill file, builds context, calls the LLM, logs the run.
llm.py          Provider-agnostic LLM client (any OpenAI-compatible API) with offline mock mode.
retrieval.py    Splits uploaded material into chunks and finds the relevant ones per turn.
team.py         The agents: Teacher, QuizGenerator, Evaluator, ReportGenerator, Profiler.
orchestrator.py The workflow that moves a study session through learn -> quiz -> evaluate -> report.
skills/         One Markdown skill file per agent (its system prompt). Edit these to change behaviour.
"""
