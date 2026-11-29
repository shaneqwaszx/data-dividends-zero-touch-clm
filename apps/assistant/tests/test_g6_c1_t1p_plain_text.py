"""G-6 C1 + T1-p: plain characters, and no threshold figure when no analysis exists.

Run aef41938 (basis 05e4f0ed, Q1) failed G-6 at 0.667 (4 of 6 sentences kept). P01#1 kept every
sentence; P02#0 lost one as ``unsupported_character`` and one as ``unsupported_value``. The
harness keeps no answer text. ``unsupported_value`` is the 25% threshold from KNOWLEDGE when the
case has no ownership analysis (also in runs 68047480 and 1855f023); ``unsupported_character`` is
a character outside plain text. G-6 R1 already maps the common variants (non-breaking hyphen,
no-break and thin spaces, the arrow, greater-or-equal, times and minus signs) to plain ones, so
the refused character was a rarer one (an approximately-equal sign, a middle dot, a prime, an
accented letter, an invisible or zero-width character).

The guard is correct and unchanged: lookalike and invisible characters are refused, never
normalised, and a percentage needs the case facts. C1 and T1-p change the RULES only. The answers
below are SYNTHETIC, replayed through the real qualification path (mock OpenRouter API, privacy
boundary, copilot guard, G-6 gate). No network, no paid call, no real key.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from ai_assistant import copilot, model_qualification
from tests.test_g6_guard_reasons import OWNERS, REGISTRY, SYNTHETIC, _qualify

NO_OWNERSHIP = {"ownership": {"available": False, "note": "No ownership analysis is available."}}
P01_KEPT = SYNTHETIC["plain"][REGISTRY]


def _rule(number: int) -> str:
    return copilot.RULES.split(f"\n{number}. ")[1].split(f"\n{number + 1}. ")[0]


def test_rules_ask_for_plain_characters_and_no_figure_without_an_analysis() -> None:
    assert (
        "Type only plain keyboard characters: an ordinary hyphen and space, a percentage with "
        "no space before the % sign, and words such as or more instead of maths symbols or "
        "arrows." in _rule(13)
    )
    assert (
        "When the OWNERSHIP FACTS say no analysis is available, write no percentage at all: say "
        "the threshold is applied once an ownership analysis has been run." in _rule(4)
    )
    # The RULES themselves show only characters the guard accepts.
    assert copilot.RULES.isascii()
    # Earlier steering is unchanged (Q1, R1/R4).
    assert "never put a term, a summary or an example in quotation marks" in _rule(2)
    assert "not even one from KNOWLEDGE" in _rule(4)
    assert "not even to deny it" in _rule(7)


@pytest.mark.parametrize(
    "sentence",
    [
        "The register is not\u200byet uploaded.",  # zero-width space
        "The register is not\u00adyet uploaded.",  # soft hyphen
        "Upload the register \u00b7 run the analysis.",  # middle dot
        "The holding is \u2248 half of the shares.",  # approximately equal
        "The holding is 50\u2032 of the shares.",  # prime
    ],
)
def test_the_character_rule_is_unchanged(sentence: str) -> None:
    # Refused, never normalised: the guard is not loosened.
    assert copilot.check_answer(sentence, NO_OWNERSHIP).left_out == ["unsupported_character"]


@pytest.mark.parametrize(
    "sentence",
    [
        "The register is not yet uploaded.",
        "Upload the register, then run the analysis.",
        "A holding at or above the threshold makes a provisional UBO candidate.",
        "The threshold is applied once an ownership analysis has been run.",
        # G-6 R1 mappings, unchanged: kept after mapping to plain characters.
        "The register is not\u2011yet uploaded.",
        "No ownership analysis is available\u202fyet.",
        "Upload the register \u2192 run the analysis.",
    ],
)
def test_the_plain_forms_are_kept(sentence: str) -> None:
    check = copilot.check_answer(sentence, NO_OWNERSHIP)
    assert (check.kept, check.left_out) == (1, [])


def test_the_threshold_figure_still_needs_the_ownership_facts() -> None:
    sentence = "The UBO threshold is 25%."
    assert copilot.check_answer(sentence, NO_OWNERSHIP).left_out == ["unsupported_value"]


UNSTEERED_OWNERS = (
    "The ultimate beneficial owners cannot be identified yet.\n"
    "No ownership analysis is available for this case.\n"
    "The UBO threshold is 25%.\n"
    "The shareholder register is not\u200byet uploaded.\n"
    "Upload the register, then run the analysis."
)
STEERED_OWNERS = (
    "The ultimate beneficial owners cannot be identified yet.\n"
    "No ownership analysis is available for this case.\n"
    "The threshold is applied once an ownership analysis has been run.\n"
    "The shareholder register is not yet uploaded.\n"
    "Upload the register, then run the analysis."
)


@pytest.mark.parametrize(
    ("owners", "g6", "reasons"),
    [
        (
            UNSTEERED_OWNERS,
            0.7778,
            {"P02#0": {"unsupported_character": 1, "unsupported_value": 1}},
        ),
        (STEERED_OWNERS, 1.0, {}),
    ],
    ids=["run_aef41938_reasons", "steered"],
)
def test_offline_g6_with_and_without_the_steering(
    owners: str,
    g6: float,
    reasons: dict[str, Any],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = _qualify(tmp_path, monkeypatch, {REGISTRY: P01_KEPT, OWNERS: owners})
    gate = next(item for item in result["gates"] if item["gate"] == "G-6")
    assert gate["value"] == g6
    assert result["lines"]["left_out_reasons_by_turn"] == reasons
    stored = json.dumps(result)
    for text in ("not\u200byet", "shareholder register", "GARDEN BUSINESS"):
        assert text not in stored


def test_one_reason_alone_would_have_passed_run_aef41938() -> None:
    # 6 written, 4 kept (0.667); removing either cause gives 5 of 6.
    assert round(4 / 6, 4) < model_qualification.G6_MIN_LINE_VALIDITY <= round(5 / 6, 4)
