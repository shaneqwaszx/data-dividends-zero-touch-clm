"""G-6 Q1: steer the model away from quotation marks the guard must remove.

Run 1855f023 (basis a6ef34be) failed G-6 at 0.60 (3 of 5 sentences kept). P01#1 kept every
sentence; P02#0 lost one as ``invented_label`` and one as ``unsupported_value``. The harness keeps
no answer text; an offline probe showed that GPT-OSS's habit of putting application terms in
quotation marks ("provisional UBO candidate", "Not determined") gives ``invented_label``, and
that RULES 3 and 4 themselves showed quoted examples to copy.

The guard rule is correct and unchanged: a quoted phrase that the case facts do not hold is an
invented label (it stops invented screen and button names). Q1 changes the RULES only: quotation
marks just to copy a label or value exactly as the EVIDENCE writes it, and RULES 3 and 4 show
their examples without quotation marks. The answers below are SYNTHETIC, replayed through the
real qualification path (mock OpenRouter API, privacy boundary, copilot guard, G-6 gate). No
network, no paid call, no real key.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from ai_assistant import copilot, model_qualification
from tests.test_g6_guard_reasons import OWNERS, REGISTRY, SYNTHETIC, _qualify

NO_OWNERSHIP = {"ownership": {"available": False, "note": "No ownership analysis is available."}}
P01_KEPT = SYNTHETIC["plain"][REGISTRY]

QUOTED_TERMS = (
    'No one is listed as a "provisional UBO candidate".',
    "The UBO status is “Not determined”.",
    "The UBOs are 'not yet identified'.",
    'Ownership is shown as "X holds N% of Y" once the register is uploaded.',
)


def _rule(number: int) -> str:
    return copilot.RULES.split(f"\n{number}. ")[1].split(f"\n{number + 1}. ")[0]


def test_rules_ask_for_quotation_marks_only_around_evidence_labels() -> None:
    assert (
        "Use quotation marks only to copy a label or value exactly as the EVIDENCE writes it; "
        "never put a term, a summary or an example in quotation marks." in _rule(2)
    )
    # RULES 3 and 4 no longer show a quoted example for the model to copy.
    for number in (3, 4):
        assert not re.search('["“”]', _rule(number)), number
    assert "(X holds N% of Y)" in _rule(4)
    assert "(for example: this suggests)" in _rule(3)
    # The steering of G-6 R1/R4 (test_g6_line_steering.py) is unchanged.
    assert "not even one from KNOWLEDGE" in _rule(4)
    assert "not even to deny it" in _rule(7)


@pytest.mark.parametrize("sentence", QUOTED_TERMS)
def test_the_invented_label_rule_is_unchanged(sentence: str) -> None:
    assert copilot.check_answer(sentence, NO_OWNERSHIP).left_out == ["invented_label"]
    unquoted = re.sub("[\"“”']", "", sentence)
    check = copilot.check_answer(unquoted, NO_OWNERSHIP)
    assert (check.kept, check.left_out) == (1, [])


def test_a_label_the_evidence_writes_may_still_be_quoted() -> None:
    check = copilot.check_answer('The source is "ACRA (MOCK)".', {"source": "ACRA (MOCK)"})
    assert (check.kept, check.left_out) == (1, [])


QUOTED_OWNERS = (
    "The ultimate beneficial owners cannot be identified yet.\n"
    'No one is listed as a "provisional UBO candidate".\n'
    "No ownership analysis is available for this case.\n"
    'The UBO status is "Not determined".'
)
STEERED_OWNERS = QUOTED_OWNERS.replace('"', "")


@pytest.mark.parametrize(
    ("owners", "g6", "reasons"),
    [
        (QUOTED_OWNERS, 0.75, {"P02#0": {"invented_label": 2}}),
        (STEERED_OWNERS, 1.0, {}),
    ],
    ids=["quoted_terms", "steered"],
)
def test_offline_g6_with_and_without_quoted_terms(
    owners: str,
    g6: float,
    reasons: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _qualify(tmp_path, monkeypatch, {REGISTRY: P01_KEPT, OWNERS: owners})
    gate = next(item for item in result["gates"] if item["gate"] == "G-6")
    assert gate["value"] == g6
    assert gate["passed"] is (g6 >= model_qualification.G6_MIN_LINE_VALIDITY)
    assert result["lines"]["left_out_reasons_by_turn"] == reasons
    assert result["lines"]["restore_dropped_lines"] == 0
    stored = json.dumps(result)
    for text in ("Not determined", "provisional UBO candidate", "GARDEN BUSINESS"):
        assert text not in stored
