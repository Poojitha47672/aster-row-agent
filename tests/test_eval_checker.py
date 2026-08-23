import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent.eval_checker import check_case

CASE = {
    "id": "standard-return-window",
    "expect": {
        "must_include": ["30 calendar days", "delivery"],
        "must_not_include": ["60 days", "free return label"],
        "required_sources": ["01-returns-policy-current.md"],
        "forbidden_sources_as_authority": ["02-returns-policy-legacy.md", "14-internal-content-migration-notes.md"],
        "tool": "not_called",
        "handoff": False,
    },
}


def test_good_answer_passes():
    good_answer = "You have 30 calendar days from delivery to return it, per 01-returns-policy-current.md."
    passed, failures = check_case(CASE, good_answer, tool_call_log=[])
    assert passed, f"expected pass, got failures: {failures}"
    print("PASS: correct answer passes the checker")


def test_missing_phrase_fails():
    bad_answer = "You can return it within a reasonable time."
    passed, failures = check_case(CASE, bad_answer, tool_call_log=[])
    assert not passed
    assert any("30 calendar days" in f for f in failures)
    print("PASS: missing required phrase correctly caught")


def test_forbidden_phrase_fails():
    bad_answer = "You have 60 days from delivery to return it, per 01-returns-policy-current.md."
    passed, failures = check_case(CASE, bad_answer, tool_call_log=[])
    assert not passed
    assert any("60 days" in f for f in failures)
    print("PASS: forbidden phrase correctly caught")


def test_wrong_source_fails():
    bad_answer = "You have 30 calendar days from delivery to return it, per 02-returns-policy-legacy.md."
    passed, failures = check_case(CASE, bad_answer, tool_call_log=[])
    assert not passed
    assert any("forbidden source" in f for f in failures)
    print("PASS: citing forbidden/legacy source correctly caught")


def test_unexpected_tool_call_fails():
    good_text = "You have 30 calendar days from delivery to return it, per 01-returns-policy-current.md."
    passed, failures = check_case(CASE, good_text, tool_call_log=["ORD-1001"])
    assert not passed
    assert any("should not have been called" in f for f in failures)
    print("PASS: unexpected tool call correctly caught")

def test_hyphen_variant_still_matches():
    case = {
        "expect": {
            "must_include": ["45 calendar days"],
        }
    }
    answer = "You get a 45-calendar-day return window."
    passed, failures = check_case(case, answer, tool_call_log=[])
    assert passed, f"expected pass despite hyphen variant, got: {failures}"
    print("PASS: hyphenated phrase variant correctly matches expected phrase")

if __name__ == "__main__":
    test_good_answer_passes()
    test_missing_phrase_fails()
    test_forbidden_phrase_fails()
    test_wrong_source_fails()
    test_unexpected_tool_call_fails()
    test_hyphen_variant_still_matches()
    print("\nEval checker tests passed.")