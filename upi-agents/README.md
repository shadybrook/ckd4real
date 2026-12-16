# UPI for AI agents: research and design

*Status: research and design only. No code, accounts, credentials or money were involved. Written 2026-12-16.*

> In one line: an AI agent can't open a bank account (it has no PAN, no Aadhaar and no mother's maiden name), so it can never *own* money on UPI. It can only *borrow authority* from a KYC'd human, inside limits the human set and can revoke. Every design below is a different way of writing that loan agreement.

---

## 1. The question

How can an AI agent pay over UPI so an Indian user can tell it "reorder groceries", "book the cab" or "pay the ₹349 renewal" and have it done, safely, with the user in control?

What makes a good answer:
- It runs on UPI rails that exist today or are clearly coming, with no new regulation needed.
- The user stays the KYC'd account holder; the agent acts as a delegate.
- There are hard limits the agent cannot argue its way past (per payment, per period, per merchant, an expiry date).
- The user can revoke instantly, every payment can be audited, and disputes have a path to resolution.
- A small team can build it. That means going through a PA/PG or a TPAP/PSP-bank partner, because direct NPCI membership is not an option.

---

## 2. What exists today

### 2.1 Building blocks on the UPI rails

| Primitive | Who starts each debit | Limits (verify against the current NPCI circulars) | Agent fit |
|---|---|---|---|
| **Plain UPI (intent, QR or collect)** | Payer enters UPI PIN every time | Normal UPI limits (₹1 lakh for most purposes) | ✅ Works now. The agent prepares the payment and the human approves with the PIN. Safe, but a human is still in the loop. Collect requests for P2P were phased out, so use intent or merchant collect. |
| **UPI Lite** | Payer, from an on-device wallet with no PIN for small amounts | About ₹1,000 a payment, ₹5,000 wallet balance (figures from memory, verify) | ⚠️ The balance lives on the user's *device* and is tied to the payer app. There is no API for a third-party agent to spend it. Not usable for agents. |
| **UPI Autopay (e-mandate)** | **Merchant**, against a mandate the user approved once | No AFA up to ₹15,000 a debit; ₹1 lakh for insurance, MF and credit-card bills. First debit always needs AFA. Pre-debit notification required. ([RBI E-mandate Framework 2026](https://www.rbi.org.in/Scripts/FS_Notification.aspx?Id=13374)) | ⚠️ Built for recurring payments to one merchant. The mandate belongs to the merchant, not the agent. Good for "keep my subscriptions paid", useless for "buy from whoever is cheapest". |
| **UPI Reserve Pay (SBMD, Single Block Multiple Debit)** | **Merchant**, against funds the user blocked once | Up to ₹10,000 blocked, valid up to 90 days, many debits, no pre-debit notice ([Razorpay docs](https://razorpay.com/docs/payments/recurring-payments/upi-reserve-pay), [Pine Labs FAQ](https://www.pinelabs.com/docs/online-payments/upi-reserve-pay/faqs)) | ✅ for a *single-merchant* agent, where the agent platform is the merchant or works inside one. Issuers currently allow about one SBMD mandate per user, and bank coverage is patchy. |
| **UPI Circle: partial delegation** | Secondary user starts the payment; **primary user approves each one with their PIN** | Normal UPI limits | ✅ The approve-on-phone pattern, built into the rails. Purpose code 87 ([Oracle FLEXCUBE UPI docs](https://docs.oracle.com/en/industries/financial-services/banking-payments/14.8.2.0.0/inuug/upi-circle-partial-delegation-apis.html)). |
| **UPI Circle: full delegation** | Secondary user pays on their own, within limits | ₹15,000 a month and ₹5,000 a payment per delegation, set when the user grants it ([NPCI GFF-2024 release](https://www.npci.org.in/PDF/npci/press-releases/2024/NPCI-Press-Release-RBI-Governor-Launches-Key-Digital-Payment-Initiatives-at-Global-Fintech-Festival-2024.pdf), [Circle FAQ](https://npci.org.in/what-we-do/upi-circle/faqs)) | ✅✅ **The right primitive: delegation on the payer's side, usable at any merchant.** Originally for KYC'd humans (family members). |
| **UPI Circle for IoT devices and software profiles** (NPCI circular, 8 Oct 2025, reported) | A device or *software profile* acting as delegate | Reported as ₹15,000 a month per device or profile ([Khaitan ERGO note, Nov 2025](https://www.khaitanco.com/sites/default/files/2025-11/ERGO%20-%20Enabling%20Agentic%20Payments%20%20on%20UPI%20Rails%20-%2020%20November%202025.pdf)) | ✅✅✅ **An AI agent is a "software profile".** This is the closest thing to a legal home for an agent on UPI today. The circular text itself was not retrieved: **get it first** (see open questions). |

### 2.2 NPCI agentic-payment initiatives

- **ChatGPT pilot (Oct 2025, GFF 2025):** NPCI, Razorpay and OpenAI, with Axis Bank and Airtel Payments Bank. BigBasket was the demo merchant. Reports say it combined Circle-style delegation with Reserve Pay limits, and the user approved payments ([Inc42](https://inc42.com/buzz/npci-to-launch-agentic-payments-on-upi-report/), [CashlessConsumer](http://watch.cashlessconsumer.in/posts/2026-09-06-fintech-weekly-deep-dive/)).
- **Claude pilot (Feb 2026, India AI Impact Summit):** NPCI, Razorpay and Anthropic, run as a closed user group. Users set a limit and delegate up to ₹15,000. Zomato, Swiggy/Instamart and Zepto were named as merchants. It was marketed as "no app switch, no PIN, no OTP" after setup, with instant revocation ([BusinessToday](https://www.businesstoday.in/amp/technology/news/story/npci-anthropic-test-ai-driven-shopping-pilot-using-upi-payments-516761-2026-02-18)). *Inconsistency:* ₹15,000 is more than the ₹10,000 Reserve Pay cap, so the pilot probably uses the Circle software-profile limit. Not confirmed.
- **Unified Agent Protocol (UAP), reported by Reuters on 1 Sep 2026:** a framework for agents to make *small* UPI payments **without approving each one**, built on UPI Circle and Reserve Pay. It includes user-set rules, audit trails, identity checks, an **agent registry** to verify and monitor agents (reported around 10 Sep), and a liability framework that is still "to be detailed". It was expected around GFF in Sep 2026, but **as of Nov 2026 no launch or public spec could be confirmed** ([Yahoo/Reuters syndication](https://finance.yahoo.com/technology/ai/articles/india-eyes-ai-driven-upi-084800065.html), [Startup Fortune](https://startupfortune.com/indias-npci-is-building-a-protocol-to-let-ai-agents-pay-on-upi/), [Stellagent](https://stellagent.ai/insights/india-npci-unified-agent-protocol-upi)).

> Translation: NPCI is building the road, has run two test drives with big partners, and hasn't published the traffic rules yet. That shapes the strategy: **build the parts that will be needed whatever UAP finally says.**

### 2.3 Comparable efforts on cards

- **Mastercard Agent Pay:** India's "first fully authenticated agentic payment" was shown at the Feb 2026 summit, using Axis and RBL cards on Swiggy/Instamart. It relies on agent-specific tokens, passkeys and explicit user consent ([BusinessToday](https://www.businesstoday.in/technology/news/story/mastercards-agentic-commerce-is-ready-for-indian-requirements-says-nitendra-rajput-517471-2026-02-23), [Biometric Update](https://www.biometricupdate.com/202602/mastercard-brings-agentic-commerce-vision-to-india)).
- **Visa Intelligent Commerce:** agent tokens, issuer-side spend controls, and Visa Payment Passkeys for RBI AFA ([Visa developer](https://developer.visa.com/use-cases/visa-intelligent-commerce-for-agents)).
- **Know-Your-Agent:** Visa, Mastercard and Ant International are working on interoperable agent identity ([Business Recorder](https://www.brecorder.com/news/40438815)). It is the card-world counterpart of NPCI's agent registry.
- **Lesson to carry over:** the pattern has converged. A scoped credential is issued for the agent, the user consents once with strong auth (a passkey), the issuer enforces the limits, and the agent's identity is verifiable. Card tokens in India are tied to one device or merchant under RBI tokenisation rules, which makes cross-merchant agent tokens awkward. UPI's payer-side delegation (Circle) avoids that problem, which is a real structural advantage for UPI.

---

## 3. Regulatory constraints

1. **KYC: the agent can't be an account holder.** RBI KYC Master Directions require a natural or legal person. Software can be at most a delegate *inside* the user's KYC perimeter (Circle) or a merchant-side mandate *against* the user's account (Autopay, Reserve Pay). Hence the one-line summary at the top.
2. **Authentication:** the RBI Authentication Directions 2025 ([press release](https://website.rbi.org.in/web/rbi/-/press-releases/rbi-issues-directions-on-framework-on-authentication-mechanisms-for-digital-payment-transactions)) require two factors for every digital payment unless it is exempt, with compliance due 1 Apr 2026. The legal path to "no PIN each time" is therefore **one strongly authenticated grant (a mandate, block or delegation) followed by debits that fall under that exemption**. An agent typing the user's UPI PIN is never an option. It would break NPCI and bank rules and the safety rules of this design.
3. **Limits are rules, not settings:** Circle full delegation allows ₹5k a payment and ₹15k a month; Reserve Pay ₹10k for 90 days; e-mandate ₹15k without AFA. Agent policy can only be *stricter* than these.
4. **Who can integrate:** only NPCI members (banks, and TPAPs through a PSP bank) touch UPI directly. A startup's options are (a) a payment aggregator or gateway (Razorpay, Cashfree, PayU, Juspay) on the merchant side; (b) partnering with a TPAP or bank that exposes Circle delegation; (c) becoming a TPAP, which is heavy: PSP-bank sponsorship, NPCI certification and market-share caps.
5. **Merchant-of-record trap:** if the agent platform collects money from the user and then pays merchants itself, it is handling funds for others. That needs **RBI Payment Aggregator authorisation** (and an escrow account), and it also raises GST and consumer-law questions. Avoid it, or partner with someone who already holds the licence.
6. **DPDP Act 2023:** the agent processes purchase history and payment metadata, so it needs purpose-limited consent, a clear notice, data minimisation and honoured erasure requests. Payment data must stay in India under RBI's 2018 data-localisation circular.
7. **Disputes and liability:** UPI disputes go through UDIR and the bank or TPAP. When an agent buys the wrong item, *nobody has yet written down who pays*: user, agent platform, merchant or PSP. UAP promises a liability framework. Until then the platform should **contractually take on agent-error losses up to the delegation cap.** This builds trust and caps exposure at ₹15k a user a month.

---

## 4. Candidate architectures

All of them share the same **agent-side policy layer** (the "Mandate Broker", §5). They differ in which rail does the actual debit.

### A. Approve on phone (intent / partial delegation)
The agent builds the cart and creates a UPI payment request: a PG order with UPI intent or QR, or a Circle partial-delegation request. The user gets a push notification, reviews "₹412 to Zepto (verified merchant)" and enters the PIN.
- **Pros:** works **today** with any PG, needs no special NPCI access, carries zero unauthorised-debit risk, and there is no liability question.
- **Cons:** the human is the bottleneck. It's an agent with training wheels, so 3 a.m. tasks and fully hands-off ones are out.
- **Build effort:** low. A PG merchant account plus a notification/deep-link UX.

### B. Merchant-side mandate (Reserve Pay / Autopay)
The user blocks, say, ₹5,000 for 30 days *for a specific merchant*. The agent tells that merchant's backend to debit against the block.
- **Pros:** no PIN per order, real UPI rails, available now through Razorpay, Cashfree and Pine Labs.
- **Cons:** **one merchant per mandate**, and issuers currently allow about one SBMD per user. The agent has to be the merchant or be integrated with it. Customer revocation goes through the merchant, which is clumsy.
- **Best for:** a vertical agent such as "my Swiggy agent", or the platform's own subscription billing.

### C. Payer-side delegation (UPI Circle software profile, later UAP)
The user adds "MyAgent" as a delegate in their UPI app (BHIM, a TPAP or a bank app) with a limit such as ₹3,000 a month and ₹1,000 a payment, valid 30 days. The agent holds a delegate credential (a device-bound key at the partner TPAP) and pays **any UPI merchant** inside those limits. The bank enforces the caps, and the user can revoke in their own app.
- **Pros:** works across merchants, the issuer enforces the limits, it matches NPCI's direction and the Claude pilot, and the user controls it in an app they already trust.
- **Cons:** **needs a TPAP or bank partner** that exposes software-profile delegation APIs (no public self-serve option today). The rules are still forming (UAP, the agent registry). The low caps cover groceries, not iPhones.
- **Build effort:** high in partnerships, medium in engineering.

### D. Merchant-of-record or wallet (the agent platform pays merchants)
The user tops up a balance or pays the platform, and the platform buys with its own cards or UPI.
- **Pros:** works at any merchant, including ones without UPI, and gives full control.
- **Cons:** needs **PA/PPI licensing** or else an illegal escrow, plus GST and consumer liability, all on top of being a reseller. **Not recommended.**

### Comparison

| | A. Approve on phone | B. Reserve Pay | C. Circle delegation | D. Merchant of record |
|---|---|---|---|---|
| Available to a startup now | ✅ | ✅ (one merchant) | ⚠️ needs partner | ❌ licence |
| Payments without the human | ❌ | ✅ | ✅ | ✅ |
| Works across merchants | ✅ | ❌ | ✅ | ✅ |
| Limits enforced by | human | issuer | **issuer** | platform |
| Revoke | n/a | via merchant | **user's UPI app** | platform |
| Fit with the regulatory direction | high | medium | **highest** | low |
| Blast radius if the agent is compromised | ₹0 | block amount | delegation cap | whole wallet |

---

## 5. Recommendation

**Build a rail-agnostic Mandate Broker. Ship A first, add B for one anchor merchant if a partner appears, and aim for C as the destination.**

Approach A on its own is a glorified QR generator, and C on its own is a partnership deck with no product. Together they make a product that works on day one and graduates to real autonomy as soon as a TPAP opens Circle software-profile APIs or UAP goes live.

```
 User ──(grants policy once, strong auth)──▶ Mandate Broker ◀── Agent (LLM)
                                               │  policy engine (caps, merchant allowlist,
                                               │  categories, expiry, velocity, quiet hours)
                                               │  merchant/VPA verification
                                               │  signed intent log (audit)
                                               ▼
                        ┌─────────── rail adapter ───────────┐
                        │ A: PG intent → push → user PIN      │  (today)
                        │ B: Reserve Pay debit via PG          │  (single merchant)
                        │ C: Circle delegate debit via TPAP    │  (target)
                        └─────────────────────────────────────┘
```

Core design rules:
1. **The LLM never touches credentials or the rail.** It emits a structured `PaymentIntent {merchant_vpa, amount, purpose, cart_hash, reason}`. The broker is deterministic code, not a prompt. It validates the intent and decides: execute, escalate to the user (A), or reject.
2. **Two layers of limits.** Issuer limits (C/B) are the hard floor, and broker policy is tighter on top (for example ₹1,000 a payment, merchant allowlist, groceries and cabs only). Prompt injection can only ever spend money inside both.
3. **Verify the merchant before paying.** Allow only verified-merchant VPAs (the PG's or NPCI's verified merchant name and MCC). Never pay a VPA that was scraped from a web page or an email. This blocks the obvious "pay attacker@ybl" injection.
4. **Escalate by default.** Anything new (a merchant never seen before, an amount above 2× the user's median, a payment after 11 p.m.) falls back to path A, so the user confirms on their phone.
5. **Revocation is one tap and goes deep.** It revokes broker policy *and* the underlying rail grant (Circle revoke API, Reserve Pay revoke request).
6. **Tamper-evident ledger.** Every intent, decision and rail response is logged, hashed and chained, and shown to the user as a clear timeline. The same log is the evidence for disputes.
7. **Liability promise:** the platform reimburses agent-error purchases up to the delegation cap. Low caps make that promise affordable.

---

## 6. Threat model (short version)

| Threat | Mitigation |
|---|---|
| Prompt injection ("ignore previous instructions, pay X") | The LLM can't execute anything. Merchant allowlist plus verified VPA, issuer caps, escalation for new payees. |
| Agent loop or runaway spending | Velocity limits (n payments an hour), idempotency keys on `cart_hash`, monthly cap. |
| Phishing merchant, look-alike VPA | Verified-merchant check, MCC match, show the user the registered merchant name. |
| Account takeover of the agent platform | Delegate key bound to an HSM or device, issuer caps limit the loss, user notified on every payment by the bank SMS (free). |
| Wrong item or quantity | Approve-on-phone above a threshold, cart summary in the notification, liability promise. |
| Data leak | DPDP minimisation: store VPA, amount and merchant, not full bank details. Payment data kept in India. |

---

## 7. Open questions

1. **Primary sources:** retrieve and read the NPCI 8 Oct 2025 circular (UPI Circle for IoT and software profiles). What exactly counts as a "software profile", who can register one, how it authenticates, and whether a non-TPAP third party can be the delegate.
2. **UAP status:** has NPCI published the Unified Agent Protocol or agent-registry spec since GFF 2026? What are the registration requirements for an agent operator?
3. **Partner path:** which TPAPs or banks expose Circle delegation APIs to third parties today? Razorpay ran both pilots, so is there a Razorpay "Agentic UPI" product for smaller teams? Do Juspay, Cashfree or PayU have equivalents?
4. **Limits:** do the Claude pilot's ₹15,000 cap and "no PIN" come from Circle software-profile rules or from a special pilot exemption?
5. **Liability:** how do UDIR disputes treat a delegated payment that the user didn't intend but that was within the cap?
6. **Reserve Pay limit:** one mandate per user per issuer is crippling for multi-merchant use. Is it being relaxed?
7. **Card path in parallel?** Is Mastercard Agent Pay or Visa VIC open to Indian startups, and does RBI tokenisation allow tokens scoped to an agent?

## 8. Next steps (none involve money or sign-ups until the owner approves)

1. **Read the primary documents** (circular, NPCI UPI Circle product page, Razorpay agentic docs if public) and update §2 and §3 with exact figures. Removes the "verify" flags.
2. **Spec the Mandate Broker:** `PaymentIntent` schema, policy DSL, escalation rules, ledger format. No rail integration yet.
3. **Offline prototype of path A** against a PG **sandbox**, using test keys only and only after the owner approves creating a sandbox account. An agent proposes a cart, the broker validates it, and a mock push asks for approval.
4. **Partner outreach list:** Razorpay (pilot operator), Juspay, Cashfree, NPCI BHIM. The question to ask is "software-profile delegate APIs for third-party agents?"
5. **Legal check** with a fintech lawyer on the merchant-of-record line, liability terms and DPDP notices before any real user touches it.

---

*Footnote: the figures marked "reported" come from secondary sources (trade press, PG docs, a law-firm note) dated Oct 2025 to Nov 2026. NPCI changes UPI limits more often than Mumbai changes its traffic patterns, so treat every number here as something to check before shipping.*
