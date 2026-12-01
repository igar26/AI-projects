# A five-minute Week 3 demo

1. **0:00–0:35 — Problem and overview.** Show the dashboard and explain that parents normally coordinate friends and schedules through messages. State the agent's job and the human approval boundary.
2. **0:35–1:10 — Data and connections.** Select a child, show their PLAY code and connected friends. Explain that each child has their own connections and private event details are not exposed.
3. **1:10–2:20 — Live agent.** In Plan with AI, ask: “Find a two-hour playdate with [a connected friend] tomorrow between 1 pm and 6 pm.” Show actual context/connection/calendar tool results and the suggested times. If the agent needs clarification, answer it. Use a fresh conversation to avoid old demos being confused with a live run.
4. **2:20–3:10 — Human approval.** Select a time, enter a meeting place, review, and approve. In a private browser window use the demo parent's login to accept. Show the calendar reservation for both children.
5. **3:10–4:15 — Failure recovery.** Use the clearly labeled scripted conflict scenario. Prepare a draft, simulate the demo friend's calendar change, approve to demonstrate that sending is blocked, and find fresh times. Briefly show the model-outage scenario and manual fallback.
6. **4:15–4:55 — Architecture and learning.** Show the README diagram: bounded LangGraph loop, LangChain tools, SQLite state/checkpoints, and approval interrupt. Explain how Codex helped build the app and name one actual iteration: fresh checks after stale availability or cross-parent calendar refresh.

Prepare the demo family and test the live request before recording. Keep private details and terminal authentication output off screen. Scripted scenarios demonstrate failure paths; distinguish them from the live model run. Do not claim an evaluation success rate or timing result until you measure it.
