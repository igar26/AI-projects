# Little Plans — AI Playdate Coordinator

A Week 3 agent project that helps parents find a shared free time, review an invitation, and coordinate a playdate. Existing family accounts, child profiles, PLAY codes, and calendars are retained.

**One-liner:** Little Plans helps parents coordinate playdates in a web app by finding shared availability through calendar tools and preparing invitations for human approval. The evaluation target is an approved invitation in under two minutes; this is a target, not a measured success claim.

## Run locally

Python 3.12 is recommended. From the repository root:

```sh
cd playdate
python3.12 -m venv .venv312
source .venv312/bin/activate
python -m pip install -r requirements-lock.txt
codex login status
# If needed:
codex login
python server.py
```

Open **http://localhost:8000**. On Windows use `py -3.12 -m venv .venv312`, then `.venv312\Scripts\activate.bat` in Command Prompt or `.venv312\Scripts\Activate.ps1` in PowerShell.

The agent uses the saved **Codex CLI ChatGPT login**, not an API key. A recent CLI with `exec`, structured output, ephemeral mode, and the listed feature switches is required. It is discovered on PATH or in the matching VS Code extension. Set `CODEX_BIN` to an absolute executable path if discovery fails. Optional `CODEX_MODEL` selects a model available to your account; otherwise Codex uses its default. Set these in the terminal before starting the server; this app does not load `.env` files. AI mode needs internet and available account usage. Demo scenarios and the manual planner work without model access after dependencies are installed.

## Use the app

1. Sign in with your existing account or create a parent account, then select a child profile.
2. Open **Connections**. Share your child's PLAY code with a family you know, or enter their child's code. Connections are scoped to the selected child. Codes connect calendars immediately; playdates still require acceptance.
3. Open **Plan with AI**. Try: “Find a two-hour playdate with Jamie tomorrow between 1 pm and 6 pm.” If details are missing, the agent asks. Search windows are limited to 14 days, durations to ½–6 hours, and suggested playtimes to 08:00–20:00 in your device timezone.
4. Choose a suggested time, enter a meeting place and optional note, and click **Review invitation**.
5. Read the exact details and click **Approve and send invitation**. A calendar check runs again before sending. No calendar is reserved yet.
6. The other parent signs in, opens **Invitations**, and accepts. Acceptance atomically checks and reserves both calendars.

Use **Calendar** for a weekly view or a one-time `.ics` import. Times use the device timezone; storage uses UTC. Imports support individual timed UTC or device-local entries, with explicit end times. Recurrences, all-day entries, and named timezones require expansion/conversion first. The manual planner remains available under **Prefer to plan it yourself?** and also includes review before sending.

Conversations, tool activity, suggested times, and approval drafts survive refreshes and server restarts. Open Plan with AI to restore the latest conversation, or choose another from **Saved conversations**. The selector shows the latest 15 conversations for the selected child; prompts use up to 16 recent messages, and the application retains up to 40 messages per conversation. Search constraints carry into follow-ups, but availability is checked again. A new instruction invalidates older unapproved drafts. If a server stops during a model request, retry the saved request; it is not automatically resent.

## Presentation polish and sample schedule

Overview and Calendar include **Add sample schedule** for the selected child. It adds five future calendar entries in the device timezone: swimming, soccer, a library visit, an arts-and-crafts playdate, and a playground playdate. Each entry is labeled **Sample**; example playdates are illustrative calendar entries, with no invitations sent or acceptance implied.

Samples count as busy time in availability searches. Existing occupied times are skipped, and repeated additions on the same day do not create duplicates. **Remove sample activities** deletes only that child's tagged samples, preserving imported events and accepted playdates. Adding or removing samples requires the signed-in parent who owns that child.

The UI uses a shared 24px outline SVG icon family for navigation, actions, and status indicators. Small labels, activity logs, and calendar details use at least 14px text, including on mobile.

## Agent architecture

```mermaid
flowchart TD
    P[Parent request] --> D[Codex structured decision]
    D -->|tool request| T[Validated LangChain read tools]
    T --> S[(SQLite calendars)]
    T --> D
    D -->|question| P
    D -->|suggestions| C[Parent chooses time and meeting place]
    C --> I[LangGraph approval interrupt]
    I -->|cancel| X[No invitation sent]
    I -->|approve| R[Recheck calendars in a transaction]
    R -->|conflict| F[Find fresh times]
    F --> C
    R -->|free| V[Idempotent invitation write]
    V --> A[Other parent accepts]
    A --> B[Atomically reserve both calendars]
```

