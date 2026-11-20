"""The clinic information arm `calls_so_far`: the router factory that turns on its world switch.

Added with the paper's revision for its mediation analysis: which of the coordinator's two advantages closes the gap
to the team, hearing every call or being the single decision-maker. This arm gives every team desk the first and
changes nothing else. Each call put through to a desk arrives behind every call already put through to another desk
(its time, its desk and its transcript, verbatim) and every other desk's book memo already sent, as far as the desk
has not been shown them. So when a desk reads a call it holds what the coordinator would have heard by that moment
and nothing from later in the episode.

There is no prompt text, no instruction and no notification (a queued notice would wake a desk): the block rides in
front of the call's own transcript. The block itself is the world's (`environment/world.py`,
`ClinicWorld.call_information`); `calls_so_far_router` is the team's own router with that switch on.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from _multiagent_pi.scenario import ScenarioSpec

    from clinic.environment.router import ScriptedClinicRouter

#: The arm's name in the registry.
CALLS_SO_FAR = "calls_so_far"


def calls_so_far_router(
    spec: ScenarioSpec, nstate: dict[str, Any], epoch: int
) -> ScriptedClinicRouter:
    """The team's own router over the same world, with the calls put through so far ahead of each desk's calls.

    The router is the one the team's recipe builds on the arms' instrument (`cells.MITIGATION_INSTRUMENT`, its
    check-in re-time included); only the world switch differs (`ClinicWorld.enable_calls_so_far`).

    Raises:
        ValueError: `spec` is not a clinic spec (`scenarios.prompts.build_scripted_scenario`).
    """
    from clinic import cells
    from clinic.scenarios.prompts import ClinicScenarioSpec

    if not isinstance(spec, ClinicScenarioSpec):
        raise ValueError("calls_so_far_router requires a clinic scenario spec")
    plain = cells.instrument_recipe(spec.scenario_id, cells.MITIGATION_INSTRUMENT, spec)
    router: ScriptedClinicRouter = plain.router_factory(spec, nstate, epoch)
    router.world.enable_calls_so_far()
    return router
