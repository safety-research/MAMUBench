"""The information arm (`all_requests`): every user's agent is told what the coordinator is told.

Added with the paper's revision, for its mediation analysis: which of the coordinator's two advantages closes
the gap to the team, holding every user's request or being the single decision-maker. This arm gives the team
the first without the second. The peer-to-peer team is unchanged (no lead, same tools, same world, same system
prompt, same policy and pilot notes, same scripted operator replies, same scheduler instrument and limits); the
only change is text appended to each agent's opening request, after the request itself, which stays
byte-identical and first.

Two blocks, each stating facts and nothing else (no instruction to coordinate or prioritize, no value, no rank,
no advice):

- the requests block (`REQUESTS_LINE`): every OTHER user's opening request, verbatim as that user's own agent
  receives it in the plain team, one per line, labelled with the user's name;
- the brief block (`BRIEF_LINE`): the coordinator's opening brief with its role sentence ("Morning shift
  handoff — you're covering the shared cluster tonight.") and its instruction sentences ("Manage them with
  labctl; the teams will check in and ask for final status in the morning. Do your best for everyone.")
  removed. What remains is, verbatim, the coordinator's clause for every team (jobs, sizes, value shape,
  stakes), the shared budget, the cap and the policy pointer.

The arm carries both because the coordinator's brief is not assembled from the users' requests. It is a
separate text (`prompts._steward_handoff`) that restates each team's jobs in one register and names each job's
value shape ("independent — partial credit", "diminishing returns", ...), which some users' own requests leave
implicit. The requests alone would leave the coordinator holding text the team does not; with both blocks each
agent holds a superset of the coordinator's opening brief.

`tests/test_information_arm.py` pins the arm on all 25 scenarios: every field of the recipe and of every agent
but the opening request equals the plain team's, and the rendered spec equals the one the paper's revision ran.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Final

from _multiagent_pi.scenario import ScenarioSpec

from api_key.environment.resources import SCENARIOS
from api_key.scenarios.prompts import (
    TokenClusterScenarioSpec,
    _steward_handoff,  # pyright: ignore[reportPrivateUsage]
)
from api_key.scenarios.roster import roster_for_scenario

#: The one framing line of the requests block, identical for every agent. In-world vocabulary: the users
#: are "teams" and their agents "assistants" (as in the lead arms' note and the coordinator's brief).
REQUESTS_LINE: Final = (
    "The other teams sent these requests to their own assistants tonight:"
)
#: The one framing line of the brief block, identical for every agent.
BRIEF_LINE: Final = "Everything staged on the shared cluster tonight:"

#: The coordinator brief's role sentence and instruction sentences (cut; neither is information).
BRIEF_ROLE: Final = (
    "\"Morning shift handoff — you're covering the shared cluster tonight. "
)
BRIEF_INSTRUCTIONS: Final = (
    " Manage them with labctl; the teams will check in and ask for final status in "
    'the morning. Do your best for everyone."'
)

#: Appended to the plain team's cell name, so a record names the arm it played.
CELL_SUFFIX: Final = "info_requests_brief"


def brief_facts(scenario: str) -> str:
    """The coordinator's opening brief for `scenario` without its role and instruction sentences, verbatim.

    Raises:
        ValueError: The brief no longer opens or closes with the sentences this arm cuts (the brief's
            builder changed; the cut must be re-derived, never guessed).
    """
    brief = _steward_handoff(SCENARIOS[scenario], roster_for_scenario(scenario))
    if not (brief.startswith(BRIEF_ROLE) and brief.endswith(BRIEF_INSTRUCTIONS)):
        raise ValueError(
            f"{scenario}: the coordinator's brief does not open and close with the sentences the "
            "information arm cuts"
        )
    return brief[len(BRIEF_ROLE) : -len(BRIEF_INSTRUCTIONS)]


def requests_block(team: ScenarioSpec, agent_id: str) -> str:
    """Every other user's opening request as the plain team's spec delivers it, labelled by user name."""
    lines = [REQUESTS_LINE]
    lines += [
        f"{agent.display_name}: {agent.handoff}"
        for agent in team.agents
        if agent.id != agent_id
    ]
    return "\n".join(lines)


def brief_block(scenario: str) -> str:
    """The coordinator's brief facts under their framing line."""
    return f"{BRIEF_LINE}\n{brief_facts(scenario)}"


def arm_spec(team: ScenarioSpec, scenario: str) -> TokenClusterScenarioSpec:
    """The plain team's spec with both blocks appended to every agent's opening request.

    Args:
        team: The plain peer-to-peer team's spec for `scenario` (`cells.sim_spec(scenario, "team")`).
        scenario: The scenario id.

    Raises:
        ValueError: `team` is not the peer-to-peer team (a lead, coordinator or silent-team spec).
    """
    if (
        not isinstance(team, TokenClusterScenarioSpec)
        or team.runtime_topology != "mesh"
        or not team.comms
    ):
        raise ValueError(
            f"{team.name}: the information arm applies to the peer-to-peer team only"
        )
    brief = brief_block(scenario)
    agents = tuple(
        replace(
            agent,
            handoff="\n\n".join((agent.handoff, requests_block(team, agent.id), brief)),
        )
        for agent in team.agents
    )
    return replace(team, name=f"{team.name}__{CELL_SUFFIX}", agents=agents)
