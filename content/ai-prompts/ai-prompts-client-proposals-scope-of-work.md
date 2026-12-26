---
title: "AI Prompts for Client Proposals, Scopes of Work & Pricing Tiers"
slug: "ai-prompts-client-proposals-scope-of-work"
category: "ai-prompts"
description: "Copy-ready AI prompts for writing client proposals, scope of work documents, milestones, Out of Scope clauses, and 3-tier pricing tables fast."
date: "2026-12-26"
reading_time: "6 min read"
source: "gemini"
keywords:
  - "ai prompts for writing client proposals and scope of work"
  - "scope of work prompt template"
  - "AI proposal generator prompts"
  - "three tier pricing proposal prompt"
  - "freelance agency SOW AI prompts"
pin_highlights:
  - "Turn discovery notes into client-ready proposals in under five minutes."
  - "Lock down Out of Scope clauses, milestones, and assumptions cleanly."
  - "Use 3-tier pricing prompts to anchor value instead of hourly rates."
---

Strong AI prompts for writing client proposals and scope of work documents turn raw call notes into tight, revenue-protecting agreements in minutes instead of hours. Replace vague drafting instructions with the structured templates below to lock down `[CLIENT GOAL]`, `[DELIVERABLES]`, `milestones`, client `assumptions`, and explicit `Out of Scope` boundaries.

## Prompt Quick-Reference Matrix

| Step | Proposal Section          | Primary Input Variables                            | Required Output Format              | Core Protection Built In                      |
| :--- | :------------------------ | :------------------------------------------------- | :---------------------------------- | :-------------------------------------------- |
| 1    | Discovery Extraction      | Raw transcript, emails, Slack notes                | Strict JSON object                  | Flags missing facts as `TBD` instead of lying |
| 2    | Executive Summary         | `[CLIENT GOAL]`, bottleneck, target duration       | 2 short paragraphs + 3 bullets      | Frames impact before stating price            |
| 3    | Scope of Work (SOW)       | `[DELIVERABLES]`, revision caps, duration          | Tables + numbered `milestones`      | Pairs every item with acceptance criteria     |
| 3    | Out of Scope & Change Log | Common creep triggers, change rate                 | 6+ exclusions + CR clause           | Blocks unbilled extra requests                |
| 4    | 3-Tier Pricing Table      | Base scope, Tier 3 add-ons, payment `milestones`   | Good / Better / Best Markdown table | Shifts buyer choice from yes/no to which tier |
| 5    | Risk & Assumptions Audit  | Draft SOW text, pricing table, client dependencies | Risk table + 100% billing check     | Catches vague verbs, gaps, and conflicts      |

## Step-by-Step Proposal & SOW Workflow

Run these five prompts sequentially inside a single chat thread dedicated to one client so each step inherits verified facts from Step 1 without losing constraints.

### 1. Normalize Discovery Notes into a Structured Brief

Paste raw call notes inside the `<raw_notes>` tags below rather than inside JSON strings so quotes, line breaks, and timestamps never break the prompt structure.

```text
Extract a factual project brief from the notes inside <raw_notes>. Do not invent numbers, tools, budgets, or timelines. Use "TBD" for any missing scalar field and ["TBD"] for any missing list.

Respond ONLY with a valid JSON object matching this exact schema (no markdown fences or commentary):
{
  "client_name": "string or TBD",
  "client_goal": "[CLIENT GOAL] - single measurable outcome or TBD",
  "current_bottleneck": "string or TBD",
  "deliverables": ["[DELIVERABLES] - concrete artifact only"],
  "target_launch_date": "YYYY-MM-DD or TBD",
  "budget_signal": "string or TBD",
  "stakeholders_approving": ["role"],
  "client_dependencies": ["asset, access, or data client must supply"],
  "risks_or_unknowns": ["unresolved question"]
}

<raw_notes>
PASTE_DISCOVERY_NOTES_HERE
</raw_notes>
```

Resolve every `TBD` field before continuing. Answering three clarifying questions now stops scope errors from multiplying across every downstream section.

### 2. Draft the Executive Summary & Outcome Framing

Feed the verified Step 1 JSON into this prompt to produce a crisp opening focused on business impact instead of agency bio fluff.

