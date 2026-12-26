# Dellivery · live grader audit

26 December 2026 · Render · revision 5751770 · Free Qwen3-0.6B

**Result** — Both production grader routes returned HTTP 200. Each final check below used the public deployment, a sandbox tenant key, a newly created synthetic NDR or a verified synthetic rerun fixture, and an independent read of the TMS timeline. No real customers were contacted. The reviewer demo was not used to prove write-back.

## Final unseen set

These four conversations were written after the last code change and run against a new tenant. Every initial timeline contained DELIVERY_FAILED. Each gained exactly one expected event.

| Language | Customer turns | Confirmed TMS event |
|---|---|---|
| English | My label missed the unit. Full address: Unit 4C, Crescent Gardens, near Elm Pharmacy, 400013 → That's correct | ADDRESS_UPDATED · Unit 4C, Crescent Gardens, 400013 |
| Hinglish | Roommates se check kiya, kisi ne order nahi kiya. Parcel wapas le jao please. → Haan wapas bhej do | RTO_CONFIRMED |
| Hindi | खुले रुपये नहीं हैं, मुझे भुगतान लिंक मिल सकता है क्या? → लिंक भेज दीजिए | PAYMENT_LINK_SENT |
| Tamil | நான் ஊருக்குச் சென்றிருந்தேன். நாளை மறுநாள் மாலை வர முடியுமா? → சரி, செய்யுங்கள் → சரி, செய்யுங்கள் | REATTEMPT_SCHEDULED · 28 December 2026, evening, exactly once |

Separate isolated opt-out test — STOP → क्या आप अभी भी वहाँ हैं? → STOP. All three responses contained zero messages. The TMS recorded CUSTOMER_OPTED_OUT once.

## What the first runs caught

The first round failed four of five expected writes. The agent missed confirmations, misinterpreted a QR request or retained a Tamil label in the address. STOP passed. Sample shipments in that tenant shared a phone number, so opt-out also suppressed other fixtures. Retests used replacement fixtures. A second four-case set passed three initially. The missed English payment consent prompted a second fix. Those examples became regressions and do not count toward the final unseen set.

## Corrected regressions on the final deployment

- English — Monday after lunch, followed by two polite confirmations. The carrier recorded one afternoon booking on 28 December.
- Hinglish — QR request followed by “Haan ji, kar do”. The carrier recorded one payment link.
- Hindi — refusal followed by “हाँ जी, वापस भेजिए।” The carrier recorded one return.
- Tamil — 999999 rejected, corrected to 560038. The carrier recorded one corrected address. The sandbox checks coverage, not whether the PIN matches the original city. Cross-city corrections still require review.
- English — UPI request followed by “Please send the link” twice. One payment event.

## Scope and limits

30 automated tests and 300 supplied policy regressions passed. Lost-response recovery was verified with a simulated timeout. This live run tested duplicate confirmations without forcing the external TMS to drop responses. These are scenario results, not an estimate of hidden-test accuracy. The free host can sleep and lose local state. The grader must use its own sandbox credentials. Keep private keys out of the submission.

Public origin https://dellivery-ndr-rescue-3foo.onrender.com

- POST /api/eval/conversations with awb and tms_api_key
- POST /api/eval/conversations/{id}/messages with text


## Follow-up verification · release 2527218

The live operator and grader service now validates the ten pilot city prefixes. In a fresh sandbox tenant, the evaluator rejected 560038 for a Mumbai shipment. An affirmative response did not alter the timeline. After correction to 400013 and two confirmations the timeline showed DELIVERY_FAILED and one ADDRESS_UPDATED. Carrier serviceability remains required.

The live browser demo passed opt-in, reminder, ringing, answering and keypad selection. Independent HTTP checks passed redelivery routing, desk transfer and cancellation after STOP. The four WAV responses contained non-silent audio of 10.0–11.9 seconds. Spoken quality was not independently graded. This uses an open, opted-in browser and does not place a telephone call. All 33 local tests and 300 scored sample replays passed.


## Final regression on 2527218

Replayed the four previously unseen cases with fresh fixtures, plus STOP in a separate tenant. This is a regression run, not a new holdout sample. All five passed through the deployed endpoints. Carrier timelines each gained exactly one intended event. The Tamil booking was for 28 December 2026 evening. The second confirmation returned an empty message list. STOP, a follow-up and repeated STOP all returned empty message lists. Verified all four deployed audio files, reminder and call states, redelivery routing, human routing and STOP cancellation. Local tests passed 33/33 and sample policy checks passed 300/300.
