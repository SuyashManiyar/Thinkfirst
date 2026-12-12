"""Agent harness: every agent = a skill file (system prompt) + context builder + output contract."""
import json
import time
from pathlib import Path

from django.conf import settings

from .llm import LLMError, llm_client, parse_json

SKILLS_DIR = Path(__file__).parent / "skills"


def load_skill(name):
    shared = (SKILLS_DIR / "_principles.md").read_text()
    own = (SKILLS_DIR / f"{name}.md").read_text()
    return f"{shared}\n\n---\n\n{own}"


class Agent:
    name = "agent"
    skill = None  # filename in skills/ without .md
    returns_json = False
    temperature = None

    def __init__(self, session=None, submission=None):
        self.session = session
        self.submission = submission
        self.client = llm_client()

    # Subclasses implement these two.
    def build_user_prompt(self, **ctx):
        raise NotImplementedError

    def mock(self, **ctx):
        raise NotImplementedError

    def extra_messages(self, **ctx):
        """Optional prior turns placed between the system prompt and the user prompt."""
        return []

    def run(self, **ctx):
        start = time.time()
        user_prompt = self.build_user_prompt(**ctx)
        mocked = self.client.mock
        if not mocked:
            try:
                result, raw = self._live(ctx, user_prompt)
            except LLMError:
                if not getattr(settings, "LLM_FALLBACK_TO_MOCK", True):
                    raise
                mocked = True  # provider down or over quota: keep the app usable with the offline agent
        if mocked:
            result = self.mock(**ctx)
            raw = json.dumps(result) if self.returns_json else result
        self._log(user_prompt, raw, int((time.time() - start) * 1000), mocked)
        return result

    def _live(self, ctx, user_prompt):
        system = load_skill(self.skill)
        history = fit_budget(self.extra_messages(**ctx), budget_tokens(system + user_prompt))
        messages = [{"role": "system", "content": system}, *history, {"role": "user", "content": user_prompt}]
        raw = self.client.chat(messages, temperature=self.temperature)
        if self.returns_json:
            try:
                result = parse_json(raw)
            except LLMError:
                # One repair attempt: ask the model to fix its own output.
                messages += [
                    {"role": "assistant", "content": raw},
                    {"role": "user", "content": "That was not valid JSON. Reply with only the JSON object."},
                ]
                raw = self.client.chat(messages, temperature=0)
                result = parse_json(raw)
        else:
            result = raw
        return result, raw

    def _log(self, prompt, output, ms, mocked=None):
        from core.models import AgentRun

        AgentRun.objects.create(
            session=self.session,
            submission=self.submission,
            agent=self.name,
            input_summary=prompt[:2000],
            output=str(output)[:4000],
            mocked=self.client.mock if mocked is None else mocked,
            duration_ms=ms,
        )


def estimate_tokens(text):
    return len(text) // 4 + 1  # good-enough heuristic for budgeting


def budget_tokens(fixed_text):
    from django.conf import settings

    return max(500, settings.LLM_CONTEXT_BUDGET - estimate_tokens(fixed_text))


def fit_budget(history, budget):
    """Keep the most recent messages that fit in the token budget."""
    kept, used = [], 0
    for m in reversed(history):
        t = estimate_tokens(m["content"])
        if used + t > budget:
            break
        kept.append(m)
        used += t
    return list(reversed(kept))


def persona_block(persona):
    from .accommodations import support_block

    return ("STUDENT PERSONA (what we know about this learner):\n" + json.dumps(persona.as_context(), indent=2)
            + "\n\n" + support_block(persona.student))
