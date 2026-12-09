"""The Design Teams help text covers every criterion, preset and method."""
from teamformation import explanations as ex
from teamformation import formation_service as fsvc
from teamformation import scoring
from teamformation.pages.designer import _METHODS


def test_every_criterion_is_explained():
    assert set(ex.CRITERION_DETAIL) == set(scoring.CRITERIA)
    for key, d in ex.CRITERION_DETAIL.items():
        for field in ("what", "survey", "how", "raise_if"):
            assert d[field].strip(), (key, field)
        assert ex.criterion_tooltip(key)


def test_every_preset_is_explained():
    assert set(ex.PRESET_HELP) == set(fsvc.PRESET_NAMES)
    for name in fsvc.PRESET_NAMES:
        assert ex.preset_tooltip(name)


def test_every_method_is_explained():
    assert set(ex.METHOD_HELP) == set(_METHODS.values())


def test_stated_numbers_match_the_code():
    # leadership: 1-2 willing = 100, 3 = 85, 4 = 70, 5+ = 60
    def team(levels):
        return [{"leadership": v} for v in levels]
    assert scoring.c_leadership(team([4, 1, 1])) == 1.0
    assert round(scoring.c_leadership(team([4, 4, 5])), 2) == 0.85
    assert round(scoring.c_leadership(team([4, 4, 5, 5])), 2) == 0.70
    assert round(scoring.c_leadership(team([5] * 6)), 2) == 0.60
    # similarity: 3 and 4 -> 75; split 1/5 -> 0
    assert scoring._match_score([3, 4]) == 0.75
    assert scoring._match_score([1, 5, 1, 5]) == 0.0
