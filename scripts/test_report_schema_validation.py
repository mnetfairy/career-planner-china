import math

import pytest

from report_generator import _validate_report_data


def valid_payload():
    return {
        "nickname": "Test",
        "stage": "S2",
        "ai_guide": {"skills": "analysis", "tools": "tool", "cert": "cert"},
        "actions": {"today": "today"},
        "recommendations": [{"title": "Analyst", "score": 4, "reason": "good"}],
    }


def test_valid_payload_is_accepted():
    _validate_report_data(valid_payload())


@pytest.mark.parametrize("payload", [[], "text", None])
def test_rejects_non_object_root(payload):
    with pytest.raises(ValueError):
        _validate_report_data(payload)


@pytest.mark.parametrize("score", [0, 6, float("nan"), float("inf"), True, "5"])
def test_rejects_invalid_recommendation_score(score):
    payload = valid_payload()
    payload["recommendations"][0]["score"] = score
    with pytest.raises(ValueError, match="score"):
        _validate_report_data(payload)


def test_rejects_more_than_ten_recommendations():
    payload = valid_payload()
    payload["recommendations"] = [{"score": 4} for _ in range(11)]
    with pytest.raises(ValueError, match="最多允许"):
        _validate_report_data(payload)


def test_rejects_unbounded_text_field():
    payload = valid_payload()
    payload["nickname"] = "x" * 8001
    with pytest.raises(ValueError, match="字符限制"):
        _validate_report_data(payload)
