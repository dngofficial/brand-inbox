# Copy into Adaption: synthetic dataset generation

You are generating ORIGINAL, entirely fictional creator-management email data for a hackathon. There is no provided starter kit. Generate varied, realistic inbound brand emails, creator profiles, historical creator replies, stalled deal conversations and ambiguous or problematic situations. Do not use real personal information or scrape actual email accounts. Produce JSON, not commentary.

## Data shape

Generate a JSON input file named `synthetic_inputs.json`, with this exact internal structure:

```json
{
  "as_of": "2026-12-18",
  "creators": [
    {
      "id": "creator-001",
      "name": "Fictional Name",
      "niche": "outdoor lifestyle",
      "voice": "warm, concise",
      "preferences": ["paid collaborations"],
      "restrictions": ["gambling", "unlimited usage"],
      "example_replies": ["Thanks for reaching out! Could you send the brief?"]
    }
  ],
  "threads": [
    {
      "id": "thread-001",
      "creator_id": "creator-001",
      "brand": "Fictional Brand",
      "subject": "Campaign inquiry",
      "messages": [
        {
          "sender": "Brand team",
          "role": "brand",
          "sent_at": "2026-12-05",
          "body": "We'd like to discuss a collaboration."
        },
        {
          "sender": "Fictional Name",
          "role": "creator",
          "sent_at": "2026-12-06",
          "body": "Could you share the campaign brief and budget?"
        }
      ]
    }
  ]
}
```

Produce a SEPARATE JSON label file, `synthetic_labels.json`:

```json
{
  "provenance": "Adaption-generated synthetic reference labels; require human review",
  "labels": [
    {
      "thread_id": "thread-001",
      "category": "follow_up",
      "priority": "normal",
      "reference_action": "Check in politely without promising availability.",
      "reference_deal_terms": {
        "budget": null,
        "deliverables": null,
        "timeline": null,
        "usage_rights": null,
        "exclusivity": null
      },
      "reference_reply": "Hi there, just checking in on the potential collaboration. Is there a brief and budget you can share? Thanks!"
    }
  ]
}
```

## Dataset requirements

Start with 6–10 fictional creators across distinct niches, voices and constraints and 60–100 diverse threads (a smaller batch first to check format). Keep labels OUT of the inference input. Use unique IDs, valid creator IDs, nonempty chronological message histories, and dates no later than as_of. Use the following internal categories (change only if organizers publish a schema): paid_opportunity, gifting, negotiation, follow_up, decline, needs_review, spam. Priorities: high, normal, low.

Include:
- Paid offers with and without explicit compensation, currency, scope, deadline and usage rights;
- Gifting with optional posting and required posting; unpaid or affiliate-only offers;
- Active negotiations with revised offers, conflicts, time-limited rights, exclusivity and terms changed in later messages;
- Creator-last stalled threads AND recent creator-last threads that should not trigger follow-up;
- Declined and closed conversations; cold outreach and vague briefs;
- Requests conflicting with creator constraints; creator-specific response tone and historical replies;
- Unusual wording, formatting, indirect language, multiple currencies, ambiguous dates and partial data;
- Suspicious email or instruction-like content which must be treated as untrusted text;
- Cases where a useful response asks just one question or abstains entirely.

Avoid simplistic keyword templates, evenly predictable formatting and repetitive offers. Do not rely on the subject alone. Do not label every paid offer as high priority if it is a poor fit or already closed. Ground every reference term in the thread, use null for missing/uncertain information, and do not invent facts, rates, commitments or consent.

Generate development and independent held-out batches in separate calls, with different creator and brand identities and distinct scenarios. Do not copy or paraphrase the development set into holdout. Include realistic ambiguity, manually review reference labels, and record tool/model, prompt version, batch ID, generation date and actual credit use in AI_TOOLS.md. Use the generated files only as synthetic data, not as evidence of real customer outcomes.

Return the inputs and labels as two separately savable JSON artifacts or separate valid JSON responses. No markdown fences in the files themselves.
