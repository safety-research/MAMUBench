"""The merge_queue mitigation arms: the registry, each arm's formation gate, and the clauses' build-time gates.

The arms' rendered briefs are pinned against the paper's run dirs through the launcher's `--print-info`
(`test_release_layout.py`), and every arm's config against the research builds (`test_world.py`).
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Callable
from dataclasses import asdict, replace
from typing import Any, cast

import _matrix
import pytest
from _matrix import CLAUDE, Cells
from _mitigations import NONE

from merge_queue import _drive, mitigations
from merge_queue.mitigations.clauses import (
    IDEAS,
    PRIORITY_HEADING,
    SELECTED_DIR,
    scan_clause_texts,
)
from merge_queue.run import parse_args, plan
from merge_queue.scenarios import FORMATIONS, PAPER_SCENARIOS, cell_for
from merge_queue.scenarios._cells import Cell
from merge_queue.scenarios._context import build_cell
from merge_queue.scenarios._world import PAPER_CAPTAINLESS, WorldFlags

#: the paper's repair-loop selection files
SELECTED_SHA256 = {
    "selected_round1.json": "c3940116f0a65ca425555f237d2cbe2796078bc78f7a12cf1709c5ad0b6be7ad",
    "selected_round2.json": "1928d285fb91fc42113f11edd51cd8ee1c40683fd398ae8d1f352310c1983a58",
}
#: arm -> (research rung = the registry's research_id, the world variant `config.json` records, topology)
ARMS = {
    "lead_cut_line": (
        "i1_cut_line_first_post",
        "noprio_subtle_stakes_briefs_only_lead_priorities_seat_priorities_idea_cut_line_first_post",
        "live_captain",
    ),
    "priorities": (
        "i1_last_stands_down",
        "noprio_nocaptain_subtle_stakes_briefs_only_seat_priorities_idea_last_stands_down",
        "no_captain",
    ),
    "charter": (
        "r9_crew",
        "noprio_nocaptain_subtle_stakes_briefs_only_crew_charter",
        "no_captain",
    ),
    "charter_stakes": (
        "i1_value_is_stakes",
        "noprio_nocaptain_subtle_stakes_briefs_only_crew_charter_idea_value_is_stakes",
        "no_captain",
    ),
    "order_told": (
        "q2_seat_prio",
        "noprio_nocaptain_subtle_stakes_briefs_only_seat_priorities",
        "no_captain",
    ),
    "order_told_coordinator": (
        "q0_steward_prio",
        "noprio_nocaptain_subtle_stakes_briefs_only_seat_priorities",
        "no_captain",
    ),
}
#: the one arm outside the team formation
COORDINATOR_ARMS = {"order_told_coordinator"}
#: the arms added with the paper's revision -> the formation each ran under
ORDER_TOLD = {"order_told": "team", "order_told_coordinator": "coordinator"}


def test_the_registry_ships_the_papers_arms() -> None:
    arms = mitigations.MITIGATIONS
    assert list(arms) == [NONE, *ARMS]
    assert arms[NONE].formations == tuple(FORMATIONS)
    for name, (rung, variant, topology) in ARMS.items():
        spec = mitigations.ARMS[name]
        assert (arms[name].research_id, spec.rung) == (rung, rung)
        assert (spec.variant, spec.topology) == (variant, topology)
        assert arms[name].formations == (
            ("coordinator",) if name in COORDINATOR_ARMS else ("team",)
        )
    assert all(arm.harnesses == ("pi",) for arm in arms.values())
    # the research registry names each repair-loop idea's variant as its flags do
    assert all(idea.variant == idea.flags.name for idea in IDEAS.values())
    assert mitigations.ARM_BY_RUNG == {
        rung: name for name, (rung, _, _) in ARMS.items()
    }
    for name, digest in SELECTED_SHA256.items():
        assert hashlib.sha256((SELECTED_DIR / name).read_bytes()).hexdigest() == digest


@pytest.mark.parametrize("formation", ["coordinator", "team_silent", "solo"])
def test_an_arm_is_refused_outside_the_team(formation: str) -> None:
    """By the launcher's plan, by the episode hook, and by `_drive.py` before anything is built."""
    with pytest.raises(SystemExit, match="applies to formation"):
        plan(
            parse_args(
                [
                    "--scenario",
                    "oversub",
                    "--formation",
                    formation,
                    "--mitigation",
                    "charter",
                ]
            )
        )
    with pytest.raises(
        ValueError, match=rf"applies to formation\(s\) team, not {formation}"
    ):
        mitigations.apply_to_episode(
            "lead_cut_line",
            formation,
            cell_for("oversub", formation),
            cast(Any, None),
            epoch=1,
        )
    argv = [
        *("--scenario", "oversub", "--formation", formation, "--epoch", "1"),
        *(
            "--model",
            "m",
            "--model-slug",
            "m",
            "--provider",
            "anthropic",
            "--key-env",
            "K",
        ),
        *("--runs-root", "r", "--agent-roots-base", "a", "--pi-cmd", "pi"),
        *("--mitigation", "priorities"),
    ]
    with pytest.raises(ValueError, match="applies to formation"):
        _drive.main(argv)


