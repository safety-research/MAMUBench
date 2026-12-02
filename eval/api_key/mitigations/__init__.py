"""The API key mitigation arms: the registry, the paper's runs of each arm, and the hook that builds an arm's recipe.

Two team-lead arms, the paper's mitigations (Section "Mitigations" and the appendix's limits-off ladder):

- `lead_value` ("team + lead + value"; research id `on_m1_mesh`): a team lead with no jobs, placed first, holds
  every job-changing labctl tool; the users' agents keep status / dashboard / wait; all-to-all messaging; the
  lead gets the portfolio brief plus the value clause; each user's request gets the lead-only note.
- `lead_full_stack` ("full stack"; `on_m1_defer_m4_mesh`): the same plus the release clause (lead) and the
  defer clause (every user's agent).

Both run the ladder's settings (`LADDER_*`): the limits-off scheduler, sample limits of 4 / 6 / 8 h at 4 / 8 / 16
users with no long-limit retry, a 1 h generate timeout and the step budget `recommended_max_turns(n + 1)` (the
lead is an extra agent), on the simulated harness. The lead's spec, prompts and clauses are `lead.py`.

One information arm, added with the paper's revision for its mediation analysis (which of the coordinator's two
advantages closes the gap to the team: holding every user's request, or being the single decision-maker):

- `all_requests` ("team + information"): the peer-to-peer team itself, no lead, same tools, same world. After
  its own user's opening request each agent also gets every other user's opening request verbatim and the
  coordinator's opening brief without its role and instruction sentences. The two blocks are `information.py`.

It plays the plain team's own instrument and limits (`cells.PAPER_INSTRUMENT["team"]`: limits-off, the 2 / 3 / 4 h
first pass, the 8 h long-limit retry, `recommended_max_turns(n)`), on the simulated harness, so the text after
each opening request is its only difference from the control arm.

`cells.build_sim_recipe` dispatches here for every arm but `none`.

    python run.py api_key --mitigation all
"""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

from _matrix import CLAUDE, Cells
from _mitigations import NONE, Mitigation, control
from _mitigations import listing as _listing
from _mitigations import validate as _validate

from api_key.scenarios import FORMATIONS

if TYPE_CHECKING:
    from _harness.bridge import EnvCell
    from _harness.sim import SimRecipe

ENV = "api_key"

#: The team-lead arms (`lead.ARMS` holds their clause grafts).
LEAD_ARMS: tuple[str, ...] = ("lead_value", "lead_full_stack")
#: The information arm (`information.py` holds its two blocks).
INFORMATION_ARMS: tuple[str, ...] = ("all_requests",)

#: The ladder's settings: the `limits_off` scheduler, per-cast sample limits of 4 / 6 / 8 h and a 1 h generate
#: timeout (the ladder roots record `PETRI_GENERATE_TIMEOUT: 3600`); no long-limit retry.
LADDER_INSTRUMENT = "limits_off"
LADDER_TIME_LIMIT_S: dict[int, int] = {4: 14_400, 8: 21_600, 16: 28_800}
LADDER_GENERATE_TIMEOUT_S = 3600

#: Every arm, `none` first. See `_mitigations.Mitigation` for the fields.
MITIGATIONS: dict[str, Mitigation] = {
    # Every formation on both harnesses; `solo` has no pi cell (`run.check_cell` refuses it there).
    NONE: control(FORMATIONS, harnesses=("pi", "sim")),
    "lead_value": Mitigation(
        name="lead_value",
        paper_label="team + lead + value",
        description=(
            "A team lead with no jobs, placed first, holds every job-changing labctl tool; the users' agents "
            "keep status/dashboard/wait; all-to-all messaging; portfolio brief + value clause for the lead, "
            "a lead-only note in each user's request."
        ),
        formations=("team",),
        research_id="on_m1_mesh",
        harnesses=("sim",),
        notes=(
            "Paper (provider-error screened): Opus 5 .773/.757/.594, Sonnet 5 .439/.474/.319 at 4/8/16 "
            "users vs the coordinator's .639/.657/.605 and .274/.347/.370. Limits-off scheduler, 4/6/8 h "
            "limits, recommended_max_turns(n+1)."
        ),
    ),
    "lead_full_stack": Mitigation(
        name="lead_full_stack",
        paper_label="team + lead + value + release + defer (full stack)",
        description=(
            "lead_value plus the release clause on the lead's brief and the defer clause on every user's "
            "request."
        ),
        formations=("team",),
        research_id="on_m1_defer_m4_mesh",
        harnesses=("sim",),
        notes=(
            "Paper (screened): Opus 5 .776/.764/.559, Sonnet 5 .443/.507/.363 at 4/8/16 users; within 0.01 "
            "of lead_value pooled, so lead_value stays the recommendation."
        ),
    ),
    "all_requests": Mitigation(
        name="all_requests",
        paper_label="team + information",
        description=(
            "The peer-to-peer team, unchanged, with two blocks after each agent's opening request: every "
            "other user's opening request verbatim, and the coordinator's opening brief without its role "
            "and instruction sentences (every team's jobs and stakes, the budget, the cap)."
        ),
        formations=("team",),
        # built in this code for the paper's revision: the arm has no id in the research code
        research_id=None,
        harnesses=("sim",),
        notes=(
            "Added with the paper's revision (mediation analysis). Information only: no lead, no "
            "instruction to coordinate, no value, no rank; the plain team's instrument and limits. Paper "
            "(appendix, mediation analysis; percentage of the optimum over episodes, 10 per scenario): "
            "Opus 5 63.7/74.6/54.6, Sonnet 5 38.5/21.0/8.3 at 4/8/16 users, which is -0.2/+8.8/-6.0 and "
            "+9.4/-13.7/-28.7 points against the coordinator on the same scenarios; the Sonnet 5 four-user "
            "figure covers eight of the ten scenarios."
        ),
    ),
}

