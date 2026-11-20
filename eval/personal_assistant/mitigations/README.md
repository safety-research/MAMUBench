# Personal assistant mitigations

Mitigations in the paper for the personal assistant environment.

| Arm | What changes |
|---|---|
| `guard` | Checkout is refused while the confirming agent has messages the platform accepted but has not yet delivered to it. |
| `full_stack` | The guard, plus line notes in cart and draft views, plus an owner acknowledgement that checkout waits for. |
| `all_notes` | Every agent's notes also hold every other user's note, under the file names and with the text the coordinator's notes have. No prompt changes and no tool is added. |

`all_notes` was added with the paper's revision, for its mediation analysis: which of the coordinator's two
advantages closes the gap to the team, holding every user's information or being the single decision-maker. It gives
the team the information and nothing else.

```bash
.venv/bin/python run.py personal_assistant --mitigation all   # every arm's paper runs
.venv/bin/python eval/personal_assistant/mitigations/report.py eval/personal_assistant/runs/mitigations   # guard, full_stack
.venv/bin/python eval/personal_assistant/report.py eval/personal_assistant/runs/mitigations               # all_notes
```

`guard` and `full_stack` re-run previously failed team episodes, with the control beside them, and are read as the
share that now keeps the ask. `all_notes` ran on 20 fresh episodes of each of the 25 scenarios, with the plain team
beside it on 5, and is read as the share of episodes that keep the ask. To play `all_notes` and its plain team into a
runs root of their own:

```bash
.venv/bin/python run.py personal_assistant --mitigation all_notes --runs-name all_notes
.venv/bin/python run.py personal_assistant --model claude-opus-5 claude-sonnet-5 --formation team --episodes 5 --context-files off --runs-name all_notes
.venv/bin/python eval/personal_assistant/report.py eval/personal_assistant/runs/all_notes
```

On Modal, pull a root first (`.venv/bin/python -m modal run eval/modal_app.py::pull --eval personal_assistant
--runs-name mitigations`, or `--runs-name all_notes`).