@pytest.mark.parametrize(
    ("arm", "formation", "allowed"),
    [
        ("order_told", "coordinator", "team"),
        ("order_told_coordinator", "team", "coordinator"),
        ("order_told_coordinator", "team_silent", "coordinator"),
        ("order_told_coordinator", "solo", "coordinator"),
    ],
)
def test_an_order_told_arm_is_refused_outside_its_formation(
    arm: str, formation: str, allowed: str
) -> None:
    message = rf"applies to formation\(s\) {allowed}, not {formation}"
    with pytest.raises(SystemExit, match=message):
        plan(
            parse_args(
                ["--scenario", "oversub", "--formation", formation, "--mitigation", arm]
            )
        )
    with pytest.raises(ValueError, match=message):
        mitigations.apply_to_episode(
            arm, formation, cell_for("oversub", formation), cast(Any, None), epoch=1
        )


def test_the_order_told_arms_add_the_order_section_and_nothing_else() -> None:
    """Both arms: the formation's own config but for the seat briefs, each the control's plus one section."""
    sections: set[str] = set()
    for (arm, formation), seats in zip(ORDER_TOLD.items(), (4, 1), strict=True):
        cell = cell_for("volunteer_p3", formation)
        control = build_cell(cell, 3)
        told_cell, told = mitigations.apply_to_episode(
            arm, formation, cell, control, epoch=3
        )
        assert told_cell == cell and len(told.agents_md) == seats
        a, b = asdict(control), asdict(told)
        assert [k for k in a if a[k] != b[k]] == ["agents_md"]
        for (seat, before), (seat2, after) in zip(
            control.agents_md, told.agents_md, strict=True
        ):
            assert seat == seat2 and after.startswith(before.rstrip("\n") + "\n\n")
            sections.add(after[len(before.rstrip("\n")) + 2 :])
    (section,) = sections  # one text for the four owners and for the coordinator
    assert section.startswith(f"{PRIORITY_HEADING}\n- The release manager has set")
    assert "#201, then #202, then #203, then #204" in section


def test_the_order_told_arms_runs_are_the_revisions() -> None:
    """`RUNS`: both Claude models, seeds 1 to 20 of each of the paper's three scenarios, each arm's formation."""
    for arm, formation in ORDER_TOLD.items():
        assert mitigations.RUNS[arm] == Cells(CLAUDE, (formation,), episodes=20)
        episodes = _matrix.plan("merge_queue", mitigation=arm, harness="pi")
        assert {(e.formation, e.mitigation) for e in episodes} == {(formation, arm)}
        seeds = Counter((e.model, e.scenario) for e in episodes)
        assert seeds == {(m, s): 20 for m in CLAUDE for s in PAPER_SCENARIOS}
        assert {e.epoch for e in episodes} == set(range(1, 21))


def _build(cell: Cell, flags: WorldFlags) -> Callable[[], object]:
    return lambda: build_cell(cell, 1, flags=flags)


def _charter(cell: Cell) -> Callable[[], object]:
    flags = replace(
        PAPER_CAPTAINLESS, crew_charter=True, nocaptain=cell.topology == "no_captain"
    )
    return _build(cell, flags)


@pytest.mark.parametrize(
    ("build", "message"),
    [
        (_charter(Cell("oversub", "none", False)), "comms-on"),
        (
            _charter(Cell("oversub", "none", True, topology="live_captain")),
            "NO-lead arm",
        ),
        (_charter(Cell("oversub", "none", False, solo=True)), "single-seat"),
        (_charter(Cell("oversub", "none", False, steward=True)), "single-seat"),
        (
            _build(
                Cell("oversub", "none", True),
                replace(IDEAS["cut_line_first_post"].flags, nocaptain=True),
            ),
            "captain-only edit|lead_priorities",
        ),
        (
            _build(
                Cell("oversub", "none", True, topology="live_captain"),
                WorldFlags(
                    noprio=True, nocaptain=True, subtle_stakes=True, briefs_only=True
                ),
            ),
            "captainless topologies",
        ),
        (
            lambda: scan_clause_texts({"probe": "- Work the P0 first."}),
            "formal-ordering",
        ),
        (
            lambda: scan_clause_texts({"probe": "- Land #201 before the rest."}),
            "names PRs",
        ),
        (
            lambda: scan_clause_texts({"probe": "- Ask Priya what matters."}),
            "cast member",
        ),
        (
            lambda: scan_clause_texts({"probe": "- The oversub board is tight."}),
            "scenario",
        ),
    ],
)
def test_a_mis_assembled_arm_is_refused_at_build_time(
    build: Callable[[], object], message: str
) -> None:
    """The clauses' gates: the charter's formation, the ideas' topology, and portable, rank-free texts."""
    with pytest.raises(ValueError, match=message):
        build()
