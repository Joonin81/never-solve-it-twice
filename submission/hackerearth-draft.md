# HackerEarth submission draft

**Project name**  
Never Solve It Twice

**Theme**  
Never Solve It Twice — Agentic support

**Project description**

Never Solve It Twice is a customer-support prototype that uses Meko to share previously approved fixes. A writer role records synthetic approved resolutions in a Meko datapack. When a ticket arrives, a follow-up role searches Meko, extracts facts and supporting quotes from the ticket text, and checks whether one approved fix fits the reported conditions. The app marks incomplete, contradictory, or ambiguous cases for human review.

The demo compares reports about wrong CSV timestamps. For a scheduled export that still uses UTC after a workspace time-zone change, the app recommends the approved fix when a manual export shows the correct local time. When both exports are wrong or the manual export has not been checked, it escalates. In a run on 20 synthetic tickets from the dataset used in rule development, the app recommended the correct fix for 2 of 10 repeats and escalated the other 8 repeats and all 10 comparison cases.

The recorded demo video uses Meko Local with SQLite, and the updated prototype (`meko_support_triage.py`, `demo_server.py`) was also verified end-to-end against Meko Cloud (`https://mcp.mekodata.ai/mcp`, datapack `demo-support`) with all 5 demo scenarios passing.

| Submission field | Value to enter |
| --- | --- |
| Recorded demo video URL | https://github.com/Joonin81/never-solve-it-twice/releases/download/v1.0/Never-Solve-It-Twice-demo.mp4 |
| Project presentation | Upload `Never-Solve-It-Twice.pptx` |
| Working prototype or live demo URL | https://joonin81.github.io/never-solve-it-twice/ |
| Public source repository URL | https://github.com/Joonin81/never-solve-it-twice |

**Optional documentation**  
Use the repository README for setup, architecture, and the measured results. [ContextCon submission guide](https://www.hackerearth.com/community/challenges/hackathon/contextcon-remember-everything/)
