# Dellivery submission and walkthrough

Verified 26 December 2026 against public commit 2527218.

## Submission fields

- GitHub repository https://github.com/Vi-jeta/dellivery-ndr-rescue
- Live application and grader base URL https://dellivery-ndr-rescue-3foo.onrender.com
- Reviewer login — no credentials required for synthetic data at the root URL. Never publish the operator password.
- Health https://dellivery-ndr-rescue-3foo.onrender.com/health
- API docs https://dellivery-ndr-rescue-3foo.onrender.com/docs
- GitHub creation time 22 December 2026 at 12:09:46 UTC (17:39:46 IST). Compare with the event portal unlock time.

## Final verification

On 26 December 2026 the anonymous root opened and the protected desk returned 401. Both grader endpoints returned 200 for valid requests. Fresh isolated TMS fixtures produced one address update, one return, one payment link, one reattempt and one opt-out. Duplicate confirmation did not duplicate the booking. The live reviewer demo also passed repeated greetings in all four languages, Qwen payment inference, a mismatched PIN followed by correction, one voice reminder and the call routing checks.

## Evidence and limits

| Area | Evidence |
|---|---|
| Discovery | docs/discovery.md covers the desk, courier, customer and brand, targets, pilot exclusions and incident handling. |
| TMS | Key-specific throttling, paginated feed, retry delays and timeline reconciliation. A unit test simulates the server accepting a write and losing the response. |
| Agent | The deployed demo retained morning, excluded Sunday and offered the remaining dates. Live English, Hinglish, Hindi and Tamil replies checked. Local Qwen handles ambiguous intent. |
| Write-back | Verified both public hooks and all five sandbox event types. See [live grader audit](live-grader-audit.md) for synthetic timelines and duplicate confirmation checks. |
| Ops | Public simulated queue, filters, metrics, timeline, approved templates and takeover. Real operator data requires authentication at /desk. |
| Safety | STOP during takeover suppressed subsequent chat. Known identifiers removed before inference, sensitive patterns bypass it. No third-party model API. Free text is sensitive. |
| Engineering | 33 automated tests passed. Supplied 300-row in-sample regression passed for scored fields. Hidden tests unknown. Public Git history pattern scan found no known key or common credential patterns in 87 objects. |
| Bonus | Native Hindi and Tamil replies verified. Sandbox PIN lookup returned serviceable for 560038 and unserviceable for 999999. Public simulation rejects 999999. Opt-in automated browser calls in four languages. No phone-network dialing. |
| Operations limits | Render free instance can sleep. Local state and timers can be lost on restart. Keep the application warm by opening it before the walkthrough. |

## Two-minute live walkthrough

1. Open the root URL without signing in. Use New demo for a fresh synthetic desk. Show the metrics and pick the first unreachable shipment.
2. Send “no can you please reattempt the delivery” and then “morning please”. Select an offered date and confirm. Show the resulting simulated timeline and change in recovery metrics.
3. Choose an address case. Send “Flat 12, Park Road, near Library, 560038”. The demo shipment is in Delhi. Send “110016” and then “yes”. Explain the distinction between simulated coverage and the evaluator’s live serviceability check.
4. Try “कल शाम” and “நாளை காலை” on different open cases. The agent should reject Sunday if applicable. Take over a case, send a desk template, and enter STOP as the customer.
5. Explain that the two assessment hooks use the supplied tenant key, await carrier actions and never give the LLM credentials or write access.

## Interview prompts

**Wrong reschedule** — “Ritu, we scheduled the wrong slot. I’ll ask dispatch to hold the affected attempt, verify the customer’s confirmation against the IST date and TMS timeline, and check whether a duplicate exists. I’ll update you in 30 minutes. We’ll confirm a correction only after dispatch verifies it, inspect other affected cases and add a regression test before resuming.”

**Trade-offs** — Polling recovers dropped webhooks. The model classifies ambiguous intent. The server owns approval and write-back. Prioritize one correct booking and one reminder over aggressive outreach. Before production use durable state, remote consent checks, full tenant isolation, retention controls and a reliable customer channel.

**Week one** — Track first contact within 30 minutes, delivery versus matched manual cases, reattempt success, RTO, median and p90 resolution, duplicate bookings, missed opt-outs, agent handoffs by language and actual cost per incremental delivery. Four-week targets are RTO below 24%, reattempt success above 70% and median resolution below two hours. A recovery request is only a leading indicator.


## Voice bonus walkthrough

Choose a fresh unanswered case. Select Voice link and open the customer page. Allow one browser call and leave that page open without sending a chat reply. A reminder is followed by ringing at about ten seconds in demo mode. Answer and select 1 to continue scheduling in the desk chat, 2 for desk help or 3 to end. The call never confirms a booking. Render sleep, browser background restrictions and connectivity can affect delivery.
