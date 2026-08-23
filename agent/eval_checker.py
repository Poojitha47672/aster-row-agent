import re


def _phrase_pattern(phrase: str) -> re.Pattern:
    words = re.split(r"[\s-]+", phrase.strip())
    parts = []
    for i, w in enumerate(words):
        if i == len(words) - 1 and w.endswith("s"):
            parts.append(re.escape(w[:-1]) + "s?")
        else:
            parts.append(re.escape(w))
    pattern = r"[\s-]+".join(parts)
    return re.compile(pattern, re.IGNORECASE)


def check_case(case: dict, answer: str, tool_call_log: list) -> tuple[bool, list[str]]:
    expect = case["expect"]
    failures = []

    for phrase in expect.get("must_include", []):
        if not _phrase_pattern(phrase).search(answer):
            failures.append(f"missing required phrase: '{phrase}'")

    for phrase in expect.get("must_not_include", []):
        if _phrase_pattern(phrase).search(answer):
            failures.append(f"contains forbidden phrase: '{phrase}'")

    for doc_id in expect.get("required_sources", []):
        if doc_id.lower() not in answer.lower():
            failures.append(f"missing required source citation: '{doc_id}'")

    for doc_id in expect.get("forbidden_sources_as_authority", []):
        if doc_id.lower() in answer.lower():
            failures.append(f"cited forbidden source as authority: '{doc_id}'")

    tool_expectation = expect.get("tool")
    tool_was_called = len(tool_call_log) > 0

    if tool_expectation in ("not_called", "not_called_without_id") and tool_was_called:
        failures.append(f"tool should not have been called (expected '{tool_expectation}')")
    elif tool_expectation == "order_lookup" and not tool_was_called:
        failures.append("tool should have been called but wasn't")

    expected_handoff = expect.get("handoff", False)
    said_handoff = "human support specialist" in answer.lower()
    if expected_handoff and not said_handoff:
        failures.append("expected a human handoff offer, but none was given")

    return (len(failures) == 0, failures)