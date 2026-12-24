---
title: "AI Prompts for Slide Decks, Presentations & Speaker Notes"
slug: "ai-prompts-for-slide-decks-presentations-speaker-notes"
category: "ai-prompts"
description: "Copy-ready AI prompts for PowerPoint and Google Slides: build executive outlines, action titles, visual layouts, speaker notes, and tough Q&A prep fast."
date: "2026-12-24"
reading_time: "6 min read"
source: "gemini"
keywords:
  - "AI prompts for presentations"
  - "PowerPoint AI prompt templates"
  - "Google Slides AI prompts"
  - "AI speaker notes prompts"
  - "executive pitch deck prompts"
pin_highlights:
  - "Turn rough bullets into structured, executive-ready slide decks in minutes"
  - "Rewrite weak slide headers into insight-driven action titles automatically"
  - "Generate natural speaker notes, timing cues, and tough stakeholder Q&A prep"
---

Building a sharp PowerPoint, Google Slides, or Keynote deck usually takes hours of cutting text, fixing vague headlines, and rehearsing answers. Use these copy-paste AI prompts to turn rough notes into structured slide outlines, insight-led action titles, clean layouts, natural speaker notes, and executive Q&A prep in minutes.

## Quick-Reference Prompt Selector

| Presentation Task | Input to Paste | Key Constraint to Include | Output Format |
| :--- | :--- | :--- | :--- |
| Slide-by-slide outline | Raw notes, memo, or goal | Exact slide count & target decision | Table (Slide #, Title, Visual) |
| Action titles | Topic headers + key data | 12-word max, complete takeaway sentence | Before / After list |
| Text compression | Wordy draft slide copy | 45-word cap, 3–4 bullets max | Bullet block + layout note |
| Visual layout ideas | Claim or metric comparison | No generic stock-photo clichés | Chart/diagram spec |
| Speaker notes | Final slide titles & bullets | Conversational tone + seconds/slide | Time-stamped script |
| Audience rewrite | Existing slide deck text | Role priorities (Exec, Client, Ops) | Revised outline + cuts |
| Stakeholder Q&A | Draft deck + risk areas | Skeptical persona + concise answers | Q&A + backup slide list |

## Step-by-Step Workflow: From Notes to Finished Deck

Run these prompts in order so you lock the storyline before polishing copy:

1. Generate the slide-by-slide storyline with Prompt 1 and delete any weak slide.
2. Sharpen headers with Prompt 2 and cut slide clutter with Prompt 3.
3. Generate timed speaker notes with Prompt 4 (and optionally adapt the deck for a different stakeholder group with Prompt 5).
4. Rehearse skeptical stakeholder questions and Appendix backup slides with Prompt 6.

### 1. Build a Storyline and Slide-by-Slide Outline

Start here before opening PowerPoint or Google Slides. Lock the narrative arc, exact slide count, and decision you want from the room.

```text
Act as a management consultant and presentation strategist. Turn my raw notes below into a [SLIDE COUNT]-slide presentation outline.

Audience: [ROLE, e.g., VP of Finance and department heads]
Presentation length: [MINUTES, e.g., 15 minutes + 5 minutes Q&A]
Goal / decision needed: [WHAT YOU WANT APPROVED OR UNDERSTOOD]
Narrative style: [Choose: Pyramid Principle (recommendation first) / Problem-Solution-Impact / Project Update]

Output a Markdown table with these columns:
1. Slide #
2. Action Title (one complete takeaway sentence, max 12 words)
3. Core Proof Point (2–3 crisp bullets, max 12 words each)
4. Recommended Visual (specific chart type, table, or diagram)

Do not invent metrics. Mark missing numbers as [INSERT DATA].

Raw notes:
[PASTE NOTES OR SUMMARY HERE]
```

### 2. Rewrite Generic Headers into Action Titles

Weak topic headers like "Q3 Revenue" force listeners to guess the takeaway. Action titles state the "so what" so executives can skim the entire deck in 60 seconds.

```text
Rewrite the slide headers below into insight-driven action titles suitable for an executive deck.

Rules:
- Each title must be a complete takeaway sentence (max 12 words).
- Lead with the conclusion, trend, or required decision—never just a topic label.
- Preserve exact numbers and percentages; never invent metrics.
- Return a Markdown table with: Current Header | Action Title Option 1 | Action Title Option 2 | One-Word Tone.

Current slides (header + key bullet or data):
[PASTE SLIDE HEADERS AND KEY POINTS]
```

### 3. Condense Dense Text and Recommend Clean Visuals

Paste overloaded draft slides here to cut word count down to scannable bullets and pick the right chart or diagram for each slide.

```text
Edit this dense slide draft so an audience can scan and understand it in 5 seconds.

Constraints:
- On-slide body limit: 3–4 bullets, max 12 words per bullet (under 45 words total).
- Move nuance, caveats, and examples into a separate "Move to Speaker Notes" section.
- Recommend one specific visual layout (e.g., 3-column comparison, waterfall chart, horizontal bar chart, timeline, or 2x2 matrix) and explain what to highlight in accent color.
- Avoid decorative icons or stock-photo suggestions unless they carry meaning.

Draft slide content:
[PASTE OVERLOADED SLIDE TEXT]
```

### 4. Draft Natural Speaker Notes with Timing Cues

Good speaker notes sound spoken—not like someone reading slides verbatim. Add transition phrases and estimated seconds per slide so you finish on time.

```text
Write natural, conversational speaker notes for the slide outline below.

Presentation length: [MINUTES, e.g., 12 minutes speaking time]
Tone: [e.g., direct, calm, confident, non-jargony]
Audience familiarity: [e.g., knows the business, does not know technical details]

For each slide, provide:
- Target duration in seconds (total must match [MINUTES])
- Opening hook or bridge from the previous slide
- Key talking points (do NOT repeat on-slide text word for word)
- One line noting what to point to on the slide
- Smooth transition line to the next slide

Slide outline:
[PASTE SLIDE TITLES AND ON-SLIDE BULLETS]
```

### 5. Adapt an Existing Deck for a Different Audience

Reuse a technical or operational deck for executives, clients, or new hires without rebuilding from scratch.

```text
Reframe the presentation outline below from [CURRENT AUDIENCE, e.g., internal engineering team] to [NEW AUDIENCE, e.g., non-technical CFO and board].

Tasks:
1. Flag slides to DELETE or move to an Appendix.
2. Replace jargon with plain business impact (cost, risk, timeline, revenue, or customer effect).
3. Reorder slides so the recommendation and ROI appear in the first 3 slides.
4. Suggest 1–2 missing slides this new audience will expect (e.g., budget breakdown, risk mitigation, or next steps).

Current deck outline:
[PASTE SLIDE TITLES AND SUMMARIES]
```

### 6. Stress-Test Your Deck with Stakeholder Q&A

Run this before high-stakes meetings to spot weak assumptions, prepare tight 20-second answers, and build backup Appendix slides.

```text
Act as a skeptical [STAKEHOLDER ROLE, e.g., CFO, procurement lead, or client VP] reviewing this presentation.

Give me:
1. The 6 hardest questions you would ask during Q&A (focus on gaps, ROI, timeline risk, alternatives, and assumptions).
2. For each question, a concise spoken answer (under 35 words) framed calmly and honestly.
3. Any data points I need to verify beforehand.
4. A short list of 2–3 Appendix backup slides I should prepare in case they ask for proof.

Do not sugarcoat weaknesses. Be direct.

Presentation draft:
[PASTE OUTLINE, KEY NUMBERS, AND ASK]
```

## Common AI Slide-Prompt Mistakes & Fixes

| Weak Prompt Habit | Why It Fails | Copy-Ready Fix |
| :--- | :--- | :--- |
| Asking AI to "make a 10-slide deck on X" | Produces fluffy, generic filler bullets | Paste raw notes and lock the exact audience + decision |
| No word-count ceiling | Generates paragraphs that clutter slides | Add `3–4 bullets, max 12 words each, under 45 words total` |
| Letting AI invent chart numbers | Risks fabricated stats in front of leadership | Add `Do not invent metrics; flag gaps as [INSERT DATA]` |
| Reading AI notes verbatim | Sounds robotic and overly formal | Request `contractions, short sentences, and bridge lines` |
| Skipping visual instructions | Leaves you with plain bullet-only slides | Ask for one specific chart, table, or diagram per slide |

> **Pro Tip:** Never ask AI to write the entire deck, speaker notes, and Q&A in one giant prompt. Run Step 1 first, delete or reorder any slide that fails to support your main recommendation, and only run Steps 2 through 4 after your storyline is locked.

## Frequently Asked Questions

### Can these AI prompts generate PowerPoint or Google Slides files directly?

Text chat models give you the structured outline, titles, copy, and visual specifications—not always a polished `.pptx` file. Copy the finished table directly into PowerPoint Designer, Google Slides, Keynote, or a dedicated slide-generation tool once your wording and data are approved.

### How do I keep confidential company numbers safe when drafting slides with AI?

Replace real client names, proprietary pricing, and exact financial totals with placeholders like `[COMPANY A]`, `[REVENUE_M]`, or rounded directional figures (for example, "up ~12% YoY") before pasting. Only use enterprise-approved AI workspaces with data-training disabled when working with sensitive internal decks.

### What is the best prompt tweak when AI writes too much text per slide?

Add a hard numeric budget: `Max 3 bullets per slide, max 10 words per bullet, zero filler phrases, move all remaining detail to Speaker Notes.` Giving AI a destination for cut text stops it from squeezing context back onto the slide.

### Which AI tools work best for slide outlines and speaker notes?

General-purpose reasoning models (such as ChatGPT, Claude, or Gemini) excel at Step 1 storytelling, action titles, and Q&A stress-testing. Once the outline is locked, built-in suite tools like Copilot in PowerPoint or Gemini in Google Slides speed up formatting, slide drafts, and layout tweaks inside your deck.
