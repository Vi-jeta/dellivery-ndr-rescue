# Dellivery NDR rescue architecture

~~~mermaid
flowchart TD
  Feed[TMS open NDR pages] -->|poll when TMS_KEY is set| Store[(Operator SQLite)]
  Grader[Evaluation client] -->|AWB and sandbox key| Lookup[Tenant scoped lookup]
  Lookup --> Store
  Store --> Bot[Conversation state and templates]
  Bot <-->|ambiguous replies only| Q[Local Qwen3 classifier]
  Desk[Authenticated operator] <--> Store
  Bot -->|one reminder then silence and opt-in| IVR[Private browser voice session]
  IVR -->|keypad| Bot
  Bot --> Gate{Allowed and confirmed?}
  Gate -->|yes| Jobs[Transactional jobs]
  Gate -->|needs details| Bot
  Bot -->|STOP| Block[Suppress phone immediately]
  Block --> Jobs
  Jobs --> Limit[Per-key throttle and retry]
  Limit -->|validate PIN or inspect timeline| TMS[Sandbox TMS]
  Limit -->|POST with Idempotency-Key| TMS
  TMS --> Store
  Review[Public demo] --> Isolated[(Session SQLite)]
  Isolated --> Sim[Same policy and simulated writes]
~~~

## Contracts and state

Each shipment has a timeline of roles, message text and Unix timestamps. The first event records the carrier attempt time. Dates follow IST. Outbound chat is represented by messages in the web UI. The evaluator receives synchronous JSON. The operator UI refreshes every five seconds.

| Table | Key | Stored state |
|---|---|---|
| cases | Internal AWB | Phone suppression key, shipment snapshot, language, draft, proposal, timer, status and timeline |
| seen | AWB + caller message ID | Deduplication for desk submissions |
| blocked | Tenant-scoped phone for grader cases, phone for single-tenant polling | STOP suppression |
| jobs | Stable operation ID | AWB, action, payload, state, attempts and next due time |

The evaluator indexes cases by key fingerprint and AWB. Raw API keys and conversation handles live in process memory. Retries use the same persisted operation ID. A reschedule embeds that ID in its note. After an uncertain response, read the timeline before another POST. A matching note completes reconciliation, a conflicting booking goes to review. Other writes depend on TMS idempotency. The web chat records a proposal before confirmation. STOP immediately blocks local messages and queues remote opt-out. One reminder follows 30 minutes of silence. Another 30 minutes moves the case to the desk.

## Decisions and trade-offs

- Polling covers dropped webhooks. One worker spaces calls by 2.1 seconds per key and honors numeric Retry-After. A moving feed can shift pages. Repeated scans catch omissions.
- Local inference avoids a paid API. The model returns a constrained intent and can compose a clarification from approved openings and questions. The assistant never transfers on repetition. Explicit requests, policy restrictions, write failures or two unanswered contact windows can require desk intervention. The backend validates dates, checks serviceability and owns writes. Numeric and address-like messages bypass model inference. Known name and city tokens are stripped. Free text can still contain identifiers. Treat the database and operator timeline as sensitive.
- SQLite transactions simplify a one-replica pilot. The shared lock can delay concurrent turns during inference. Free Render storage is ephemeral. Restarts can lose conversations, reminders and local opt-outs. Reopen the evaluator conversation after a restart. Use durable storage, remote suppression checks and a tenant-aware worker queue before real outreach.
- The public demo uses isolated, temporary databases with a one-hour idle expiry checked on access. No TMS calls originate from the demo. Operator and evaluator data are separate from reviewer sessions.
- Treat completed recovery requests as a leading indicator. Measure final delivery, incremental rescues and actual cost from courier outcomes and a control cohort. See [discovery](docs/discovery.md).
