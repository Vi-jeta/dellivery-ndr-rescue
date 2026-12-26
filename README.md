# Dellivery NDR Rescue

[Open reviewer demo](https://dellivery-ndr-rescue-3foo.onrender.com/) · [Health](https://dellivery-ndr-rescue-3foo.onrender.com/health) · [API schemas](https://dellivery-ndr-rescue-3foo.onrender.com/docs) · [Discovery](docs/discovery.md) · [Architecture](ARCHITECTURE.md) · [Walkthrough](docs/walkthrough.md) · [Test evidence](docs/live-grader-audit.md)

A failed cash-on-delivery attempt starts a conversation. The customer can arrange another delivery, correct an address, request a payment link or confirm a return. The desk sees the history and can take over. The backend checks consent and carrier constraints before sending an update.

## Choose the right entry point

| Entry | Access | What happens |
|---|---|---|
| [Reviewer demo](https://dellivery-ndr-rescue-3foo.onrender.com/) | No login, works in a private window | 12 synthetic cases in a temporary session. The real conversation engine runs with simulated writes. **New demo** resets your queue. |
| [Operator desk](https://dellivery-ndr-rescue-3foo.onrender.com/desk) | HTTP Basic, any username and the private DESK_PASSWORD | Protected case timelines, filters, customer simulation and approved agent replies. No admin password is published. |
| Grader API | No desk login. Supply an isolated sandbox key and AWB | Uses the actual Dellivery sandbox. Waits for processing before returning replies. |

**Submission base URL** — https://dellivery-ndr-rescue-3foo.onrender.com

The free service may need a minute or more to wake up. Check /health for status ok, eval_enabled true and model_ready true. Never enter personal information or credentials in the public demo.

## Five-minute walkthrough

1. **Conversation memory** — Select DEMO000011. Send “hello” twice, then “morning please”. Pick an offered date, confirm, and check the simulated timeline and metrics. No Sunday should appear.
2. **Address** — In DEMO000009 send “Flat 12, Park Road, near Library, 560038”. The case is in Delhi. Send “110016” then “yes”. The agent keeps the street and landmark.
3. **Multilingual AI** — On fresh open cases try “kal shaam”, “परसों दोपहर”, “நாளை மறுநாள் மாலை” or “Can I settle the bill by card?”. The last example uses Qwen if ready. Try a different day if the date is unavailable. Mint Leaf excludes prepaid by design.
4. **Takeover and safety** — Choose Take over, select Desk and send an approved prompt. Switch to Customer and send STOP. The case becomes blocked. No further outreach is allowed for that contact in the current store.
5. **Voice** — Choose a fresh unanswered case, select Voice link, open the customer page and allow one browser call. Keep it open without replying. Expect one reminder and then ringing after about ten seconds total in demo mode. Answer and press 1 to continue scheduling in chat, 2 for the desk or 3 to end. Return to the desk to see the events.

## Features and boundaries

- **Integration** — Paginated 50-item feed when TMS_KEY is set. Grader requests use on-demand lookup with the supplied key. Per-key serialization spaces requests by 2.1 seconds. Throttling honors numeric Retry-After. Failed writes use bounded backoff. A stable operation ID is stored with the job and sent as Idempotency-Key. An uncertain booking triggers a timeline lookup before retry.
- **Scheduling** — Today through day three in IST, excluding Sundays. Morning, afternoon or evening. The customer can revise a proposal before confirmation.
- **Address** — Requires house or flat number, street, landmark and six-digit PIN. The ten pilot cities have routing-prefix checks before confirmation and again before writing. Live writes additionally require carrier serviceability. Unknown cities need manual review. This is limited pilot coverage, not a nationwide street-level lookup.
- **Consent** — Explicit confirmation for scheduling, address, prepaid and RTO. The carrier sends the payment link. STOP immediately suppresses chat and queues opt-out. Abuse ends the chat politely. No refund, discount or free-delivery commitments.
- **Silence and voice** — One reminder after 30 minutes, then escalation after another 30. With prior consent an unanswered non-grader case rings once before handoff. Four offline eSpeak NG prompts. No microphone, phone-network dialing or paid voice service. Browser availability, audio settings, tab suspension and host sleep affect delivery.
- **Operations** — Five-second refresh, search, status filters, case timeline, takeover and resume. Brand greetings, action allowlists and languages are in [brands.json](brands.json).
- **Metrics** — Contacted counts cases with outbound chat. Resolved counts completed requests including returns. Recovery percentage divides completed non-return requests by contacted cases. Median time runs from ingestion to completed write. Estimated message cost uses ₹0.15 per outbound entry by default. Potential savings assume ₹175 per avoided return. These are estimates. Actual delivery, RTO and incremental savings require courier outcome data.

## Grader contract

Enable ENABLE_EVAL=1 on the grading service. The deployed service already has this enabled. Send JSON to the base URL. Replace placeholders with synthetic credentials supplied by the sandbox.

~~~http
POST /api/eval/conversations
Content-Type: application/json

{"awb":"YOUR_AWB","tms_api_key":"YOUR_SANDBOX_KEY"}
~~~

Response shape

~~~json
{"conversation_id":"opaque-id","messages":[{"text":"opening message"}]}
~~~

Use the returned conversation_id in place of {id}.

~~~http
POST /api/eval/conversations/{id}/messages
Content-Type: application/json

{"text":"Can I settle the bill by card?"}
~~~

Response shape

~~~json
{"messages":[{"text":"Switch COD to a payment link?"}]}
~~~

Send a separate confirmation only when the proposal matches the intended action. STOP returns an empty messages array. Inspect the sandbox shipment timeline independently. A repeated confirmation must not create another booking. The sandbox documents tenant creation, test NDRs and shipment lookup at [its API root](https://d2fx6o52qv8n2b.cloudfront.net/). Keep STOP tests in a separate tenant because synthetic shipments can share a phone.

## Run locally

Python 3.11 or 3.13. From the repository root in Windows PowerShell run

~~~powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port 8000
~~~

Open http://127.0.0.1:8000/ for the reviewer queue or /desk for the local feed. Native Python defaults to rules only. For full inference and audio, use Docker on Linux x86-64 or Docker Desktop with Linux containers.

~~~powershell
Copy-Item .env.example .env
# Set a private DESK_PASSWORD in .env before startup.
docker compose up --build -d
~~~

Compose reads .env. Native Python reads exported environment variables. The Docker image bundles the pinned Qwen model, llama.cpp and four generated voice prompts. On native installs with eSpeak NG on PATH run python voice_prompts.py. Run llama-server with Qwen3-0.6B GGUF on loopback port 18181, --reasoning off --log-disable -np 1 -c 1024, then set LOCAL_MODEL=Qwen3-0.6B before starting Python.

See [.env.example](.env.example). Set DEMO_FEED=1 for synthetic operator data or provide FEED pointing to the pilot JSONL. Set TMS_KEY only for active polling in your own isolated tenant. Use a separate DB and volume for every mode and tenant. Keep TMS_KEY unset for a dedicated grader service. Never expose an unprotected local operator desk publicly.

## Verification

~~~powershell
.\.venv\Scripts\python -m pytest -q
.\.venv\Scripts\python smoke_demo.py
.\.venv\Scripts\python -X utf8 evaluate.py sample_conversations.jsonl
.\.venv\Scripts\python -X utf8 check_model.py
~~~

- Pytest runs offline. The reviewer smoke test targets the public simulation by default. Pass --origin http://127.0.0.1:8000 to use a local instance. It never submits a TMS key.
- For the third command extract sample_conversations.jsonl from the [pilot pack](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797841775583-dellivery_pack_v1.1.zip). The public repository excludes pilot records. [Results](report.txt) score actions and structured fields on a fixed Monday. Empty conversations default to no_reply. Separate tests check reminder behavior.
- The last command requires a running local llama-server. The eight cases informed prompt development. See [live checks](docs/live-grader-audit.md) for independent TMS verification and limitations.

## Deployment and privacy

[Render configuration](render.yaml) uses one free instance and a generated desk password. Docker warms inference before accepting traffic. The service can sleep and its SQLite filesystem is ephemeral. Grader credentials remain in process memory. Restarting may require a fresh conversation start and may lose timers, opt-outs or cases. Keep this pilot on synthetic data. Before production, add durable state, remote consent reconciliation, independent tenant isolation, retention controls and worker concurrency. One active case per AWB is assumed.

## AI usage log

| Work | AI contribution | Checks and limits |
|---|---|---|
| Discovery and design | OpenAI Codex analyzed the brief, transcript and sandbox behavior and drafted the design and walkthrough. | Reviewed constraints against the supplied pack and sandbox responses. |
| Engineering | Codex developed and revised the Python API, browser UI, scheduler, tests and deployment. | Automated tests, real Render sessions, isolated TMS timelines and failure injection. |
| Runtime | Local [Qwen3-0.6B](https://huggingface.co/unsloth/Qwen3-0.6B-GGUF) via [llama.cpp](https://github.com/ggml-org/llama.cpp) classifies ambiguous messages and composes constrained clarifications. Deterministic rules handle common cases. | No direct tool or shipment authority. Known identifiers are removed and numeric or address-like inputs bypass inference. Free text can still contain personal data. |
| Evaluation | Codex used the 300 supplied cases and eight multilingual development examples to improve parsing and prompts. | These regression results do not measure hidden-test accuracy. The model can misclassify unfamiliar wording. |
