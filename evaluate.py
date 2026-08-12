import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from app.agent import extract_order_id, run
from app.rag import search
from app.session import chat


CASES_PATH = Path(__file__).parent / "evals" / "cases.json"


def evaluate(cases=None):
    cases = cases or json.loads(CASES_PATH.read_text(encoding="utf-8"))
    scores = Counter()
    failures = []
    fake_rag = lambda _: {"answer": "policy", "sources": [], "total_tokens": 0}

    with tempfile.TemporaryDirectory() as directory:
        session_db = Path(directory) / "sessions.db"
        for index, case in enumerate(cases, 1):
            kind = case["type"]
            scores[f"{kind}_total"] += 1

            if kind == "route":
                actual = run(case["input"], rag_fn=fake_rag)["route"]
            elif kind == "order_id":
                actual = extract_order_id(case["input"])
            elif kind == "retrieval":
                matches = search(case["input"])
                actual = matches[0]["title"] if matches else None
            else:
                session_id = f"eval-{index}"
                result = None
                for message in case["turns"]:
                    result = chat(session_id, message, agent_fn=lambda text: run(text, rag_fn=fake_rag), path=session_db)
                expected = case["expected"]
                actual = {"resumed": result["resumed"], "route": result["route"]}
                if expected.get("order_id"):
                    steps = result.get("steps", [])
                    actual["order_id"] = (
                        steps[0].get("result", {}).get("order_id") if steps else None
                    )

            if actual == case["expected"]:
                scores[f"{kind}_passed"] += 1
            else:
                failures.append({"case": index, "type": kind, "expected": case["expected"], "actual": actual})

    metrics = {
        kind: round(scores[f"{kind}_passed"] / scores[f"{kind}_total"], 3)
        for kind in ("route", "order_id", "session", "retrieval")
    }
    metrics["overall"] = round((len(cases) - len(failures)) / len(cases), 3)
    return {"cases": len(cases), "metrics": metrics, "failures": failures}


if __name__ == "__main__":
    report = evaluate()
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["failures"]:
        sys.exit(1)