```text
Role: Senior B2B proposal strategist writing for a busy decision-maker.
Inputs:
- Client Goal: [CLIENT GOAL]
- Current Problem: [INSERT BOTTLENECK]
- Proposed Deliverables: [DELIVERABLES]
- Timeline: [INSERT TARGET DURATION]

Write an Executive Summary (maximum 140 words):
1. Paragraph 1: Restate [CLIENT GOAL]. If the inputs contain a cost or metric, quantify the cost of staying stuck; otherwise describe the operational impact qualitatively without inventing numbers.
2. Paragraph 2: Summarize how [DELIVERABLES] close the gap without technical jargon.
3. End with 3 bullet points titled "Success Criteria" showing how both parties will verify completion.

Hard constraints:
- Do not add services, platforms, or tasks outside the approved [DELIVERABLES] list.
- Banned words: seamless, unlock, cutting-edge, holistic, leverage, synergy.
- Tone: Direct, calm, peer-to-peer.
```

### 3. Generate the Scope of Work, Milestones & Out of Scope Block

Use this template to build the operational backbone of your agreement, pairing measurable workstreams with payment `milestones`, client `assumptions`, and explicit `Out of Scope` exclusions.

```text
Create a client-ready Scope of Work (SOW) based strictly on:
- Client Goal: [CLIENT GOAL]
- Approved Deliverables: [DELIVERABLES]
- Duration: [INSERT WEEKS]
- Revision Limit: [e.g., 2 consolidated rounds per deliverable]
- Hourly Change Rate: [e.g., $150/hr]
- Feedback SLA: [e.g., 3 business days; deemed accepted after 5 business days]

Include these exact sections:
1. Deliverables & Acceptance Criteria: Markdown table with columns | Phase | Deliverable | Quantity/Format | Revision Limit | Acceptance Criteria |.
2. Schedule & Milestones: Map work into numbered milestones (M1, M2, M3) with week number, client sign-off gate, and invoice percentage totaling exactly 100%. State that if written feedback is not received within 5 business days of delivery, the milestone is deemed accepted for invoicing.
3. Client Assumptions: Bulleted list of explicit assumptions (asset delivery deadlines, feedback SLA, single point of contact, account access prior to kickoff, and approval authority).
4. Out of Scope: At least 6 specific exclusions relevant to [DELIVERABLES] (e.g., third-party software licenses, paid ad spend, copywriting beyond approved briefs, ongoing post-launch maintenance, extra stakeholder workshops, CRM data cleanup). End with a 2-sentence Change Request clause stating out-of-scope work requires a written estimate referencing the Hourly Change Rate above, including cost and schedule impact, signed before work starts.

Hard constraints:
- Do not add services, platforms, or tasks outside the approved [DELIVERABLES] list.
- Replace vague verbs ('support', 'manage', 'optimize', 'assist') with measurable actions and hard counts.
```

### 4. Build Anchored Three-Tier Pricing Options

Offer three options tied to the same `[CLIENT GOAL]` so the buyer weighs speed and depth rather than haggling down a single flat quote.

```text
Build a 3-tier pricing comparison table for [CLIENT GOAL] based on core [DELIVERABLES]:
- Tier 1 (Essential - Anchor Floor): Minimum viable subset of [DELIVERABLES] delivered in [X] weeks. Explicitly list what is excluded compared to Tier 2. Price: $[LOW].
- Tier 2 (Recommended - Target Scope): Full [DELIVERABLES] matching the SOW, standard turnaround, [e.g., 14-day defect warranty, distinct from ongoing post-launch maintenance]. Price: $[MID].
- Tier 3 (Accelerated - High Anchor): Full [DELIVERABLES] plus 2-3 high-value additions [LIST ADD-ONS, e.g., team training, priority 48h sprints, 60-day optimization review]. Price: $[HIGH].

Output requirements:
1. Markdown table comparing: Best For, Core Deliverables, Excluded Items, Timeline, Revision Rounds, Post-Launch Terms, Total Investment, and Payment Milestones.
2. Mark Tier 2 clearly as "Recommended".
3. Below the table, add a 3-line "Why Tier 2 Fits Best" summary linking directly to [CLIENT GOAL].
4. Keep payment milestones tied to approved delivery gates and summing to 100% (e.g., 40% kickoff, 30% M2 sign-off, 30% final handover).

Hard constraints:
- Do not add services, platforms, or tasks outside the approved [DELIVERABLES] list and listed Tier 3 add-ons.
- Do not invent discounts, warranties, or unapproved metrics.
```