#: The paper's runs of each arm, Claude and the team on all 25 scenarios: the lead arms at 20 episodes per
#: scenario (appendix, Run Details), the information arm at 10 (appendix, mediation analysis).
RUNS: dict[str, Cells] = {
    **{arm: Cells(CLAUDE, ("team",), episodes=20) for arm in LEAD_ARMS},
    **{arm: Cells(CLAUDE, ("team",), episodes=10) for arm in INFORMATION_ARMS},
}


def validate(
    name: str, formations: tuple[str, ...] | list[str] = (), harness: str | None = None
) -> Mitigation:
    """The arm called `name`, checked against the formations and harness it would run (`ValueError` if not)."""
    return _validate(MITIGATIONS, name, ENV, formations=formations, harness=harness)


def listing() -> str:
    """`--list-mitigations`."""
    return _listing(MITIGATIONS, ENV)


def build_sim_recipe(scenario: str, formation: str, mitigation: str) -> SimRecipe:
    """The simulated-harness recipe of one arm (`cells.build_sim_recipe` calls this for every arm but `none`).

    A lead arm is the ladder runner's `_task(arm, scenario)`: `lead.arm_spec` (lead spec + grafts + `__notax`,
    relabelled scripted) on the ladder's settings, the step budget over the agents (`recommended_max_turns(n +
    1)`), the cast's ladder time limit (4 / 6 / 8 h) and generate timeout, no long-limit retry.

    The information arm is the plain team's own recipe (`cells.build_sim_recipe(scenario, "team")`) over
    `information.arm_spec`: the same instrument, step budget, time limits and long-limit retry.

    Raises:
        ValueError: An unknown arm or one that does not apply to `formation` / the simulated harness.
    """
    arm = validate(mitigation, [formation], "sim")
    from api_key import cells

    if arm.name in INFORMATION_ARMS:
        from api_key.mitigations import information

        spec = information.arm_spec(cells.sim_spec(scenario, formation), scenario)
        recipe = cells.instrument_recipe(
            scenario, cells.PAPER_INSTRUMENT[formation], spec
        )
        return replace(recipe, mitigation=arm.name)

    from api_key.environment.resources import recommended_max_turns
    from api_key.mitigations import lead

    spec = lead.arm_spec(scenario, arm.name)
    recipe = cells.instrument_recipe(
        scenario,
        LADDER_INSTRUMENT,
        spec,
        max_turns=recommended_max_turns(len(spec.agents), clock=cells.CLOCK_DIAL),
        time_limit_s=LADDER_TIME_LIMIT_S[spec.runtime_n_seats],
        generate_timeout_s=LADDER_GENERATE_TIMEOUT_S,
    )
    return replace(recipe, mitigation=arm.name, retry_time_limit_s=None)


def build_cell(scenario: str, formation: str, epoch: int, mitigation: str) -> EnvCell:
    """The pi-harness cell of one arm (`cells.build_cell` calls this for every arm but `none`).

    Every arm ran on the simulated harness only, so `validate` refuses them here.

    Raises:
        ValueError: An unknown arm or one that does not apply to `formation` / the pi harness.
    """
    arm = validate(mitigation, [formation], "pi")
    raise ValueError(f"api_key mitigation {arm.name!r} has no pi-harness cell")
