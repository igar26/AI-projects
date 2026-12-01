# Week 3 project framework — Little Plans

## Overview

Little Plans helps parents coordinate playdates: identify a connected friend, find shared calendar availability, choose a time, review an invitation, and obtain the recipient parent's acceptance. It builds on the existing local scheduler instead of replacing the family accounts or calendar data.

| Framework field | Implementation |
| --- | --- |
| Agent goal | Find shared free playtimes and bring the parent an invitation to review. |
| Surface | Local web app with Overview, AI Planner, Calendar, Connections, and Invitations. |
| Control flow | Clarify → identify connection → search calendars → show options → parent chooses → pause for approval → recheck → send → recipient accepts. |
| Tools | Three read tools: planning context, connected friends, and shared availability. Invitation sending is a separate approved graph action. |
| State | SQLite conversation snapshots and LangGraph checkpoints; persisted approval interrupts; recent message history and prior search constraints. |
| Hard limits | No disconnected-child access, no other parents' private event details, no model-generated SQL/code, no invitations from the agent without approval, and no automatic acceptance. |
| Human involvement | Clarify missing intent, select a suggestion and meeting place, review the immutable draft, approve or cancel. Recipient separately accepts or declines. |
| Failure handling | Tool errors feed back into the loop; six-decision cap; model timeout/outage saves the request; changed calendars block writes and offer fresh searches; duplicate sends are suppressed. |
| Success measure | Target: complete an approved invitation in under two minutes on at least 8 of 10 representative tasks. This target has not yet been measured. |

## Data and model

The data consists of locally entered parent accounts, child profiles, PLAY-code connections, in-app invitations, and optionally imported individual `.ics` events. Demo families and browser-test data are synthetic. No external dataset is required. The model uses the user's saved Codex CLI ChatGPT login. Synthetic live validation exercised the structured decision and calendar-tool loop.

## Coding prompts and iterations

Actual user requests guiding this build included:

- Make connections discoverable and replace end-date entry with a play duration.
- Add a fictional connection for a demo.
- Enhance the scheduler into an agent project matching the Week 3 brief.
- Use the existing Codex login to power the agent.

Implementation iterations included child-scoped connection lists, a duration selector, a separate approved invitation workflow, persisted conversations/checkpoints, a five-screen redesign, and clearly labeled scripted demo scenarios. Live testing exposed stale availability being reused from an earlier turn; the revised workflow carries prior search constraints but requires fresh availability checks. Browser testing exposed stale state after another parent accepted; navigation now refreshes account state.

## Evaluation and observations

The automated tests verify workflow behavior, authorization, persistence, retries/cancellation, conflicts, and rendering. Browser testing uses an isolated temporary database and two browser sessions to exercise both parent roles. Live model validation uses synthetic names and records. These checks do not establish a statistical model-accuracy rate or the timing target.

The main learning is that scheduling correctness belongs in deterministic tools and database transactions. The model interprets intent and chooses the next read action, while humans control writes and the app revalidates availability immediately before mutations. A polished chat interface alone would not meet the assignment's requirements for state, error handling, and human handoff.

## Submission checklist

- Copy the overview, framework, actual prompts/iterations, and observed results into the required Google Doc; add your own reflections.
- Record the live app using VIDEO_GUIDE.md, keeping the video under five minutes.
- Review and upload the source code to your chosen GitHub repository. Exclude databases, virtual environments, credentials, and logs.
- Add your actual Google Doc, video, and GitHub URLs to the course submission form. This build does not submit the assignment or publish the repository automatically.
