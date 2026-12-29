"""Separate proof that the hosted run finished from the owner's lookup."""

import json

import pytest

from desk.browser_report import failure
from desk.browser_research import status
from test_managed_browser import world  # noqa: F401


@pytest.mark.parametrize("verdict", ["observed", "needs_owner", "access_denied", "inconclusive"])
def test_lookup_survives_the_full_receipt_and_followup(world, verdict):  # noqa: F811
    rt, provider, client, owner = world
    text = "Example book listing." if verdict == "observed" else "No verified listing."
    provider.report = json.dumps({"lookup": verdict, "report": text})

    def post(path, key, args):
        return (
            client.post(
                "/api/assistant/" + path,
                headers={"X-Operation-Id": key, "X-Desk-Request": "1"},
                json=args,
            )
            .raise_for_status()
            .json()
        )

    preview = post(
        "messages",
        "check",
        {"message": "Open https://books.toscrape.com/ and compare public prices"},
    )
    pid = preview["proposal"]["id"]
    assert not provider.calls
    job = post(f"proposals/{pid}/decisions", "allow", {"action": "confirm", "share_screen": True})[
        "job"
    ]
    rt.jobs.run_one()
    done = rt.jobs.detail(job["id"], review=True)
    outcome = done["result"]
    assert outcome["verified"] and outcome["readback"]["session_deletion_confirmed"]
    assert outcome["readback"]["report"] == text
    assert outcome.get("query_failure") == (None if verdict == "observed" else verdict)
    created = [b for m, p, b in provider.calls if m == "POST" and p.endswith("/sessions")]
    assert len(created) == 1
    assert set(created[0]["agent"]["text"]["format"]["schema"]["required"]) == {"lookup", "report"}
    report = status(rt, {"proposal_id": pid})
    assert report["record_verified"] == (verdict == "observed")
    assert not report["goal_completed"] and not report["transaction_confirmed"]
    assert len([1 for m, p, b in provider.calls if m == "POST" and p.endswith("/sessions")]) == 1


@pytest.mark.parametrize(
    ("text", "problem"),
    [
        ("Access Denied. I wasn't able to load any prices.", "access_denied"),
        ("HTTP 403", "access_denied"),
        ("页面访问被拒，未能确认是否有房。", "access_denied"),
        ("网站有人机验证，无法读取商品。", "needs_owner"),
        ("The page timed out. I couldn't verify stock.", "inconclusive"),
        ("The listing shows no vacancies.", None),
        ("The article explains common causes of access denied errors.", None),
    ],
)
def test_earlier_reports(text, problem):
    assert failure({"quality": "not_goal_completion", "readback": {"report": text}}) == problem
