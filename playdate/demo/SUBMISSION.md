# Week 3 submission — Little Plans

## Exact form fields

Form: https://forms.gle/waBYFkkf5xxmcouV9

| Form field | What to enter |
| --- | --- |
| Email / record response email | Your course registration email; enter it in the form, not in this repository. |
| Full Name | Your course registration name. |
| Email Address | Your course registration email. |
| GitHub Repository Link | https://github.com/igar26/AI-projects/tree/week3-little-plans/playdate |
| Video Demo Drive Link | Record a video of five minutes or less, upload it to Google Drive, and paste the actual shared viewing link. |
| Project Documentation Drive Link | Upload Little-Plans-Project-Writeup.docx to Google Drive, open it with Google Docs, and paste the actual shared viewing link. |

The branch URL above is the intended submission location; verify it is reachable after the push. For a form that accepts only a repository root, use https://github.com/igar26/AI-projects and explain in the Google Doc that the Week 3 implementation is under `playdate` on the `week3-little-plans` branch.

Set both Drive items to **Anyone with the link → Viewer**, as required by the form, and test each link in a signed-out/private window. Only share a sanitized demo video and project write-up. Localhost URLs and local file paths are not usable submission links.

The form currently displays an AI Builder deadline of October 25, 2026, 11:59 PM Pacific, and a certification deadline of November 11, 2026, 11:59 PM Pacific. Those dates have passed as of November 30, 2026; confirm late-submission eligibility with the course team. The form page is still viewable; this does not establish whether a late response will be accepted.

## Project details for introductions or optional notes

**Title:** Little Plans — AI Playdate Coordinator

**Use case:** Bring your own use case: family scheduling and playdate coordination.

**Build track:** Track 2 — code-based agent using LangChain and LangGraph.

**Agent pattern:** A single agent with a bounded decision/tool loop, persistent state, and a separate human-approval workflow.

**Short description:** Little Plans helps parents coordinate playdates by interpreting a natural-language request, identifying a connected friend, checking both calendars, and presenting shared free times. A parent chooses a time and meeting place and approves the invitation before it is sent. The recipient parent separately accepts, and the app checks and reserves both calendars atomically. Conversations and review drafts survive refreshes, and conflicts or model failures have clear recovery paths.

**Technology:** Python 3.12, LangChain Core tools, LangGraph graphs and SQLite checkpoints, Pydantic validation, SQLite application storage, vanilla HTML/CSS/JavaScript, and the Codex CLI using a saved ChatGPT login. Browser verification uses Playwright and Chrome.

**Validation:** 16 Python tests passed, JavaScript syntax/render checks passed, and browser workflows passed at 390, 768, and 1440 pixels. A live Codex run found three shared time options using synthetic family data. These results do not establish a measured accuracy rate or two-minute completion target.

**Code location:** `playdate/`.

**Google Doc content:** Use PROJECT_WRITEUP.md or upload Little-Plans-Project-Writeup.docx. The document includes the overview, data, agent framework, actual coding prompts, iterations, validation, and observations required by the brief.

**Recording outline:** VIDEO_GUIDE.md.

## Before submitting

1. Open the pushed GitHub branch URL and confirm the README and source are visible.
2. Upload the write-up and share its real Google Docs/Drive link.
3. Record and upload the demo video, keeping it under five minutes.
4. In the video, use fictional accounts and child profiles. Avoid showing real names, calendar details, login credentials, email addresses, shell paths, or authentication screens. Demonstrate the live AI mode and identify the scripted failure scenarios accurately.
5. Verify Drive viewer access in a private window, fill in your own name/email, and submit the form yourself.

A Google Doc link, video link, and form response are not created automatically by the source-code check-in. Do not enter placeholder links as if they were uploaded artifacts.
