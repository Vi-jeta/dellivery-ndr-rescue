# Dellivery NDR rescue | Discovery and pilot decision

## Who needs what

A customer who missed a COD delivery needs a short conversation in a familiar language and a way to correct an address or payment issue. A courier needs one reliable instruction before the next run. The 40-person Gurugram desk needs a shared queue and the ability to interrupt automation. Brand operations and finance need evidence of delivered orders and lower return costs.

The brief reports that 18% of COD shipments fail on their first attempt. Agents call from a spreadsheet, reach roughly 35%, and sometimes reach the customer after return processing begins. Each return costs ₹150–200 in freight. The pilot brands report 31% RTO. Confirm its denominator with Ritu before comparing it with first-attempt failure or the NDR cohort.

## Proposed workflow and boundaries

Poll open NDRs, because the kickoff identified dropped webhooks. Record the failed attempt and open a conversation for each eligible AWB. Ask for a slot, corrected address, payment link consent or return confirmation. Check the PIN before writing. Allow today through day three in IST except Sundays. Keep STOP suppression across the tenant, end abuse politely, and escalate after one unanswered reminder. Pilot assumption: remind after 30 minutes and transfer after a further 30. The desk owns ambiguous outcomes and exceptions.

Pilot scope covers the web chat simulator, approved templates, sandbox writes and audit history. Include opt-in browser voice for unanswered cases. Exclude phone dialing, refunds, discounts, payment collection, production WhatsApp transport and carrier dispatch changes. The first release assumes one active NDR per AWB and one application replica. Use a separate deployment per operating tenant. Confirm cutoff times, repeat attempts, allowed brand actions and escalation ownership before extending the pilot.

## Measurement plan

Start with one consenting brand and a comparable manual cohort. Track assignment by AWB, brand, reason, city and language. Check daily for unequal mix and allow both groups the same delivery window.

| Measure | Definition and target |
|---|---|
| Contact | First outbound within 30 minutes of failure for every eligible case. Track customer replies separately against 35% historical reach. |
| RTO | Returned orders divided by mature eligible shipments, same denominator as baseline. Below 24% after four weeks from 31%. |
| Reattempt success | Delivered reattempts divided by mature scheduled reattempts. Above 70%. |
| Resolution | Median failure to confirmed decision under two hours. Also report open backlog and p90. The desk measures chat start to write completion separately. |
| Economics | Actual messaging, inference and desk costs divided by incremental deliveries versus control. Review costs above ₹10 per rescue. Estimate gross freight avoided using ₹150–200 per incremental delivery. |

Week one, reconcile all writes against TMS, audit opt-outs, duplicate bookings, unsupported promises and incorrect slot or language selections daily. Inspect a stratified sample of successful and failed conversations. Monitor 429s, timeouts and time to desk takeover. Pause affected automation on any duplicate booking or post-STOP outreach. A recovery request is a leading indicator. Final delivery and RTO require a courier outcome join.

## Incident walkthrough

“Ritu, we scheduled the wrong slot. I’ve paused automation for this shipment and asked dispatch to check the courier run. I’ll compare the customer’s confirmation, IST date, operation ID and carrier timeline before requesting a correction. We’ll contact the customer through an approved channel if permitted, confirm the corrected slot with dispatch, and update you within 30 minutes.”

Preserve the timeline. Check other cases with the same parser or retry path. Add a regression case and verify the fix against a synthetic shipment before resuming.