The single agent uses a bounded LangGraph decision/tool loop with three LangChain tools: `get_planning_context`, `list_connections`, and `search_times`. Python enforces ownership, connections, dates, duration, and availability. Tool errors are returned to the model so it can correct its request or ask for clarification. The loop permits six decisions and up to three tool calls per decision. A model decision has a 120-second timeout; a full run can take longer than that. The activity panel shows tool results, not hidden model reasoning.

The Codex subprocess receives a JSON tool catalog and scoped conversation data through stdin. It runs in an ephemeral temporary directory with a read-only sandbox, personal configuration/rules ignored, and native shell, apps, browser, computer-use, multi-agent, code-mode-host, and web search disabled. Python executes the supplied scheduling tools; model-generated text is never executed as code or SQL.

`playdate.sqlite3` contains accounts, calendars, conversation snapshots, and immutable approval drafts. `playdate-agent.sqlite3` stores LangGraph checkpoints, including the review interrupt. Approval resumes the interrupt; the actual write is transactional and idempotent even if a response is lost or the graph retries. Friend tools return availability and names, never private event titles. Real AI mode sends the selected child/friend names, parent messages, search constraints, and tool results through Codex; it does not send account passwords or private event descriptions. Tracing is not configured by the app.

## Week 3 demo

Under **Plan with AI → Week 3 demo scenarios**, choose a scenario. This explicitly creates a fictional demo parent and Jamie profile and connects them to the selected child. These scenarios use **scripted decisions**, clearly labeled in the UI; they do not count as live LLM tests. Calendar searches and invitation writes still use the actual app tools.

- **Find shared times:** choose a time, review, and approve. The demo panel displays a parent login you can use in a private window to accept the invitation.
- **Ask for missing details:** demonstrate a clarification instead of invented duration.
- **Recover from a conflict:** choose a time and prepare a draft. Click **Demo: make this time busy before approval**, then approve. The send is blocked. Click **Find fresh times** and choose another option. Only the demo friend's calendar is changed by this simulation. This scenario searches two days ahead so it can be shown separately from the happy path.
- **Model unavailable:** show the saved request, error, retry action, and manual-planning fallback.

Demo credentials are intentionally known local test credentials, shown in the demo panel and saved with the demo conversation. Do not reuse them for a real account. Demo creation and invitations remain in the local database until removed; simulation does not delete or reset your real calendar.

See [the five-minute recording guide](demo/VIDEO_GUIDE.md) and [the project framework](demo/PROJECT.md).

## Verification

From this folder with the virtual environment active:

```sh
python -m unittest discover -s tests -v
node --check static/app.js
node tests/test_ui.js
```

Tests use temporary databases. They cover parent-to-parent acceptance, child-specific connections, durable approval interrupts, cancellation, duplicate-send suppression, changed calendars, empty availability, missing details, model outages, account authorization, tool-error recovery, bounded loops, and conversation persistence. JavaScript checks cover all screens, duration math, HTML escaping, and demo labeling.

Optional browser verification uses Chrome and Playwright. In a separate terminal, run `python tests/qa_server.py` to start an isolated app on port 8001 with a temporary database. Install the test-only browser dependency using `npm install`, then run `npm run test:browser`. This checks registration, profiles, demo connections, approval after refresh, invitation acceptance in a second browser session, imports, conflict recovery, and navigation at desktop/tablet/mobile sizes. Screenshots are saved to your system temporary folder.

Live Codex validation has also found three shared time options using synthetic family data. Automated mocked tests establish control flow and access checks; they do not measure natural-language accuracy or establish the two-minute target.

## Limits

This is a localhost prototype, not a production family service. It still needs HTTPS, session expiry, account recovery, rate limiting, connection approval/revocation, deletion controls, and deployment configuration before public hosting. Each parent using this server shares its configured Codex login. There is no public family directory, external messaging, venue search, continuous calendar synchronization, or automatic acceptance. Meeting places are supplied and reviewed by the parent. Model output may still misunderstand a request; review the exact invitation before approving it.

## Submission materials

- [Exact Google Form fields and next steps](demo/SUBMISSION.md)
- [Full project write-up](demo/PROJECT_WRITEUP.md)
- [Word document for Google Docs import](demo/Little-Plans-Project-Writeup.docx)
- [Submission privacy review](demo/PRIVACY_REVIEW.md)
- [Five-minute video guide](demo/VIDEO_GUIDE.md)

The published source does not contain local accounts, calendars, graph checkpoints, recordings, or Codex authentication files. The privacy review describes its scope and the existing repository-history limitation.

## References

- [Codex non-interactive mode](https://learn.chatgpt.com/docs/non-interactive-mode)
- [LangGraph interrupts](https://docs.langchain.com/oss/python/langgraph/interrupts)
- [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
