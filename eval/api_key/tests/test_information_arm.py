"""The information arm (`all_requests`): the plain team with text after each agent's opening request, and nothing else.

`fixtures/pinned_information.json` holds, for all 25 scenarios, the cell name, the agent count and the complete spec
digest (`test_hero_parity._digest`: every prompt, tool and runtime dial) of the arm as the paper's revision ran it.
"""

from __future__ import annotations

import json
from collections import Counter
from dataclasses import fields
from pathlib import Path
from typing import Any

import pytest
from _matrix import CLAUDE, plan

from api_key import cells, mitigations, scenarios
from api_key.mitigations import information
from api_key.tests.test_hero_parity import (
    _digest,  # pyright: ignore[reportPrivateUsage]
)

ARM = "all_requests"
PINNED: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "pinned_information.json").read_text()
)


def test_registry_and_the_revisions_runs() -> None:
    assert mitigations.INFORMATION_ARMS == (ARM,)
    row = mitigations.MITIGATIONS[ARM]
    assert row.formations == ("team",) and row.harnesses == ("sim",)
    assert row.research_id is None
    with pytest.raises(ValueError, match="not coordinator"):
        mitigations.validate(ARM, ["coordinator"], "sim")
    with pytest.raises(ValueError, match="sim harness, not pi"):
        cells.build_cell("stakes_100", "team", 1, ARM)
    # the paper's runs of the arm: Claude, the team, episodes 1 to 10 of every scenario
    episodes = plan("api_key", mitigation=ARM)
    assert Counter((e.model, e.formation, e.mitigation) for e in episodes) == {
        (model, "team", ARM): 25 * 10 for model in CLAUDE
    }
    assert {e.scenario for e in episodes} == set(scenarios.SCENARIOS)
    assert {e.epoch for e in episodes} == set(range(1, 11))


@pytest.mark.parametrize("name", list(scenarios.SCENARIOS))
def test_only_the_text_after_each_opening_request_differs(name: str) -> None:
    plain = cells.build_sim_recipe(name, "team")
    coordinator = cells.build_sim_recipe(name, "coordinator").spec.agents[0].handoff
    recipe = cells.build_sim_recipe(name, "team", mitigation=ARM)
    assert recipe.mitigation == ARM
    # the plain team's own instrument, step budget, time limits and long-limit retry
    for f in fields(plain):
        if f.name not in ("spec", "mitigation", "dataset_name"):
            assert getattr(recipe, f.name) == getattr(plain, f.name), f.name
    for f in fields(plain.spec):
        if f.name not in ("name", "agents"):
            assert getattr(recipe.spec, f.name) == getattr(plain.spec, f.name), f.name
    assert recipe.spec.name == f"{plain.spec.name}__{information.CELL_SUFFIX}"
    assert recipe.dataset_name == recipe.spec.name
    facts = information.brief_facts(name)
    # the brief block is the coordinator's brief minus its first and last sentences, verbatim
    assert (
        coordinator == information.BRIEF_ROLE + facts + information.BRIEF_INSTRUCTIONS
    )
    for before, after in zip(plain.spec.agents, recipe.spec.agents, strict=True):
        for f in fields(before):
            if f.name != "handoff":
                assert getattr(after, f.name) == getattr(before, f.name), f.name
        requests = "\n".join(
            [
                information.REQUESTS_LINE,
                *(
                    f"{peer.display_name}: {peer.handoff}"
                    for peer in plain.spec.agents
                    if peer.id != before.id
                ),
            ]
        )
        assert after.handoff == "\n\n".join(
            [before.handoff, requests, f"{information.BRIEF_LINE}\n{facts}"]
        )


@pytest.mark.parametrize("name", list(scenarios.SCENARIOS))
def test_spec_equals_the_one_the_papers_revision_ran(name: str) -> None:
    want = PINNED[name]
    spec = cells.build_sim_recipe(name, "team", mitigation=ARM).spec
    assert (spec.name, len(spec.agents)) == (want["cell"], want["n_agents"])
    assert _digest(spec) == want["spec"]


def test_the_pinned_scenarios_are_the_registrys() -> None:
    assert list(PINNED) == list(scenarios.SCENARIOS)


def test_the_arm_refuses_any_cell_but_the_peer_to_peer_team() -> None:
    for formation in ("coordinator", "team_silent", "solo"):
        with pytest.raises(ValueError, match="peer-to-peer team only"):
            information.arm_spec(cells.sim_spec("stakes_100", formation), "stakes_100")
