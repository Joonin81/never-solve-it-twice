# Never Solve It Twice

A ContextCon support-triage prototype that uses Meko to retrieve approved fixes. It recommends reusing a fix only when one candidate's required facts agree with what the customer reported. If the facts are incomplete or conflict, it marks the case for human review.

## Run the local demo

1. Start official Meko on Linux or WSL and wait for its context engine to be ready. This prototype was tested with Meko Local 1.20261126.1 on Ubuntu 24.04 WSL. Install and startup instructions are in the [Meko quick start](https://docs.mekodata.ai/quick-start/).
2. In the local Meko UI, create a fresh datapack named `demo-support`. Open the UI with `meko ui`. Use a dedicated datapack because loading the demo writes ten synthetic approved fixes.
3. From this repository's root, run the following commands in the same Linux or WSL shell as Meko. The Python app uses the standard library. Keep the token in the shell environment and out of source files.

```bash
export MEKO_API_TOKEN="$(meko token --json | python3 -c 'import json, sys; print(json.load(sys.stdin)["token"])')"
python3 -B demo_server.py --port 8765 --base-url http://127.0.0.1:7777 --datapack demo-support
```

Open [the local demo](http://127.0.0.1:8765), select **Load approved fixes**, and try two presets. The scheduled-only CSV error should reuse S01. The similar ticket where both exports are wrong should go to a human reviewer. The UI sends the title and body to the same fact extraction and decision logic as the CLI.

### CLI and tests

Keep the same token in the environment and adjust the Meko URL if it uses a different port.

```bash
python3 -B meko_support_triage.py --base-url http://127.0.0.1:7777 --datapack demo-support seed
python3 -c 'import json; t=json.load(open("triage-demo-cases.json"))[0]["ticket"]; print(json.dumps({k:t[k] for k in ("subject","message")}))' |
  python3 -B meko_support_triage.py --base-url http://127.0.0.1:7777 --datapack demo-support decide
python3 -B -m unittest discover -p test_support_fact_extractor.py -v
```

## How it works

1. A writer role stores summaries from [the approved-fix catalog](approved-fixes.json) in a Meko datapack.
2. A follow-up role queries Meko with the new ticket's title and body.
3. A rule-based extractor records supported facts and copies the corresponding phrases from the body. The triage logic checks a retrieved candidate against the local catalog and requires every fact for exactly one approved fix to match. The result includes the reused source or the reason for escalation.

## Evaluation

| Check | Observed result |
| --- | --- |
| Meko retrieval in a separate 18-ticket run | The correct record ranked first on 9 of 9 repeat tickets. All 9 comparison tickets also returned candidates. |
| End-to-end decisions on the 20-ticket synthetic evaluation split | 2 of 10 repeat tickets reused the correct fix, and 8 escalated. All 10 similar or new tickets escalated. No ticket reused an incorrect fix in this run. |
| Five browser-demo scenarios exercised through the decision flow | 2 expected reuses and 3 expected escalations. |

The [synthetic ticket set](support-tickets.csv) informed the English extraction rules. These measurements show the current behavior on these inputs. The app still escalates many valid repeats, and its performance on independent customer inquiries is unmeasured.

The tested setup uses [Meko Local with SQLite](https://docs.mekodata.ai/concepts/what-is-meko/). Eligibility of this setup under the [ContextCon Meko and YugabyteDB guidance](https://www.hackerearth.com/lp/challenges/contextcon) remains unverified.
