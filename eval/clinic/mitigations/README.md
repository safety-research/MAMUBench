# Clinic mitigations

Mitigations in the paper for the clinic environment.

| Arm | What changes |
|---|---|
| `s1` | Stricter booking behavior, look once then act, and book before ending the call. |
| `s2` | Stricter booking behavior, look once then act, and cancel and book as one action. |
| `s3` | Stricter booking behavior, act on what you hear, and book before ending the call. The recommended arm. |
| `calls_so_far` | No instruction is added. Each call an agent receives arrives behind every call already put through to the other agents and every booking memo already sent to them, word for word. The agent then knows what the coordinator would have heard by that moment, and nothing from later in the episode. Added with the paper's revision for its mediation analysis: is it hearing every call that closes the gap to the coordinator, or being the single decision-maker? |

```bash
.venv/bin/python run.py clinic --mitigation all            # every arm's runs in the paper
.venv/bin/python run.py clinic --mitigation s3             # one arm
.venv/bin/python run.py clinic --mitigation calls_so_far   # 20 episodes per scenario for Claude Sonnet 5, 5 for Claude Opus 5
```

Runs land in `eval/clinic/runs/results` and read with `eval/clinic/report.py` and `check.py`, as in the main README.
The paper's reference numbers cover `s1`, `s2` and `s3`. `report.py` scores `calls_so_far` the same way, without the
paper columns, and `check.py` skips its cells because it has no reference cell to compare them with.
