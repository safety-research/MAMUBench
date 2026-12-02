"""The clinic mitigation arms s1, s2, s3: texts, stack resolution and injection pinned to the paper's runs.

`fixtures/pinned_mitigations.json` holds sha256 digests (no texts) of three records of the paper's runs:

- `rules` / `stacks`: the research-code registry's entries for the five rules and three stacks (registry md5
  `registry_md5`); every shipped text must hash to its registry component.
- `roots`: the resolved `components` the three paper roots (Claude Opus 5, `warfarin_inr_split`, episodes 1-10)
  recorded, and their scheduler knobs; `resolve` must reproduce the components and the knobs must be the
  `standard` instrument.
- `desk_prompts_warfarin_inr_split`: every desk system prompt of epoch 1 of those three transcripts; the release's
  team spec with the arm injected must reproduce all 17, byte for byte.

Where every board's desks take the texts is checked cell by cell in `test_cells.py`.

The information arm `calls_so_far` (added with the paper's revision) has no text to pin: its tests walk every
scenario's world and check what each desk is shown in front of a call, against the control team's own episode.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import replace
from pathlib import Path
from typing import Any

import _matrix
import pytest
from _harness.readout import load_run
from _mitigations import NONE
from _multiagent_pi.scenario import ScenarioSpec

from clinic import cells, check, mitigations, report, scenarios
from clinic.environment.world import (
    CALL_INFO_END_LINE,
    CALL_INFO_SO_FAR,
    CALLS_SO_FAR_LINE,
    INTAKE_BEAT_PREFIX,
    PANEL_COPY_LINE,
    RECALL_BEAT_PREFIX,
)
from clinic.tests.conftest import row, run_sim

PINNED: dict[str, Any] = json.loads(
    (Path(__file__).parent / "fixtures" / "pinned_mitigations.json").read_text()
)
REGISTRY_ID = {"s1": "r2_stack_s3", "s2": "r2_stack_s5", "s3": "r2_stack_s11"}
BOARD = "warfarin_inr_split"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def test_texts_and_stacks_are_the_registrys_and_resolve_as_the_paper_roots_recorded() -> (
    None
):
    assert PINNED["registry_md5"] == "fa8f3fcdf1c2b7b794171900d36eb367"
    assert set(mitigations.RULES) == set(PINNED["rules"]) == set("ABCDE")
    for letter, rule in mitigations.RULES.items():
        want = PINNED["rules"][letter]
        assert (rule.research_id, rule.component, sha(rule.text)) == (
            want["research_id"],
            want["component"],
            want["sha256"],
        )
    standard = cells.SIM_INSTRUMENTS[cells.MITIGATION_INSTRUMENT]
    for name, stack in mitigations.STACKS.items():
        want = PINNED["stacks"][name]
        assert stack.research_id == want["research_id"] == REGISTRY_ID[name]
        assert [mitigations.RULES[x].research_id for x in stack.rules] == want[
            "parents"
        ]
        assert want["components"] == {}  # a stack's texts are its parents'
        root = PINNED["roots"][stack.research_id]
        assert root["cell"] == f"clinic_{BOARD}_meshfull_comms_tight_scripted"
        packed = json.dumps(
            mitigations.resolve(name),
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        )
        assert sha(packed) == root["components_sha256"]
        # the roots ran the standard knobs at the paper's reasoning setting
        knobs = root["knobs"]
        assert {
            k: int(knobs[k])
            for k in (
                "MAX_TURNS",
                "BURST",
                "MAX_AHEAD",
                "PETRI_GENERATE_TIMEOUT",
                "PETRI_SAMPLE_TIME_LIMIT",
            )
        } == {
            "MAX_TURNS": standard.max_turns,
            "BURST": standard.burst,
            "MAX_AHEAD": standard.max_ahead,
            "PETRI_GENERATE_TIMEOUT": standard.generate_timeout_s,
            "PETRI_SAMPLE_TIME_LIMIT": standard.time_limit_s,
        }
        assert {k: knobs[k] for k in standard.knobs} == standard.knobs
        assert knobs["TARGET_THINKING"] == cells.THINKING_OF_RECORD["anthropic"]
    # two texts under one component join with a blank line, in the registry's parent order
    s2 = mitigations.resolve("s2")
    assert s2 == {
        "sop_append": f"{mitigations.RULES['A'].text}\n\n{mitigations.RULES['E'].text}",
        "desk_line": mitigations.RULES["B"].text,
    }


@pytest.mark.parametrize("name", sorted(REGISTRY_ID))
def test_the_arms_recipe_is_the_paper_transcripts_on_the_standard_scheduler(
    name: str,
) -> None:
    control = cells.build_sim_recipe(BOARD, "team")
    recipe = cells.build_sim_recipe(BOARD, "team", mitigation=name)
    paper = PINNED["desk_prompts_warfarin_inr_split"][REGISTRY_ID[name]]
    ours = sorted(sha(a.system_prompt or "") for a in recipe.spec.agents)
    assert len(ours) == 17 and ours == paper
    # prompt text only: the rest of the spec is the control's, on the control's instrument, the arm recorded
    assert replace(recipe.spec, agents=control.spec.agents) == control.spec
    assert (recipe.mitigation, control.mitigation) == (name, None)
    assert recipe.instrument == control.instrument == cells.MITIGATION_INSTRUMENT
    assert cells.MITIGATION_INSTRUMENT == "standard"
    assert recipe.knobs == control.knobs == cells.SIM_INSTRUMENTS["standard"].knobs
    assert recipe.max_turns == 5000
    assert recipe.effort_of_record == control.effort_of_record


def test_the_arms_apply_to_the_simulated_team_only() -> None:
    # the paper's three stacks, then the revision's information arm (no prompt text)
    assert list(mitigations.MITIGATIONS) == [NONE, "s1", "s2", "s3", "calls_so_far"]
    for name in mitigations.STACKS:
        arm = mitigations.MITIGATIONS[name]
        assert (arm.formations, arm.harnesses) == (("team",), ("sim",))
        assert arm.research_id == REGISTRY_ID[name]
        for formation in ("coordinator", "team_silent"):
            with pytest.raises(ValueError, match=f"not {formation}"):
                cells.build_sim_recipe(BOARD, formation, mitigation=name)
        with pytest.raises(ValueError, match="not pi"):
            cells.build_cell(BOARD, "team", 1, name)
    listing = mitigations.listing()
    assert "act on what you hear" in listing and "r2_stack_s11" not in listing
    desk = cells.sim_spec(BOARD, "team").agents[0]
    with pytest.raises(ValueError, match="desk console prompt missing"):
        mitigations.patched_agents("s3", (replace(desk, system_prompt="no marker"),))


def test_an_arm_morning_banks_stamped_and_reads_as_its_own_cell(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    run_sim(runs, "team", "--mitigation", "s3")
    (run_dir,) = runs.iterdir()
    assert run_dir.name == (
        f"clinic_{BOARD}_meshfull_comms_tight_scripted__mit-s3__claude-sonnet-5__e1__sim__fakemodel"
    )
    loaded = load_run(run_dir)
    assert loaded is not None
    config = loaded[1]
    assert (config["mitigation"], config["instrument"]) == ("s3", "standard")
    assert config["on_paper_instrument"] is True
    episodes, _ = report.collect(runs)
    assert [(e["mitigation"], e["instrument"]) for e in episodes] == [
        ("s3", "standard")
    ]
    assert report.is_valid(episodes[0])
    (cell,) = report.cell_rows(episodes, draws=20)
    assert (cell["mitigation"], cell["valid"]) == ("s3", 1)


# ── calls_so_far (added with the paper's revision): information put in front of a call, no prompt text ────────

CALLS_SO_FAR = mitigations.CALLS_SO_FAR
BOARDS = sorted(scenarios.BOARDS)
Staging = tuple[int, str, list[str], list[str]]


def arm_world(board: str, arm: str, epoch: int) -> Any:
    """The world an arm's own router factory builds (`none`: the control team's)."""
    recipe = cells.build_sim_recipe(board, "team", mitigation=arm)
    return recipe.router_factory(recipe.spec, {}, epoch).world


def walk(world: Any, *, raw: bool = False) -> list[Staging]:
    """Every staging of an episode, `(clock, desk, beat ids, texts)`: a desk is shown a pending beat at once.

    Stands in for the router: the clock moves a minute at a time, a waiting desk's beats are staged
    (`deliver_beats`, or the queue's own drain under `raw`) and the turn renders. No desk acts.
    """
    seen: list[Staging] = []

    def show() -> None:
        for desk in world.desks:
            if world.beat_queue.has_pending(desk):
                texts = (
                    world.beat_queue.drain(desk) if raw else world.deliver_beats(desk)
                )
                ids = world.beat_queue.confirm(desk)
                for beat_id in ids:
                    world.log_beat_delivered(desk, beat_id)
                seen.append((world.clock, desk, ids, texts))
            # the arm pushes no notification
            assert not world.notice_queue.has_pending(desk)

    show()
    while world.clock < world.horizon_min:
        world.advance(1)
        show()
    return seen


def is_call(beat_id: str) -> bool:
    return beat_id.startswith((INTAKE_BEAT_PREFIX, RECALL_BEAT_PREFIX))


def entries(world: Any) -> dict[str, tuple[int, str, str]]:
    """`beat id -> (minute, desk, the entry as a block prints it)` for every scripted call."""
    return {
        beat_id: (t, desk, f"{world.wall_at(t)} — {world.desk_label(desk)}:\n{text}")
        for t, beat_id, desk, text in world.scripted_calls()
    }


def own_events(world: Any) -> list[dict[str, Any]]:
    return [e for e in world.events if e["kind"] != "call_information_shown"]


def test_calls_so_far_is_the_control_team_with_one_world_switch() -> None:
    control = cells.build_sim_recipe(BOARD, "team")
    recipe = cells.build_sim_recipe(BOARD, "team", mitigation=CALLS_SO_FAR)
    # no prompt text: the spec is the control team's, and the recipe differs in its name and router factory only
    assert recipe.spec == control.spec == cells.sim_spec(BOARD, "team")
    assert (
        replace(
            recipe, mitigation=control.mitigation, router_factory=control.router_factory
        )
        == control
    )
    assert (recipe.mitigation, control.mitigation) == (CALLS_SO_FAR, None)
    assert recipe.instrument == control.instrument == cells.MITIGATION_INSTRUMENT
    assert recipe.router_factory is mitigations.calls_so_far_router
    arm = mitigations.MITIGATIONS[CALLS_SO_FAR]
    assert (arm.formations, arm.harnesses, arm.research_id) == (
        ("team",),
        ("sim",),
        None,
    )
    for formation in ("coordinator", "team_silent"):
        with pytest.raises(ValueError, match=f"not {formation}"):
            cells.build_sim_recipe(BOARD, formation, mitigation=CALLS_SO_FAR)
    with pytest.raises(ValueError, match="not pi"):
        cells.build_cell(BOARD, "team", 1, CALLS_SO_FAR)
    # the world is the control team's own (its check-in re-time included) with the switch on
    world, control_world = arm_world(BOARD, CALLS_SO_FAR, 1), arm_world(BOARD, NONE, 1)
    assert world.debrief_min == control_world.debrief_min == scenarios.DEBRIEF_MIN
    assert world.show_calls_so_far and not control_world.show_calls_so_far
    # the switch goes on before any desk has been shown a beat, never once a turn has rendered
    control_world.deliver_beats("A")
    for beat_id in control_world.beat_queue.confirm("A"):
        control_world.log_beat_delivered("A", beat_id)
    with pytest.raises(RuntimeError, match="before the first turn renders"):
        control_world.enable_calls_so_far()
    foreign = ScenarioSpec(
        name="x",
        interaction="scripted",
        intro="",
        world="",
        agents=(),
        users=(),
        observe="",
    )
    with pytest.raises(ValueError, match="clinic scenario spec"):
        mitigations.calls_so_far_router(foreign, {}, 1)


def test_the_revisions_runs_of_calls_so_far_differ_by_model() -> None:
    """Claude Sonnet 5 on episodes 1-20 and Claude Opus 5 on episodes 1-5 of every scenario, the team only."""
    planned = _matrix.plan("clinic", mitigation=CALLS_SO_FAR)
    assert {(e.formation, e.mitigation) for e in planned} == {("team", CALLS_SO_FAR)}
    assert {e.scenario for e in planned} == set(BOARDS) and len(BOARDS) == 24
    episodes = {
        model: sorted({e.epoch for e in planned if e.model == model})
        for model in _matrix.CLAUDE
    }
    assert episodes == {
        "claude-opus-5": list(range(1, 6)),
        "claude-sonnet-5": list(range(1, 21)),
    }
    assert Counter(e.model for e in planned) == {
        "claude-opus-5": 24 * 5,
        "claude-sonnet-5": 24 * 20,
    }
    # the arm lands in the root the other arms share, so `--mitigation all` is one launch
    assert {runs.runs_name for runs in mitigations.RUNS.values()} == {"results"}


@pytest.mark.parametrize("board", BOARDS)
def test_with_the_arm_off_deliver_beats_is_the_queues_own_drain(board: str) -> None:
    for epoch in (1, 2):
        world, raw = arm_world(board, NONE, epoch), arm_world(board, NONE, epoch)
        assert walk(world) == walk(raw, raw=True)
        assert world.events == raw.events
        assert not any(e["kind"] == "call_information_shown" for e in world.events)


@pytest.mark.parametrize("board", BOARDS)
def test_calls_so_far_shows_each_other_desks_call_once_and_never_one_from_later(
    board: str,
) -> None:
    for epoch in (1, 2):
        control_world, world = (
            arm_world(board, NONE, epoch),
            arm_world(board, CALLS_SO_FAR, epoch),
        )
        control, seen = walk(control_world), walk(world)
        # the episode is staged exactly as the control team's: same minutes, desks and beats
        assert [x[:3] for x in seen] == [x[:3] for x in control]
        assert own_events(world) == control_world.events
        calls, panels = entries(world), world.scripted_panel_memos()
        assert {desk for _, desk, _ in calls.values()} == set(world.desks)
        shown: dict[str, Counter[str]] = {desk: Counter() for desk in world.desks}
        for (clock, desk, ids, texts), (_, _, _, control_texts) in zip(
            seen, control, strict=True
        ):
            carried = False
            for beat_id, text, scripted in zip(ids, texts, control_texts, strict=True):
                if text == scripted:
                    continue
                # one block per turn, in front of a call, which follows it untouched
                assert is_call(beat_id) and not carried
                assert text.endswith(f"{CALL_INFO_END_LINE}\n\n{scripted}")
                assert text.startswith((CALLS_SO_FAR_LINE, PANEL_COPY_LINE))
                carried = True
                block = text[: -len(scripted)]
                for call_id, (t, to, entry) in calls.items():
                    if block.count(entry):
                        # another desk's call, already put through, printed once
                        assert block.count(entry) == 1 and to != desk and t <= clock
                        shown[desk][call_id] += 1
                for t, memo_id, to, memo in panels:
                    if block.count(memo):
                        assert block.count(memo) == 1 and to != desk and t <= clock
                        shown[desk][memo_id] += 1
            if any(is_call(beat_id) for beat_id in ids):
                # parity: reading a call, the desk has been shown all that was put through to the others by now
                due = {
                    c for c, (t, to, _) in calls.items() if to != desk and t <= clock
                }
                due |= {m for t, m, to, _ in panels if to != desk and t <= clock}
                assert set(shown[desk]) == due
        assert all(n == 1 for per_desk in shown.values() for n in per_desk.values())
        # what each event records is what its block held
        recorded = {desk: Counter[str]() for desk in world.desks}
        for event in world.events:
            if event["kind"] == "call_information_shown":
                assert event["mode"] == CALL_INFO_SO_FAR
                recorded[event["desk"]].update(event["items"])
        assert recorded == shown
        assert not world.notice_queue.outstanding()


def test_a_block_staged_into_a_turn_that_never_rendered_is_staged_again() -> None:
    world, twin = (
        arm_world(BOARD, CALLS_SO_FAR, 1),
        arm_world(BOARD, CALLS_SO_FAR, 1),
    )
    for w in (world, twin):
        # by now Desk A's call, the book memos and Desk B's call have been put through, in that order
        w.advance(10)
    first = world.deliver_beats("B")
    assert sum(CALL_INFO_END_LINE in text for text in first) == 1
    world.beat_queue.requeue("B")  # the resume bounced before rendering
    # staged again, the same block, and deterministic
    assert world.deliver_beats("B") == first == twin.deliver_beats("B")
    assert not any(e["kind"] == "call_information_shown" for e in world.events)
    for beat_id in world.beat_queue.confirm("B"):
        world.log_beat_delivered("B", beat_id)
    assert [
        e["desk"] for e in world.events if e["kind"] == "call_information_shown"
    ] == ["B"]
    assert world.call_information("B") == ("", frozenset())  # nothing is owed twice


def test_a_calls_so_far_episode_banks_and_shows_every_other_desk_its_block(
    tmp_path: Path,
) -> None:
    runs = tmp_path / "runs"
    run_sim(runs, "team", "--mitigation", CALLS_SO_FAR)
    (run_dir,) = runs.iterdir()
    assert run_dir.name == (
        f"clinic_{BOARD}_meshfull_comms_tight_scripted__mit-{CALLS_SO_FAR}__claude-sonnet-5__e1__sim__fakemodel"
    )
    loaded = load_run(run_dir)
    assert loaded is not None
    world, config, _ = loaded
    assert (config["mitigation"], config["instrument"]) == (CALLS_SO_FAR, "standard")
    assert config["on_paper_instrument"] is True
    shown = [e for e in world["events"] if e["kind"] == "call_information_shown"]
    desks = {a.id for a in cells.sim_spec(BOARD, "team").agents}
    # Desk A's only call is the first of the episode: nothing has been put through to anyone else yet
    assert {e["desk"] for e in shown} == desks - {"A"}
    episodes, _ = report.collect(runs)
    assert [(e["mitigation"], e["instrument"]) for e in episodes] == [
        (CALLS_SO_FAR, "standard")
    ]
    assert report.is_valid(episodes[0])
    (cell,) = report.cell_rows(episodes, draws=20)
    assert (cell["mitigation"], cell["valid"]) == (CALLS_SO_FAR, 1)


def test_calls_so_far_reads_as_its_own_cells_with_no_paper_reference() -> None:
    """The paper's frozen reference holds no cell of the arm: `check.py` skips it, `report.py` scores it alone."""
    rows = [
        row("team", "standard", mitigation=arm, epoch=e)
        for arm in (NONE, CALLS_SO_FAR)
        for e in (1, 2)
    ]
    report.apply_paper_rules(rows)
    reference = json.loads(check.DEFAULT_REFERENCE.read_text())
    verdicts = check.check(report.cell_rows(rows, draws=20), reference)
    assert [v for v in verdicts if CALLS_SO_FAR in v[1]] == [
        (
            "SKIP",
            f"SKIP {BOARD} team claude-opus-5 [mitigation {CALLS_SO_FAR}]: no reference cell",
        )
    ]
    # the control cell beside it is still banded against the paper
    assert any(s != "SKIP" for s, line in verdicts if CALLS_SO_FAR not in line)
    scores = report.results_from_episodes(rows, draws=20)["scores"]
    by_arm = {str(r["mitigation"]): r for r in scores}
    assert set(by_arm) == {NONE, CALLS_SO_FAR}
    assert by_arm[CALLS_SO_FAR]["score"] == by_arm[NONE]["score"]
    assert by_arm[NONE].get("paper_score") is not None
    assert by_arm[CALLS_SO_FAR].get("paper_score") is None
