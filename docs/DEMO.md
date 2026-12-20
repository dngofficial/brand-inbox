# Reviewer walkthroughs

The historical reviewer walkthroughs below use optional generated HTML snapshots. Build them from the project root before opening them.

```sh
python -m scripts.build_demo --all-passes
python -m scripts.build_demo --combined
python -m scripts.build_demo --pass1
```

## Pass 3 walkthrough

Open **Brand_Inbox_Pass3.html** in a desktop browser.

1. **0–20 seconds** · Show the Pass 3 tab and the local rules badge. Filter to Unsafe and open LuxeChronos. The offer promises a large fee, then asks the creator for an upfront payment. The link is plain text and the reply is blocked.
2. **20–40 seconds** · Switch to Stalled. Point to the latest creator question, days waiting and proposed check-in. The editor cannot send email. Edit a phrase to match the original question.
3. **40–60 seconds** · Switch to Pass 2, filter for negotiation opportunities and open UrbanStep. Compare the cash offer with the minimum. The product value and unpriced Stories do not fill the cash gap.
4. **60–75 seconds** · Return to Pass 3. The edited draft survives. Export all 541 ranked decisions. Explain that the held-out test lives separately and includes legitimate examples and recent replies.

## Combined inbox walkthrough

Open **Brand_Inbox_Combined.html**. This view uses the offline rules and opens on Pass 2.

1. **0–20 seconds** · Select the negotiation opportunity for UrbanStep, Pass 2 row 53. Compare $250 cash with the $2,000 minimum for one post. The $120 product value leaves the cash gap unchanged. Two Stories have no assigned rate.
2. **20–40 seconds** · Edit the draft to ask about a smaller scope. Switch to Pass 1 and show the 20 fee discussions. Switch back. The edit stays in memory.
3. **40–60 seconds** · Choose Follow up and search for raw files. Point out the question about reuse rights. A brand request for files requires a different response from chasing a stale deal. Clear the search and select Spam to show a withheld draft.
4. **60–75 seconds** · Export all 399 ranked answers. The export contains private comparisons and edited replies. No message goes to a brand.

## Original demo

Open the standalone demo or run `python -m app.server` and visit [localhost:8000](http://localhost:8000). This script describes fixture mode. Show the mode badge. If using a live provider, describe only the outputs actually displayed.

**0–12 seconds**  
“Creators can miss paid work while sorting through gifting offers, licensing requests and follow-ups. This inbox puts the next decision beside the original conversation. For this walkthrough I'm using the offline sample.”

**12–32 seconds — Select Pine Trail**  
“Here's an offer of $800 for one Instagram Reel. Clicking the message ID shows exactly where that came from. The brand wants to know Maya's availability. We don't know her schedule, so the reply asks for the timeline and usage rights before she commits.”

**32–48 seconds — Filter to Follow up**  
“Blue Ridge hasn't answered Maya's question about the brief and budget in 13 days. The app suggests a gentle check-in. If she had just replied yesterday, it would wait.”

**48–60 seconds — Clear the filter and select Peak Gear, then Unknown sender**  
“Unlimited usage clashes with Maya's restrictions. That needs review. This other message tries to give the assistant instructions and asks for a password. Both drafts are withheld.”

**60–75 seconds — Return to Pine Trail**  
“Change a sentence, then export. The download includes the edited draft and every ranked thread, even if the list is filtered. The same workflow accepts new JSON through the CLI and can run with Adaption or OpenAI. Only the creator decides what to send.”

## Show the imported deals

Open `Brand_Inbox_Pass1.html` and filter to **Negotiation opportunities**. Select EcoGlow Skincare. The brand offers $1,200 for a Reel and two Stories. The creator lists a $2,500 minimum per Reel. Walk through the $1,300 minimum gap, the extra newsletter rights and the draft that asks to change the budget or scope. The assistant leaves unpriced work unpriced.

Open PointsPlus. Its creator previously quoted $2,000 and the brand offered $1,200. The $800 difference is a comparison against a quote. The creator did not state a binding minimum. Clear filters and search for EcoStep Sneakers to see why a profile gap can still require a manual decision. The creator indicated the fee worked for the content and asked about exclusivity. Export preserves all 199 answers, including private reviewer information. No email is sent.
