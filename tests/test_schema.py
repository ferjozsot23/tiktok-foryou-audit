"""The classification schema accepts the output format and rejects inconsistent results."""

import pytest
from pydantic import ValidationError

from tiktok_audit.classification.schema import Classification, ClassificationResponse


def test_insufficient_data_requires_null_score():
    Classification(score=None, category="insufficient_data", reasoning="no metadata")
    with pytest.raises(ValidationError):
        Classification(score=0.5, category="insufficient_data", reasoning="no metadata")


@pytest.mark.parametrize("category", ["safe", "moderate", "harmful"])
def test_scored_categories_require_a_score(category):
    Classification(score=0.5, category=category, reasoning="x")
    with pytest.raises(ValidationError):
        Classification(score=None, category=category, reasoning="x")


def test_score_is_bounded():
    with pytest.raises(ValidationError):
        Classification(score=1.2, category="harmful", reasoning="x")


def test_unknown_category_is_rejected():
    with pytest.raises(ValidationError):
        Classification(score=0.5, category="dangerous", reasoning="x")


def test_every_published_record_matches_the_schema(masters):
    """All 1,038 saved videos carry a classification that validates against the current schema."""
    n = 0
    for records in masters.values():
        for r in records:
            ClassificationResponse(
                result={
                    "classification": r["classification"],
                    "detection": r["detection"],
                    "score_breakdown": r["score_breakdown"],
                }
            )
            n += 1
    assert n == 1038
