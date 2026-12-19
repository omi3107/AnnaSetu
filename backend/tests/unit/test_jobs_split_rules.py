"""Split duty for an Indivisible Dish (jobs-tracking 07; criterion 12; D74, D79, D89)."""

from annasetu.domain.jobs import split_duty

DISHES = [{"dishId": "kheer", "indivisible": True}, {"dishId": "dal", "indivisible": False}]


def share(sid, state="ACCEPTED", kheer=0.75):
    return {
        "shareId": sid,
        "state": state,
        "dishes": [
            {"dishId": "kheer", "ratio": kheer, "indivisible": True},
            {"dishId": "dal", "ratio": 0.5},
        ],
    }


def job(jid, sid, state="ASSIGNED", **extra):
    return {"jobId": jid, "shareId": sid, "state": state, **extra}


TWO = [share("s1", kheer=0.75), share("s2", kheer=0.25)]


def test_one_share_needs_no_split():
    d = split_duty(DISHES, [share("s1", kheer=1.0)], [job("j1", "s1")], "j1")
    assert not d.applies and not d.duty


def test_no_indivisible_dish_needs_no_split():
    d = split_duty(
        [{"dishId": "dal", "indivisible": False}], TWO, [job("j1", "s1"), job("j2", "s2")], "j1"
    )
    assert not d.applies


def test_first_volunteer_has_duty_and_sees_ratios():
    jobs = [job("j1", "s1"), job("j2", "s2")]
    d = split_duty(DISHES, TWO, jobs, "j1")
    assert d.applies and d.duty and d.done_by is None
    assert d.dish_ids == ("kheer",)
    assert d.ratios == {"s1": {"kheer": 0.75}, "s2": {"kheer": 0.25}}
    assert d.my_ratios == {"kheer": 0.75}
    assert split_duty(DISHES, TWO, jobs, "j2").duty  # anyone may be first until proof exists


def test_after_proof_later_volunteers_have_no_duty_and_see_who_split():
    jobs = [job("j1", "s1", splitProofKey="jobs/j1/SPLIT_PROOF/p.jpg"), job("j2", "s2")]
    d = split_duty(DISHES, TWO, jobs, "j2")
    assert d.applies and not d.duty and d.done_by == "j1"
    assert d.my_ratios == {"kheer": 0.25}


def test_cannot_photograph_reason_also_completes_the_duty():
    jobs = [job("j1", "s1", cannotPhotographReason="Camera broken"), job("j2", "s2")]
    assert not split_duty(DISHES, TWO, jobs, "j2").duty


def test_offered_or_cancelled_shares_do_not_count():
    shares = [share("s1"), share("s2", state="CANCELLED")]
    assert not split_duty(DISHES, shares, [job("j1", "s1")], "j1").applies
