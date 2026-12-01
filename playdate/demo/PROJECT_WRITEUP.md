# Little Plans — AI Playdate Coordinator

## Project overview

Little Plans is a local web application that helps parents coordinate playdates without repeated scheduling messages. A parent describes a plan in everyday language, and the agent identifies the connected friend, checks shared availability, and presents time options. The parent selects a time and meeting place and reviews an invitation before approving it. The other parent then accepts or declines inside the app.

I chose the Week 3 “bring your own use case” option and the code-based build track. The project extends an existing family scheduler with a real tool-using agent, persistent conversations, a durable human-approval step, and failure recovery. It demonstrates a complete workflow from initial intent to an accepted playdate.

## Agent one-liner

My agent helps parents coordinate playdates in a web app, replacing repeated messages about friends and schedules. It autonomously uses three read tools to identify connected friends and find shared calendar availability, hands control to the parent before an invitation is sent, and requires the recipient's separate acceptance before booking both calendars. My evaluation target is an approved invitation in under two minutes on at least eight of ten representative tasks; this target has not yet been measured.

## User workflow

1. A parent signs in, adds or selects a child, and connects to a known family using that child's PLAY code.
2. The parent asks, for example: “Find a two-hour playdate with Jamie tomorrow between 1 pm and 6 pm.” Names in examples are fictional.
3. The agent asks a clarification if important details are missing, identifies the connected child, and searches both calendars through validated tools.
4. The app displays up to three shared free times and a visible log of the tool actions and results.
5. The parent chooses a suggestion, supplies the meeting place and optional note, and reviews the exact invitation.
6. The approval workflow pauses until the parent explicitly approves or cancels. Approval triggers another calendar check before the invitation is sent.
7. The recipient parent accepts or declines. Acceptance checks availability again and reserves both calendars in one transaction.

## Agent framework

| Field | Implementation |
| --- | --- |
| Goal | Find shared free playtimes and prepare an invitation for parent approval. |
| User surface | A web app with Overview, Plan with AI, Calendar, Connections, and Invitations. |
| Agent pattern | A single agent with a bounded decision/tool loop and a separate approval graph. |
| Read tools | get_planning_context, list_connections, and search_times. |
| Approved write | Send an invitation only after explicit parent approval. Recipient acceptance is a separate user action. |
| State | Conversation messages, selected child, prior search constraints, suggestions, tool activity, and review drafts persist in SQLite. LangGraph checkpoints retain workflow state and approval interrupts. |
| Hard limits | Ownership and connection checks are enforced in Python. Friend event descriptions are not returned by availability tools. The agent cannot send, accept, connect, import, or run arbitrary SQL/code through its tool catalog. |
| Human handoff | Ask for missing intent, let the parent select and review details, and pause before sending. The recipient separately approves the reservation. |
| Failure handling | Tool errors return to the agent for correction or clarification. Step limits and model timeouts stop runaway requests. Changed calendars block sending and offer fresh searches. Cancellation and duplicate-send suppression protect writes. |
| Evaluation | Verify end-to-end workflow completion and safe failure behavior. The timing and success-rate targets remain unmeasured. |

## Architecture and technology

The backend uses Python, LangChain Core tools, LangGraph, Pydantic, and SQLite. The frontend uses HTML, CSS, and JavaScript. The model connection uses the Codex CLI with the server owner's saved ChatGPT login; no API key is embedded in the source.

The planning graph alternates between a structured model decision and validated read tools. It permits up to six model decisions and up to three tool calls per decision. Each model decision has a 120-second timeout. The model interprets intent and chooses the next read action; deterministic Python code checks ownership, connections, duration, date limits, and calendar availability.

The agent returns suggestions rather than directly sending an invitation. Choosing a time and place creates a review draft. A separate LangGraph workflow uses a persisted approval interrupt. Resuming that workflow with approval rechecks calendars and performs an idempotent invitation write inside a transaction. A stale time is rejected instead of being sent. The recipient's acceptance also checks and reserves both calendars atomically.

Application records and graph checkpoints are stored in separate local SQLite files. Conversations and drafts survive refreshes and restarts. The UI exposes tool results and statuses, not hidden model reasoning. Native Codex tool surfaces are disabled for the decision subprocess; the application executes its own narrow scheduling tool catalog.

## Data and privacy

There is no external training dataset or RAG/vector database. The app uses parent-created profiles, PLAY-code connections, invitations, and optional one-time imports of individual timed calendar events. Tests and demonstration scenarios use synthetic accounts, names, schedules, and meeting places.

