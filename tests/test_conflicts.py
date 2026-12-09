"""Serious prior conflicts reported on the survey are hard do-not-pairs
unless the instructor overrides the pair."""
from teamformation import conflicts as cr
from teamformation import scoring
from teamformation.ingest import name_key
from teamformation.optimizer import generate
from teamformation.pages.finalize import _hard_violations
from teamformation.scoring import default_weights
from tests.synthetic import cohort


def _report(students, i, j, text="We had a serious falling-out last term."):
    students[i]["has_concern"] = True
    students[i]["concern_student"] = students[j]["name"]
    students[i]["concern_text"] = text


def _together(res, a, b):
    ka, kb = name_key(a), name_key(b)
    return any(ka in keys and kb in keys
               for keys in ([name_key(m["name"]) for m in t] for t in res.teams))


def _identical_cohort(n):
    """Everyone identical, so the score has no reason to separate anyone —
    only the hard rule can."""
    students = cohort(n)
    for s in students:
        s.update(skills={k: 3 for k in s["skills"]}, effort=3, pace=3,
                 response_time=3, leadership=4, major="Management",
                 meeting_format=3, subject_exp=3, work_exp=3)
    return students


def test_reported_conflict_is_never_placed_together():
    for seed in range(1, 9):
        students = _identical_cohort(16)
        _report(students, 0, 1)
        _report(students, 2, 3)
        for method in ("linear", "hill", "greedy", "random"):
            res = generate(students, default_weights(), size=4, seed=seed,
                           iterations=1500, method=method)
            assert not _together(res, students[0]["name"], students[1]["name"]), (seed, method)
            assert not _together(res, students[2]["name"], students[3]["name"]), (seed, method)
            assert res.meta["violations"] == 0


def test_conflict_holds_even_with_two_teams_and_heavy_pull():
    # Only two teams: half of all placements would put them together by chance,
    # and the preferred-teammate weight actively pulls them together.
    students = _identical_cohort(8)
    _report(students, 0, 1)
    students[0]["preferred_teammate"] = students[1]["name"]
    students[1]["preferred_teammate"] = students[0]["name"]
    w = default_weights(); w["preferred"] = 5
    for seed in range(1, 21):
        res = generate(students, w, num_teams=2, seed=seed, iterations=800)
        assert not _together(res, students[0]["name"], students[1]["name"])


def test_override_lets_the_pair_be_placed_together():
    students = _identical_cohort(8)
    _report(students, 0, 1)
    students[0]["preferred_teammate"] = students[1]["name"]
    students[1]["preferred_teammate"] = students[0]["name"]
    w = {k: 0 for k in default_weights()}; w["preferred"] = 5
    res = generate(students, w, num_teams=2, seed=4, iterations=2000,
                   conflict_overrides=[[students[1]["name"], students[0]["name"]]])
    assert _together(res, students[0]["name"], students[1]["name"])


def test_regenerate_repairs_a_conflict_in_the_starting_teams():
    students = _identical_cohort(12)
    _report(students, 0, 1)
    start = [students[0:4], students[4:8], students[8:12]]   # 0 and 1 together
    res = generate(students, default_weights(), initial_teams=start, seed=3,
                   iterations=500)
    assert not _together(res, students[0]["name"], students[1]["name"])
    assert res.meta["violations"] == 0
    assert sorted(len(t) for t in res.teams) == [4, 4, 4]


def test_locked_team_with_conflict_is_reported_not_broken():
    students = _identical_cohort(12)
    _report(students, 0, 1)
    start = [students[0:4], students[4:8], students[8:12]]
    res = generate(students, default_weights(), initial_teams=start, locked_teams=[0],
                   seed=3, iterations=200)
    assert [m["name"] for m in res.teams[0]] == [m["name"] for m in start[0]]
    assert res.meta["violations"] == 1


def test_mutual_reports_make_one_pair_and_unnamed_reports_are_listed():
    students = cohort(6)
    _report(students, 0, 1)
    _report(students, 1, 0)
    students[2]["has_concern"] = True            # names nobody
    students[3]["has_concern"] = True
    students[3]["concern_student"] = "Someone Dropped"
    reports = cr.reported_conflicts(students)
    assert len(reports) == 4
    assert len(cr.blocking_pairs(students)) == 1
    assert sum(1 for r in reports if r["key"] is None) == 2


def test_effective_cannot_pairs_merges_without_duplicates():
    students = cohort(6)
    _report(students, 0, 1)
    manual = [[students[1]["name"], students[0]["name"]], [students[2]["name"],
                                                           students[3]["name"]]]
    out = cr.effective_cannot_pairs(manual, students)
    assert len(out) == 2
    assert len(cr.effective_cannot_pairs([], students, honor_conflicts=False)) == 0


def test_must_pair_chain_clash_is_detected():
    students = cohort(6)
    _report(students, 0, 2)
    must = [[students[0]["name"], students[1]["name"]],
            [students[1]["name"], students[2]["name"]]]
    assert cr.must_pair_clashes(must, students) == [[students[0]["name"],
                                                     students[2]["name"]]]
    assert cr.must_pair_clashes(must, students,
                                [[students[0]["name"], students[2]["name"]]]) == []


def test_warnings_and_finalize_flag_a_manual_conflict_placement():
    students = cohort(8)
    _report(students, 0, 1)
    teams = [students[:4], students[4:]]
    parsed = [scoring.parse_student(m) for m in teams[0]]
    warns = scoring.team_warnings(parsed, "Team 1",
                                  conflict_pairs=cr.blocking_keys(students))
    assert any(w.startswith("⛔") and "serious prior conflict" in w for w in warns)

    design = {"teams": teams, "names": ["Team 1", "Team 2"]}
    problems = _hard_violations(design, {"cannot_pairs": [], "must_pairs": []})
    assert any("serious prior conflict" in p for p in problems)

    ov = [[students[0]["name"], students[1]["name"]]]
    assert not _hard_violations(design, {"cannot_pairs": [], "must_pairs": [],
                                         "conflict_overrides": ov})
    warns = scoring.team_warnings(parsed, "Team 1",
                                  overridden_pairs=cr.overridden_keys(students, ov))
    assert any(w.startswith("ℹ️") for w in warns)
    assert not any(w.startswith("⛔") for w in warns)


def test_conflict_text_never_reaches_finalized_records():
    from teamformation import formation_service as fsvc
    students = cohort(4)
    _report(students, 0, 1, text="CONFIDENTIAL-DETAIL")
    recs = fsvc.teams_to_records([students])
    assert "CONFIDENTIAL-DETAIL" not in repr(recs)
    assert "concern" not in repr(recs)