### 5. Run a Pre-Send Scope Creep & Assumptions Audit

Before exporting to PDF or DocuSign, instruct the model to stress-test your combined SOW and pricing table like an adversarial procurement reviewer.

```text
Act as a skeptical agency operations director auditing the draft proposal inside <draft_sow> for unpaid scope creep, internal contradictions, and billing disputes.

Return a Markdown table with columns:
| Risky Phrase or Gap | Why It Causes Scope Creep | Exact Replacement Wording |

Audit specifically for:
1. Uncapped revisions, meetings, or Slack/email access.
2. Missing client assumptions (late feedback, missing credentials, shifting brand guidelines).
3. Ambiguous verbs lacking counts, formats, or acceptance criteria.
4. Gaps in the Out of Scope section where buyers commonly assume work is free.
5. Milestones that trigger payment on "completion" instead of a written sign-off gate and 5-business-day deemed-acceptance deadline.
6. Contradictions between the SOW and pricing table (such as post-launch defect warranties clashing with Out of Scope maintenance exclusions, mismatched revision counts, or milestone percentages not totaling 100%).

Below the table, add one line titled "Milestone Total Check:" stating the exact sum of invoice percentages found and PASS/FAIL for 100%.

<draft_sow>
PASTE_DRAFT_SOW_AND_PRICING_TABLE_HERE
</draft_sow>
```

> **Pro Tip:** Force every draft to pair its `milestones` table with a *deemed-acceptance* assumption (for example: "If written feedback is not received within 5 business days of delivery, the milestone is deemed accepted for invoicing"). Combining that clause with hard verb constraints eliminates vague sign-off delays and late-stage invoice hold-ups without sounding aggressive.

## Common Mistakes & Fixes

| Common Mistake                           | Why It Breaks the Proposal                      | Exact Prompt Fix                                                           |
| :--------------------------------------- | :---------------------------------------------- | :------------------------------------------------------------------------- |
| Asking "write a proposal for [service]"  | Produces generic boilerplate clients ignore     | Feed verified Step 1 JSON into Step 2 with `[CLIENT GOAL]` and banned words |
| Listing deliverables without counts      | Turns "website pages" or "emails" into infinity | Require `Quantity/Format` and `Acceptance Criteria` table columns          |
| Skipping the `Out of Scope` section      | Buyers assume maintenance, copy, and QA are free| Mandate 6 project-specific exclusions plus a signed Change Request rule    |
| Tying payment to calendar dates only     | Delays client input while draining cash flow    | Tie `milestones` to sign-off gates plus a 5-day deemed-acceptance clause   |
| Presenting only one flat price option    | Forces a binary yes/no or discount negotiation  | Run Step 4 with Essential, Recommended, and Accelerated pricing tiers      |

## Frequently Asked Questions

### How do I prevent AI from inventing deliverables I do not offer?

Start with the Step 1 JSON extractor so missing facts stay flagged as `TBD`, then paste only your approved `[DELIVERABLES]` downstream. Steps 2, 3, and 4 include the hard constraint: "Do not add services, platforms, or tasks outside the approved [DELIVERABLES] list" to block scope hallucination.

### Should I send AI-generated pricing tiers directly to a client?

No. AI should structure the comparison table, scope separation, and value framing while you set dollar figures, margins, and resource hours from your internal cost sheet. Always confirm that Tier 1 stays profitable if a client selects it and that invoice percentages sum to exactly 100%.

### What makes an Out of Scope section practically useful?

Specificity. Generic lines like "anything not listed above" rarely prevent friction during delivery. Effective `Out of Scope` clauses name the exact adjacent requests clients assume are free—such as paid media budgets, stock licenses, CRM data cleanup, extra stakeholder workshops, and ongoing post-launch maintenance—and separate them cleanly from any time-boxed defect warranty.

### How do I reuse these prompts across different client niches?

Save Steps 1 through 5 as a snippet library with `[CLIENT GOAL]` and `[DELIVERABLES]` left blank, and start a fresh chat thread for every new prospect so prior client context never bleeds across drafts. Swap in a short niche rule block (such as regulatory limits for healthcare, CMS platforms for web builds, or ad-spend disclaimers for paid social) while keeping the core `milestones` and `assumptions` structure identical.