The sample schedule adds labeled swimming, soccer, library, arts-and-crafts, and playground entries. Samples count as busy time, skip existing conflicts, and can be removed without deleting real events. Example sample playdates are illustrative calendar entries; they do not send invitations or imply acceptance by another parent.

The submission source excludes local account/calendar databases, checkpoint stores, virtual environments, authentication files, calendar exports, logs, and recordings. Local runtime data may contain personal information and must not be uploaded. Real AI planning sends the scoped conversation, selected child/friend names, search constraints, and tool results through Codex; it is not entirely offline. Friend availability tools do not expose private event titles.

## How I used AI coding tools

I used Codex to inspect the existing scheduler, implement the tool-using workflow, redesign the interface, and build verification around the approval and failure paths. I guided the implementation through concrete user requests and reviewed the resulting application behavior.

Prompts and requests used during development included:

- Make connections easier to find and let me add a friend through their child's PLAY code.
- Replace the separate end date with the number of hours to play.
- Add a fictional connection for a demo.
- Enhance the current project to meet the Week 3 agent brief, with saved state, approval, and recovery from errors.
- Use my existing Codex login to power the agent.
- Populate the calendar with realistic sample activities, increase small text, and standardize the icons.

These are user-facing development requests, not a claim that the project was written without assistance.

## Iterations and lessons

The first scheduler had a rule-based helper and a long page that made connections difficult to discover. I introduced child-specific connection lists, a simpler duration selector, and a five-section layout before adding the model-driven workflow.

Live testing exposed stale availability being reused from a prior conversation turn. I changed the workflow to preserve prior search constraints while requiring fresh availability checks. This keeps follow-up context without treating an earlier free time as a current guarantee.

Browser testing exposed stale calendar state when another parent accepted an invitation. Navigation now refreshes the account state so the accepted event appears when returning to the calendar.

Failure scenarios were added for missing details, calendar conflicts, and model outages. They are clearly labeled scripted demonstrations. The real AI mode was separately tested through Codex. This distinction helps demonstrate error paths without representing scripted results as live model performance.

The interface was refined with consistent outline SVG icons, a weekly calendar, visible planning activity, at least 14px small text, responsive navigation, and removable sample activities. These changes make the workflow easier to understand and demonstrate.

The main lesson was that scheduling correctness belongs in tools and database transactions. The model is useful for interpreting requests and choosing the next read action, while humans control approval and deterministic code protects writes.

## Verification and observed results

Sixteen Python automated tests passed. Coverage includes parent-to-parent acceptance, child-specific connections, durable approval interrupts, cancellation, duplicate-send suppression, changed calendars, empty availability, missing details, model outages, account authorization, tool-error recovery, step limits, conversation persistence, sample ownership, conflict skipping, and preservation of real events when removing samples.

JavaScript syntax and rendering checks passed. Browser tests passed at 390px, 768px, and 1440px widths, exercising registration, profiles, demo connections, saved approval after refresh, sending, recipient acceptance, calendar imports, conflict recovery, removable sample schedules, readable calendar text, and consistent navigation icons.

A live Codex planning run with synthetic family data identified a connected friend, searched shared availability, and produced three time options. These observations verify that the live connection and workflow work; they do not establish a statistical model-accuracy rate, production reliability, or the two-minute target.

## Limitations and next steps

The app is a localhost prototype. It does not provide external messaging, continuous Google/Apple calendar synchronization, venue recommendations, or automatic recipient acceptance. The calendar importer supports individual timed events in UTC or device-local time; recurring, all-day, and named-timezone entries require conversion first.

Public hosting would require HTTPS, session expiry, account recovery, rate limiting, connection approval/revocation, deletion controls, and deployment configuration. The current local server uses one configured Codex login. Future work would include per-user model credentials or a managed backend, more natural-language evaluations, and measured end-to-end completion times.

## Demo plan

The five-minute walkthrough shows the dashboard, a child-specific connection, a live AI search, suggested times, parent approval, recipient acceptance, and calendar reservation. It then uses a labeled scripted conflict scenario to show a blocked send and fresh search, followed by a brief view of the model-outage fallback. The recording finishes with the architecture and one concrete implementation lesson.

## Code

Source: https://github.com/igar26/AI-projects/tree/week3-little-plans/playdate

The repository README contains setup commands, architecture details, verification instructions, and known limits. The demo guide contains the recording outline. The actual Google Docs and video Drive links must be created and shared before submitting the form.
