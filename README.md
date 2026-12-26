# Dellivery | Rescue desk

A single-process pilot for failed COD deliveries. The browser combines a desk inbox with a customer simulator. Messages stay in the app. An opt-in automated voice call runs in a separate customer browser. There is no WhatsApp provider or phone-network connection.

## Reviewer access and feature status

[Open the live demo](https://dellivery-ndr-rescue-3foo.onrender.com/) · [Health](https://dellivery-ndr-rescue-3foo.onrender.com/health) · [API](https://dellivery-ndr-rescue-3foo.onrender.com/docs) · [Architecture](ARCHITECTURE.md) · [Discovery and incident walkthrough](docs/discovery.md)

**Test login** — No sign-in required at /. Each tab gets a temporary synthetic queue with the same agent, takeover, history and metrics. Use New demo to reset. Keep personal data out. /desk requires HTTP Basic with any username and the private DESK_PASSWORD. There is no shared admin password. Both evaluator routes work without desk credentials. Use the site origin as the grader base URL.

| Area | Status |
|---|---|
| Discovery | Scope, targets, risks, first-week plan and wrong-slot role play in docs/discovery.md |
| TMS | On-demand sandbox lookup and write-back for grading. Scheduled polling requires TMS_KEY. |
| Chat | English, Hinglish, Hindi and Tamil. One reminder, escalation, explicit confirmation and STOP. |
| Desk | Filter, timeline, approved human templates, takeover, contact and recovery metrics. |
| Brand policy | Sample greetings by tone, languages and action allowlists in brands.json. Mint Leaf excludes prepaid. |
| Bonus | Native Hindi and Tamil script. Live PIN serviceability before address write. Opt-in outbound browser IVR, four offline speech prompts and pilot city checks. No telephone dialing. |
| Limits | Free instance may sleep and lose local state. Cold starts can take a minute or more. No guaranteed production SLA. |

### Quick demonstration

1. Type “no can you please reattempt the delivery”, then “morning please”. Pick a valid day. Confirm and inspect the simulated timeline.
2. Open another case. Try “कल शाम” or “நாளை காலை”. Choose an alternative if tomorrow is Sunday. For an address demo use “Flat 12, Park Road, near Library, 999999”, confirm, then correct the PIN.
3. Select Take over, switch to Desk and send an approved prompt. Resume the bot or test STOP. The browser demo uses the same local policy as the grader but writes only to its own simulation.

## Start on Windows
Extract the zip, open PowerShell in the directory containing app.py and run

    python -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements.txt
    .\.venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port 8000

Visit http://127.0.0.1:8000 for the demo, /desk for the loaded dataset and /docs for API schemas. [Environment template](.env.example) lists settings. Export them in your shell before startup. The Python process does not automatically read .env. Python 3.11 tested. The public source includes 12 synthetic examples. The local ZIP includes 2,000 masked shipments. Place ndr_events.jsonl next to app.py to load an alternate feed before first launch. Offline mode never contacts Dellivery. SQLite persists across restarts. Use a new DB path for a fresh run. Keep one process and one replica.

## Three-minute walkthrough
1. Select an open shipment. Send “tomorrow evening” or “kal shaam”. If tomorrow is Sunday choose another day within three days. Read the proposed date and send “yes”. Watch the queued request become simulated.
2. On a new shipment send “House 14, Green Park, near SBI ATM, 11001” then “110016” and “yes”. In offline mode 999999 models a rejected PIN. Live mode checks serviceability before writing.
3. Try “UPI link bhej do” or “I never ordered this”. Confirm only after reviewing the proposal. TMS handles payment links.
4. Take over another chat. Select Desk to send an approved template. Resume the bot to process future customer replies. Send STOP even during takeover. The phone is suppressed locally before remote sync.
5. Unanswered chats receive one reminder after 30 minutes and transfer to a human after another 30. Answered chats stay with the assistant through idle periods. Repeating a message never triggers takeover. These intervals are pilot assumptions. The first message is created at ingestion. A backlog cannot meet the original 30-minute target retroactively.

## Sandbox
The supplied v1.1 pack documents https://d2fx6o52qv8n2b.cloudfront.net/ . Create an isolated tenant once if needed. Keep its key private.

    $tenant = Invoke-RestMethod -Method Post -Uri https://d2fx6o52qv8n2b.cloudfront.net/v1/sandbox/tenants -ContentType application/json -Body '{"name":"My pilot"}'
    $env:TMS_KEY = $tenant.api_key
    $env:DESK_PASSWORD = Read-Host "Desk password"
    .\.venv\Scripts\python -m uvicorn app:app

Use any username with that password. The key switches to sandbox.db and enables actual sandbox writes. Never reuse a DB across tenants or modes. Feed polling scans open pages of 50, repeats after 60 seconds and deduplicates by AWB. This assumes a single active case per shipment. Later NDRs for a previously imported AWB require lifecycle support before production. A single worker spaces requests 2.1 seconds apart, honors numeric Retry-After and backs off on failures. Do not share the key with competing workers.

Chat state and the outbound job commit together. A unique client message id suppresses repeats. Each job retains the same Idempotency-Key across failures and restarts. The reattempt note carries that key. On uncertain retry the worker checks shipment history first. Matching bookings resolve without a POST, conflicting bookings enter review. Other writes rely on sandbox deduplication. After five unsuccessful attempts inspect the timeline manually. Do not generate a fresh booking to bypass review. STOP suppresses future chat locally even if the opt-out call fails. A request already in flight may finish. The client brief takes precedence over the sample annotation suggesting a final STOP acknowledgement.

## Language and privacy
English, Hindi, Hinglish and Tamil use localized replies. The Docker service starts a real Qwen3-0.6B model with llama.cpp on loopback. Explicit scheduling, STOP, confirmation, safety and address processing run in code. Ambiguous messages use grammar-constrained model inference. The model classifies intent and can compose a clarification from approved multilingual sentence fragments. Greetings, tracking questions and interruptions preserve context without waiting for inference. It never receives the TMS key, case record or history. Numeric, contact-like and likely address inputs bypass inference. Known customer name and city tokens are removed. Free text can still contain names. Model inference stays inside the container with request logging disabled. Protect the desk database and limit access to its transcripts.

On Windows run llama-server with a Qwen3 GGUF file on 127.0.0.1 port 18181 using --reasoning off --log-disable -np 1 -c 1024. Set LOCAL_MODEL=Qwen3-0.6B in the FastAPI process and run python check_model.py for the eight real inference checks. Without LOCAL_MODEL the app uses rules only. The 300-case report is a separate rules regression. Both suites informed development and neither measures hidden-test accuracy.

### Render pilot

[Deploy the blueprint](https://render.com/deploy?repo=https://github.com/Vi-jeta/dellivery-ndr-rescue). Use a single instance. render.yaml enables ENABLE_EVAL, generates DESK_PASSWORD and loads synthetic examples. Open the service Environment page to retrieve the desk password. Use any username. Check /health for eval_enabled and model_ready. Grader requests need no desk password. Do not send real customer data. Free instance storage is ephemeral and in-memory grader credentials do not survive restarts. Repeat the start request if sessions expire. For persistent storage mount /data on a paid service and confirm billing first.

The Linux runtime and model are checksum-pinned in Dockerfile. See [llama.cpp](https://github.com/ggml-org/llama.cpp) and [Qwen3 GGUF](https://huggingface.co/unsloth/Qwen3-0.6B-GGUF). Check RAM and cold-start behavior before assessment.

## Evaluation
    python -m pytest -q
    python -X utf8 evaluate.py sample_conversations.jsonl

For public clones, download sample_conversations.jsonl from the [official pilot pack](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797841775583-dellivery_pack_v1.1.zip) and extract it first.

report.txt covers all 300 supplied examples, including action, day offset, slot, address fields and malformed PIN prompts. The fixed Monday isolates relative dates from Sunday restrictions. These examples informed the rules. This is an in-sample regression, excluding prose expected_behaviour annotations, live writes and linguistic quality. Empty turns default to no_reply. Separate tests exercise the scheduler and lost-response path.

### Official grader mode

Set ENABLE_EVAL=1, DEMO_FEED=0 and a strong DESK_PASSWORD before startup. Leave TMS_KEY unset on a dedicated grading instance. These two routes bypass desk authentication only when enabled. Run behind HTTPS with one persistent process. Disable the flag after grading. Use synthetic sandbox credentials only.

    POST /api/eval/conversations
    {"awb":"YOUR_AWB","tms_api_key":"YOUR_SANDBOX_KEY"}

    POST /api/eval/conversations/{id}/messages
    {"text":"tomorrow evening"}

Use the returned conversation_id for {id}. Confirm with yes. Both responses include messages as a list of text objects. The second waits for write completion and reconciliation. STOP returns no outbound text. Evaluator keys remain in memory. Repeat the start request after restart to reattach credentials and resume outstanding work. The dashboard shows evaluation cases to trusted operators. Do not log HTTP request bodies or access URLs. Restrict external access to the grader window.

See [discovery and walkthrough](docs/discovery.md). The authenticated desk includes a customer simulator and a template-based takeover mode. Evaluator customers send messages through the grader endpoints.

## Hosting and measurement
    docker build -t rescue .
    docker run --rm -p 127.0.0.1:8000:8000 -e DESK_PASSWORD -v rescue-demo:/data rescue

Set DESK_PASSWORD in the shell first. Use a separate volume for sandbox. For a hosted pilot use a private Docker service, persistent /data, HTTPS, a strong password and one replica. Keep DB files private. Add role-based access, retention, encrypted storage, provider authentication and monitoring before handling real customers. The simulator shares operator privileges and must never be linked directly to customers.

Contacted counts first outreach. Resolved counts completed requests including returns. Rescued % divides completed non-return requests by contacted shipments. Median resolution runs from local ingestion to completed write. The UI refreshes every five seconds. Recovery requests count successful or simulated non-return writes. ₹175 is the midpoint of ₹150–200 freight. MESSAGE_INR defaults to an illustrative ₹0.15 per outbound message. Potential savings assume every recovery avoids a return. Neither actual savings nor delivery success is established. To evaluate the four-week pilot, join final courier outcomes to compare RTO against 31% baseline and <24% target, reattempt delivery above 70%, median resolution under two hours and actual all-in cost per rescued shipment against ₹10.

### Docker Compose and verification

Set DESK_PASSWORD and run `docker compose up --build -d`. The default binds to localhost and starts empty. For grading set ENABLE_EVAL=1 before startup. For a synthetic demonstration use DEMO_FEED=1 on a separate volume. For continuous polling supply TMS_KEY on a separate installation. GET /health reports process availability. Use HTTPS at the reverse proxy and disable request logging. Install the optional local classifier separately if required. The default rules work without a model.

Tests include multilingual sample replay (separate command), split address collection, slot correction, negation, serviceability rejection, STOP, one reminder, takeover suppression, duplicate confirmation and simulated response loss. Sandbox smoke tests observed REATTEMPT_SCHEDULED once after two confirmations, ADDRESS_UPDATED, PAYMENT_LINK_SENT, RTO_CONFIRMED and CUSTOMER_OPTED_OUT on synthetic shipments. An initial address trial with 110001 did not update the timeline. A separate trial with 560038 succeeded. The serviceability endpoint is authoritative for coverage. The app validates pilot city routing prefixes and retains the original city. Route cross-city changes to an operator.



## AI usage log

| Stage | AI assistance | Validation |
|---|---|---|
| Discovery and design | OpenAI Codex read the pilot brief and transcript, mapped constraints and drafted the discovery note and architecture. | Checked the feed, PIN shape and timeline against sandbox responses. |
| Implementation | Codex generated and revised FastAPI, SQLite jobs, browser UI, Docker configuration and tests. | Pytest, sample replay, syntax checks and Render smoke tests. |
| Model selection | Qwen3-0.6B via llama.cpp classifies ambiguous intent and composes constrained clarification replies locally. Codex tuned the prompt using eight multilingual examples. | Initial 2/8 improved to 8/8 on those development examples. No held-out accuracy claim. |
| Evaluation and limits | Codex used the supplied examples to refine rules. The model never receives tools or write credentials. | 300/300 is in-sample and excludes hidden cases, prose quality and final delivery. See report.txt. |


## Free outbound browser voice

Select an unanswered case at /, click **Voice link** and open the customer screen. Choose **Allow one browser call**. Keep that tab open. In the synthetic demo the scheduler sends one reminder after five seconds and rings about five seconds later. Answer to hear the recorded instructions. Press 1 to arrange another delivery in chat, 2 to request the desk or 3 to end. Option 1 never books a shipment. Return to the chat to pick and confirm a slot. A chat reply, STOP or takeover stops ringing. A missed call routes to the desk. Use a fresh case to repeat.

The operator route /desk uses a 30-minute reminder and another 30 minutes before calling. A private two-hour invitation must be opened and accepted in the customer browser. Only trusted recipients should receive the URL. No calls to phone numbers, paid APIs, microphone or background push. Browser autoplay, connectivity, device muting, free-host sleep and tab suspension can affect ringing. Evaluator cases never generate calls. The Docker build synthesizes generic prompts with eSpeak NG. For native development install eSpeak NG and run python voice_prompts.py before starting the app.

## City checks

coverage_area.py maps the ten pilot cities to the three-digit routing prefixes in the supplied feed. Bangalore, Bombay, New Delhi and Madras aliases are supported. The policy checks the original city before confirmation and rechecks the proposed city and PIN before writing. Unsupported cities go to manual review. A mismatch retains the street and landmark for correction. The operator or grader TMS flow additionally checks serviceability. Public simulation performs local validation only. A prefix match is not proof of street-level coverage or a nationwide postal directory.
