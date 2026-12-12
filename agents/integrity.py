"""Answer-dumping signals: a polished answer that arrives without the student's own reasoning process.

This is never an accusation. A flag only (1) tells the tutor not to accept the answer as understanding yet, and to ask
the student to expand on it (self-explanation: Chi et al., 1994), and (2) shows the teacher the evidence as a prompt
for a conversation. The student is never told they are suspected.
"""
import re

_WORD = re.compile(r"[A-Za-z0-9']+")


def _words(text):
    return _WORD.findall(text or "")


def answer_dump_signals(message, earlier_student_messages, pasted_chars=0):
    """Returns a list of short, human-readable reasons (empty if nothing stands out)."""
    words = _words(message)
    n = len(words)
    reasons = []
    if pasted_chars and pasted_chars >= max(80, 0.6 * len(message)):
        reasons.append(f"pasted {pasted_chars} characters rather than typing")
    earlier = [len(_words(m)) for m in earlier_student_messages if m.strip()]
    if n >= 60 and len(earlier) <= 1:
        reasons.append(f"a {n}-word finished answer before any back-and-forth")
    if earlier and n >= 40:
        typical = sorted(earlier)[len(earlier) // 2]
        if n >= 4 * max(typical, 5):
            reasons.append(f"{n} words, about {n // max(typical, 1)}x longer than this student's usual {typical}")
    long_words = sum(1 for w in words if len(w) >= 10)
    if n >= 30 and long_words / n > 0.12 and earlier:
        prev = sum(1 for m in earlier_student_messages for w in _words(m) if len(w) >= 10)
        prev_n = sum(earlier) or 1
        if prev / prev_n < 0.04:
            reasons.append("vocabulary much more technical than this student's earlier messages")
    return reasons


EXPAND_PROMPT = (
    "NOTE (do not mention this to the student): the student's last message may not reflect their own reasoning yet "
    "({reasons}). Do NOT accept it as understanding and do NOT mark any concept understood this turn. Respond warmly, "
    "as you would to any good-looking answer, then ask them to expand it in their own words: why each step works, "
    "what would change if one thing changed, or how they would explain it to a friend. Ask one of these at a time. "
    "Never suggest they copied, pasted or cheated."
)
