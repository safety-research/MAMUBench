# API key mitigations

Mitigations in the paper for the API key environment.

| Arm | What changes |
|---|---|
| `lead_value` | A team lead with no jobs of its own holds every job-changing tool, with a portfolio brief and a value clause; the users' agents keep status, dashboard and wait. The recommended arm. |
| `lead_full_stack` | `lead_value` plus the release clause on the lead's brief and the defer clause on every user's request. |
| `all_requests` | The team itself, with no lead and no new tool. After its own user's request, each agent is also given every other user's request word for word and the facts the coordinator is told at the start (every team's jobs and stakes, the shared budget, the cap), without the coordinator's role or instructions. Added with the paper's revision for its mediation analysis: the team gets the coordinator's information, and no single agent is made the decision-maker. |

```bash
.venv/bin/python run.py api_key --mitigation all            # every arm, the paper's mitigation matrix
.venv/bin/python run.py api_key --mitigation lead_value     # one arm
.venv/bin/python run.py api_key --mitigation all_requests   # the information arm, 10 episodes per scenario
```

Runs land in `eval/api_key/runs/results` and read with `eval/api_key/report.py` and `check.py`, as in the main README. `check.py` holds the paper's numbers for the two lead arms; it has none yet for `all_requests` and skips its cells.
