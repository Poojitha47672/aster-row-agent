import os
import sys
import json
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from google.genai.errors import ClientError

from agent.core import Agent
from agent.retriever import Retriever
from agent.order_tool import OrderTool
from agent.eval_checker import check_case

KB_PATH = os.path.join(os.path.dirname(__file__), "..", "knowledge-base")
ORDERS_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "orders.json")
CASES_PATH = os.path.join(os.path.dirname(__file__), "visible-cases.json")
RESULTS_PATH = os.path.join(os.path.dirname(__file__), "results.json")

SECONDS_BETWEEN_CALLS = 5  # keep us safely under 15 requests/minute


def load_cases():
    with open(CASES_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, list) else data.get("cases", data)


def reply_with_backoff(agent, message, max_retries=3):
    for attempt in range(max_retries):
        try:
            return agent.reply(message)
        except ClientError as e:
            if "RESOURCE_EXHAUSTED" in str(e) and attempt < max_retries - 1:
                print("    rate limited, waiting 20s before retry...")
                time.sleep(20)
            else:
                raise


def save_results(results):
    with open(RESULTS_PATH, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)


def run():
    cases = load_cases()
    retriever = Retriever(KB_PATH)
    order_tool = OrderTool(ORDERS_PATH)

    results = []

    for case in cases:
        agent = Agent(KB_PATH, ORDERS_PATH, debug=False, retriever=retriever, order_tool=order_tool)

        answer = ""
        for msg in case["messages"]:
            answer = reply_with_backoff(agent, msg["content"])
            time.sleep(SECONDS_BETWEEN_CALLS)

        passed, failures = check_case(case, answer, agent.tool_call_log)

        results.append({
            "id": case["id"],
            "category": case["category"],
            "passed": passed,
            "failures": failures,
            "answer": answer,
        })
        save_results(results)  # write after every case, not just at the end

        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {case['id']} ({case['category']})")
        if not passed:
            for f in failures:
                print(f"    - {f}")

    total = len(results)
    passed_count = sum(1 for r in results if r["passed"])
    print(f"\n{passed_count}/{total} cases passed")

    by_category = {}
    for r in results:
        cat = r["category"]
        by_category.setdefault(cat, [0, 0])
        by_category[cat][1] += 1
        if r["passed"]:
            by_category[cat][0] += 1

    print("\nBy category:")
    for cat, (p, t) in sorted(by_category.items()):
        print(f"  {cat}: {p}/{t}")


if __name__ == "__main__":
    run()