# HackerEarth submission draft

**Project name**  
Never Solve It Twice

**Theme**  
Never Solve It Twice — Agentic support

**Project description**

Never Solve It Twice is a customer-support prototype that uses Meko to share previously approved fixes. A writer role records synthetic approved resolutions in a Meko datapack. When a ticket arrives, a follow-up role searches Meko, extracts facts and supporting quotes from the ticket text, and checks whether one approved fix fits the reported conditions. The app marks incomplete, contradictory, or ambiguous cases for human review.

The demo compares reports about wrong CSV timestamps. For a scheduled export that still uses UTC after a workspace time-zone change, the app recommends the approved fix when a manual export shows the correct local time. When both exports are wrong or the manual export has not been checked, it escalates. In a run on 20 synthetic tickets from the dataset used in rule development, the app recommended the correct fix for 2 of 10 repeats and escalated the other 8 repeats and all 10 comparison cases.

The recorded implementation uses Meko Local with SQLite. The result reflects that environment.

| Submission field | Value to enter |
| --- | --- |
| Recorded demo video URL | [INSERT VIDEO URL AFTER UPLOAD] |
| Project presentation | Upload `Never-Solve-It-Twice.pptx` |
| Working prototype or live demo URL | [INSERT REVIEWER-ACCESSIBLE DEMO URL] |
| Public source repository URL | [INSERT PUBLIC GITHUB REPOSITORY URL] |

**Optional documentation**  
Use the repository README for setup, architecture, and the measured results.

Verify the local Meko setup's eligibility and replace the URL placeholders before publishing. [ContextCon submission guide](https://www.hackerearth.com/community/challenges/hackathon/contextcon-remember-everything/)
