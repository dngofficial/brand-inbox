"""Deterministic offline provider for demos and regression tests."""
from dataclasses import replace
import re
from .contracts import Result, TERMS
from .llm import ChatProvider
from .commercial import amount, cash_offer, currency, NO_CASH, MONEY
from .policy import (CLOSED, blocked, enforce, finished_reply, operational_followup,
                     pending_request, plain, subject, suspicious)

DELIVERABLE = (r"(?:(?:one|two|three|four|five|a|an|[1-9]\d*)\s+)?"
               r"(?:(?:short|dedicated|in-feed|review|reaction|demo|feature|high-res|\d+[ -]second) )?(?:(?:instagram|ig|youtube|twitter|linkedin) )?"
               r"(?:videos?|stories|story(?: sets?| slides?)?|photos?|reels?|posts?|tiktoks?|shorts|threads?|"
               r"tweets?|blog posts?|integrations?|tutorials?|mid-rolls?|pre-rolls?|livestreams?|streams?)")
DATE = (r"(?:\d{4}-\d{2}-\d{2}|(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]* "
        r"\d{1,2}(?:th|st|nd|rd)?(?:[-–]\d{1,2})?|tomorrow|(?:next )?(?:mon|tues|wednes|thurs|fri|satur|sun)day)")
DURATION = r"\d+[ -](?:days?|weeks?|months?|years?)"
PATTERNS = {
    "deliverables": rf"\b{DELIVERABLE}(?:\s*(?:,|\+|and)\s*{DELIVERABLE}){{0,6}}\b",
    "timeline": rf"\b(?:deadline|due|posting (?:date|window)|launch|live|by|through)\s*(?:is|:|on|between|by)?\s*{DATE}\b(?: and {DATE}\b)?",
    "usage_rights": rf"\b(?:{DURATION} (?:of )?(?:paid|organic) (?:ad )?usage(?: rights)?|organic only|unlimited usage|perpetual usage rights|no paid ads|usage rights for {DURATION})\b",
    "exclusivity": rf"\b(?:no exclusivity|{DURATION} (?:of |category )?exclusivity|exclusivity for {DURATION})\b",
}
CLAUSES = {
    "usage_rights":r"usage (?:rights?|for)|paid (?:usage|ads?|social)|license|licensing|perpetuity|exclusive rights|whitelisting|organic (?:social|usage)|right to use|repost.*permanent",
    "exclusivity":r"exclusivity|category.exclusive|no (?:competitor|competing|other [\w-]+ brands?)|direct competitors",
}
OPTIONAL_TERM = re.compile(r"\b(?:depending on whether|if (?:we|you) (?:add|include|opt for))\b", re.I)

COMMERCIAL_DISCUSSION = re.compile(
    r"\b(?:budgets?|usage|licens\w*|exclusiv\w*|flat fee|counter\w*|revis\w*|rates?|fees?|deliverables?|"
    r"compensat\w*|deadline|contract|creative control|payments?|net[ -]?\d+|commission|paid|pay|offer|scope)\b", re.I)
REVISED_OFFER = re.compile(
    r"\bcounter[ -]?offer\b|\b(?:revised|updated|adjusted) (?:offer|terms|fee|budget|rate|scope|deliverables)\b"
    r"|\b(?:increase|raise|bump|stretch|lower|reduce|adjust) (?:our |the )?(?:budget|fee|rate|payment)\b"
    r"|\bmeet (?:you |us )?(?:at|in the middle)\b|\b(?:price (?:it|this|that) separately|separate (?:quote|licensing fee))\b", re.I)
REVISED_SCOPE = re.compile(
    r"\b(?:added|add|remove|drop|extend|shorten|waive|replace|reduce|limit)\b.{0,45}"
    r"\b(?:usage|ads?|exclusiv\w*|rights|license|deliverables?|scope|deadline|revisions?|payment)\b"
    r"|\b(?:could|can) we include\b.{0,80}\bfor the same (?:fee|budget|price)\b"
    r"|\b(?:instead of|in place of)\b.{0,40}\b(?:fee|cash|commission|rate|paid usage|exclusivity)\b", re.I)
CREATOR_COUNTER = re.compile(
    r"\b(?:below (?:my|our)|too low|feels (?:a bit )?low|only if|on (?:the )?condition that|otherwise hard pass)\b"
    r"|\b(?:could|can|would) (?:we|you) (?:revisit|raise|adjust|match|extend|shorten|limit|narrow|remove|drop|separate)\b"
    r"|\b(?:i|we) (?:can(?:not|['’]t)|won['’]t|do not|don['’]t) "
    r"(?:accept|agree|commit|do|work|promote|feature|review)\b"
    r"|\b(?:i|we) (?:(?:typically|usually|generally) )?require (?:a |an )?(?:(?:base|flat|creation|content) )?(?:fee|paid compensation)\b"
    r"|\b(?:i|we)(?:['’]d| would) need\b.{0,45}\b(?:upfront|fee|payments?|rights|license|exclusiv\w*)\b"
    r"|\b(?:my|our) earliest (?:go-live|launch|post|delivery)(?: date)? would be\b", re.I)
CREATOR_PRICE = re.compile(
    r"\b(?:(?:my|our) (?:standard |usual |base )?(?:rates?|fees?|prices?|minimum)|(?:fee|rate|price) (?:is|of|starts at)"
    r"|i (?:usually |typically |normally )?charge|(?:could|can|would) (?:we|you) (?:do|offer|pay)|how about)"
    r"\b[^.!?\n]{0,55}$", re.I)
EXISTING_CONTENT_LICENSE = re.compile(
    r"\b(?:licen[cs]e|licensing|reuse|repost)\b.{0,45}\b(?:existing|already (?:made|posted|published)|previously (?:posted|published))\b", re.I)
REVENUE_SHARE = re.compile(r"\b(?:revenue|profit)[ -]shar(?:e|ing)\b|\bsplit (?:the )?(?:ad )?revenue\b", re.I)
CONTENT_LOCALIZATION = re.compile(r"\b(?:locali[sz]\w*|dub(?:s|bed|bing)?|translat\w*)\b", re.I)
CONTENT_PITCH = re.compile(
    r"\byour (?:videos?|content|channels?|podcast|catalog(?:ue)?)\b"
    r"|\b(?:we (?:can|could|would|offer|propose|help (?:you|creators like you))|our proposal)\b", re.I)
BRAND_COUNTER = re.compile(
    r"\b(?:can|could) (?:stretch|bump|go up|come up) to\b|\b(?:can't|cannot|won't) "
    r"(?:increase|raise|move|go above|accept|do (?:a |the )?(?:flat |base )?fee)\b"
    r"|\b(?:our|the) (?:budget|fee) remains (?:strictly )?(?:fixed|firm|capped)\b"
    r"|\b(?:cover|includes?) both\b.{0,60}\b(?:creation|ads?|usage rights|paid usage|licens\w*)\b", re.I)


def extract(thread):
    terms, sources = dict.fromkeys(TERMS), dict.fromkeys(TERMS)
    for msg in thread.messages:
        if msg.role != "brand":
            continue
        for field, pattern in PATTERNS.items():
            if field in CLAUSES:
                sentences = [s.strip() for s in re.split(r"[.!?\n]", msg.body) if not OPTIONAL_TERM.search(s)]
                hits = [m for sentence in sentences for m in re.finditer(pattern, sentence, re.I)]
            else:
                hits = list(re.finditer(pattern, msg.body, re.I))
            matches = [m[0] for m in hits]
            if field=="deliverables":
                matches = [s for s in matches if re.search(
                    r"(?i)^((?:one|two|three|four|five|a|an|[1-9]\d*)\b)|\+|\band\b|,",s)]
                # Preserve explicit lists and both deadlines as a single verbatim excerpt.
                block = re.search(r"(?im)^deliverables(?: needed)?:[ \t]*(?:[^\n]+|(?:\n[ \t]*[-•][^\n]+)+)",msg.body)
                if block and matches and len(block[0])<=240:
                    matches = [block[0].split(":",1)[1].strip()]
                elif len(matches)>1:
                    counted = [s for s in matches if re.search(r"(?i)\b(?:one|two|three|four|five|\d+)\b",s)]
                    if len(counted)==1:
                        matches = counted
            if field=="timeline" and len(hits)>1:
                span=msg.body[hits[0].start():hits[-1].end()]
                if len(span)<=130 and not re.search(r"[?!\n]|\bor\b",span,re.I):
                    matches=[span]
            if field in CLAUSES:
                clauses = [s for s in sentences if re.search(CLAUSES[field],s,re.I) and 0<len(s)<=240
                           and re.search(r"\d|organic only|unlimited|no |perpet|indefinit",s,re.I)]
                if len(clauses)==1 and (not matches or len(matches)>1 or
                        re.search(r"\+|on (?:all|our)|across|only on|category-wide|against competing|direct competitors",clauses[0],re.I)):
                    matches = clauses
            if matches:
                terms[field] = matches[0] if len(matches)==1 else None
                sources[field] = msg.id if terms[field] else None
    cash, origin, _ = cash_offer(thread)
    terms["budget"] = cash
    sources["budget"] = origin.id if origin else None
    return terms, sources


def differs_from_price(quote, offered):
    unit = currency(quote)
    return (unit is not None and unit == currency(offered)
            and amount(quote["n"] or quote["m"]) != amount(offered["n"] or offered["m"]))


def creator_counter(text, offer):
    if CREATOR_COUNTER.search(text):
        return True
    return bool(offer and any(CREATOR_PRICE.search(text[:quote.start()]) and differs_from_price(quote, offer)
                              for quote in MONEY.finditer(text)))


def negotiating_terms(thread, budget, budget_source):
    brand_index = next(
        (i for i in reversed(range(len(thread.messages))) if thread.messages[i].role == "brand"), None
    )
    if brand_index is None:
        return False
    brand = thread.messages[brand_index]
    brand_text = plain(brand.body)
    offer = MONEY.fullmatch(budget) if budget else None
    if thread.latest.role == "creator":
        reply = plain(thread.latest.body)
        return bool(REVISED_OFFER.search(reply) or
                    ((offer or COMMERCIAL_DISCUSSION.search(reply)) and creator_counter(reply, offer)))
    if REVISED_OFFER.search(brand_text) or EXISTING_CONTENT_LICENSE.search(brand_text):
        return True

    earlier = thread.messages[:brand_index]
    if not earlier:
        return False
    if offer and budget_source == brand.id:
        previous_budget, _, _ = cash_offer(replace(thread, messages=earlier))
        if previous_budget and differs_from_price(MONEY.fullmatch(previous_budget), offer):
            return True
    if REVISED_SCOPE.search(brand_text) and COMMERCIAL_DISCUSSION.search(brand_text):
        return True
    previous_turn = earlier[-1]
    if previous_turn.role != "creator":
        return False
    if BRAND_COUNTER.search(brand_text):
        return True
    prior_reply = plain(previous_turn.body)
    if (not offer and MONEY.search(brand_text) and COMMERCIAL_DISCUSSION.search(brand_text)
            and any(CREATOR_PRICE.search(prior_reply[:quote.start()]) for quote in MONEY.finditer(prior_reply))):
        return True
    return (creator_counter(prior_reply, offer)
            and bool(COMMERCIAL_DISCUSSION.search(brand_text) or MONEY.search(brand_text)
                     or re.search(r"\b(?:if you can|we can make it work)\b", brand_text, re.I)))


def followup_question(body):
    topics = []
    for pattern, topic in (
        (r"paid (?:ads|boost|social|amplification)|web ads", "paid advertising rights"),
        (r"exclusiv|competitor", "the exclusivity window"),
        (r"usage|rights|licens", "usage rights"),
        (r"tracking link", "the tracking link"),
        (r"shipping|shipment|on (?:its|the) way", "shipping details"),
        (r"spec sheet|technical spec", "the specifications"),
        (r"talking points", "the talking points"),
        (r"revisions?", "the revision allowance"),
        (r"budget|\brate\b|\bfee\b|compensation", "the proposed fee"),
        (r"contract|agreement", "the agreement"),
        (r"brief", "the brief"),
        (r"deliverables", "the deliverables"),
        (r"timeline|shoot date|filming schedule|posting window", "the timeline"),
    ):
        if re.search(pattern, body) and not (topic == "usage rights" and "paid advertising rights" in topics):
            topics.append(topic)
    if "return date" in body:
        return "Could you confirm the return date before we discuss scheduling?"
    if "budget" in body and "brief" in body:
        return "Could you send the brief and budget if the project is still active?"
    if "usage" in body and topics == ["usage rights"]:
        return "Could you clarify the usage terms if this is still active?"
    if topics:
        return "Do you have an update on " + " and ".join(topics[:2]) + "?"
    return "Are you still considering this collaboration?"


class FixtureProvider:
    """Lexical smoke baseline. Only the chat provider calls a model."""

    def __init__(self, *, direct_reply=False):
        self.direct_reply = direct_reply

    def analyze(self, creator, thread, as_of):
        if suspicious(creator, thread):
            return blocked(thread)
        latest = thread.latest
        body = plain(latest.body).lower()
        age = (as_of - latest.sent_at).days
        terms, sources = extract(thread)
        missing, reply = [], ""
        evidence = (f"{latest.id} · {latest.body[:300]}",)
        state = "open"
        exchange = any(m.role=="creator" for m in thread.messages)
        history = " ".join(plain(m.body).lower() for m in thread.messages if m.role=="brand")
        paid = terms["budget"] or re.search(r"\b(?:paid (?:campaign|collab\w*|partnership|opportunity)|"
                                             r"sponsor(?:ed|ship)?|honorarium|flat fee|payment of)\b",history)
        gift = not terms["budget"] and re.search(
            r"worth .{0,100}optional|\bgift(?:ed|ing)?\b|free (?:product|account|sample|set|box)|affiliate.only|"
            r"product only|no strings attached|gift card|(?:send|mail) you .{0,55}(?:to try|for (?:a |your )?review|sample|set)|"
            r"complimentary|(?:no|without) (?:posting )?obligation",history)
        negotiating = negotiating_terms(thread, terms["budget"], sources["budget"])
        discussion = exchange and (COMMERCIAL_DISCUSSION.search(body) or MONEY.search(body))
        constraints = " ".join(creator.restrictions + creator.preferences).lower()
        no_fee = (NO_CASH.search(body) or re.search(r"\bproduct[ -]only\b",body)) and not terms["budget"]
        paid_only = re.search(r"paid (?:campaigns?|work|partnerships?|collaborations?) only|no (?:gifting|unpaid)|requires? (?:a )?flat fee",constraints)
        if CLOSED.search(body):
            state, category, priority = "closed", "decline", "low"
            summary, action = "The discussion appears to have ended.", "Archive this conversation."
        elif latest.role == "creator":
            if 7 <= age <= 30 and len(thread.messages) > 1 and not finished_reply(body):
                state, category, priority = "stalled", "follow_up", "normal"
                summary = f"The creator has been waiting {age} days for a response."
                action = "Check whether the collaboration is still active."
                if re.search(r"deadline|tomorrow|urgent|before (?:the |my )?(?:launch|trip)|getting close",body):
                    priority = "high"
                question = followup_question(body)
                reply = "Just following up on my last note. " + question
            elif age > 30:
                state, category, priority = "uncertain", "needs_review", "normal"
                summary = "The conversation is beyond the follow-up window."
                action = "Verify the campaign is still active before contacting the brand."
            else:
                if negotiating:
                    category = "negotiation"
                else:
                    category = "paid_opportunity" if paid else "gifting" if gift else "needs_review"
                state,priority = "waiting","low"
                summary, action = "The creator has already responded.", "Check for a pending decision before following up."
        elif operational_followup(thread):
            category,priority = "follow_up","normal"
            if re.search(r"payment|invoice",body):
                summary = "The brand provided a payment update."
                action = "Check the invoice and actual receipt before sending a reminder."
            else:
                summary = "The brand followed up on work in progress."
                action = "Check the latest request against the agreed scope and timeline."
                if "raw files" in body or "raw footage" in body:
                    action = "Check whether source files and reuse rights are covered by the agreement."
                    reply = "Thanks for the update. Could you clarify how the raw files would be used and whether that delivery is covered by the current brief?"
                elif re.search("transition|color grading|overlay|reshoot",body):
                    reply = "Thanks for the feedback. Could you confirm whether these are the final edits for this round?"
        elif not terms["budget"] and re.search(r"can(?:not|['’]t) (?:do|pay|cover) (?:the |your )?[$€£₹][\d,.]+k? (?:production )?fee",body):
            category, priority, state = "needs_review","normal","conflict"
            summary, action = "The brand rejected a cash fee.", "Check whether the alternative compensation is acceptable."
        elif no_fee and paid_only:
            state, category, priority = "conflict", "needs_review", "high"
            summary, action = "The creator requires paid work, but the brand excludes a fee.", "Review the unpaid request."
        elif re.search(r"non-negotiable (?:brand )?requirement|indemnif|without disclosure|"
                       r"omit the|proprietary and under nda|no disclosure|clinical trial|"
                       r"no need to disclose|suppress|without the (?:ad|hashtag)|cancellation fee",body):
            state, category, priority = "conflict", "needs_review", "high"
            summary, action = "Potential disclosure, claims or contractual issue.", "Review the request before responding."
        elif any(r.lower() in body for r in creator.restrictions):
            state, category, priority = "conflict", "needs_review", "high"
            summary, action = "The request mentions a creator restriction.", "Check the creator’s boundaries."
        elif (not terms["budget"] and REVENUE_SHARE.search(latest.body)
              and CONTENT_LOCALIZATION.search(body) and CONTENT_PITCH.search(body)):
            category, priority = "negotiation", "normal"
            summary = "The brand proposes a content localization partnership on a revenue-share basis."
            action = "Clarify the revenue split, channel ownership, and content rights before deciding."
            missing = ["revenue split and calculation", "channel ownership", "content rights"]
            quote = next(line.strip() for line in re.findall(r"[^.!?\r\n]+", latest.body) if REVENUE_SHARE.search(line))
            evidence = (f"{latest.id} · {quote[:300]}",)
            reply = ("Thanks for reaching out about localizing my content. I'd like to understand the terms before "
                     "deciding if it's a fit. Could you share the proposed revenue split and how it would be calculated? "
                     "Who would own the localized channels, and what rights would you need to use my content?")
            if re.search(r"\b(?:no (?:revenue|profit)[ -]shar(?:e|ing)|require(?:s)? (?:a )?(?:flat|base) fee|"
                         r"(?:flat|base) fee (?:only|required))\b", " ".join(creator.restrictions), re.I):
                state, category, priority, reply = "conflict", "needs_review", "high", ""
                action = "Review the revenue-share proposal against the creator’s compensation requirements."
        elif not terms["budget"] and (no_fee or (gift and not paid and (not negotiating or "gift card" in body))):

            category, priority = "gifting", "low"
            summary, action = "Product or unpaid offer.", "Check whether posting is required."
            if re.search(r"\bin exchange\b|\b(?:required|obligatory)\b|\bfor (?:a |one )?(?:review|post|reel|video)\b",history):
                priority = "normal"
            if re.search(r"(?:remove|waive|cancel).{0,30}gift|ticket is confirmed",body):
                action = "Review logistics privately. No posting commitment was made."
            elif re.search("affiliate|commission",body) and exchange:
                action = "Check whether an affiliate-only arrangement is acceptable."
                reply = "Thanks for explaining the commission. Could we keep a cash fee for production and treat commission as an extra?"
            elif re.search("no (?:posting )?obligation|no strings attached|posting is optional|no (?:public )?mention (?:expected|required)",body):
                action = "Review the gift privately. No post is required."
            elif "in exchange" in body or "required" in body:
                action = "Ask whether paid work is possible for the required post."
                reply = "Thanks for thinking of me! Is there a paid option for the requested content?"
            elif "optional" not in body:
                missing = ["posting requirements"]
                reply = "Thanks for thinking of me! Would posting be optional?"
        elif negotiating or discussion or paid or re.search(r"counter|revised offer|usage rights|exclusivity|paid|budget|compensation|\brate\b|[$€£₹]", body):
            category = "negotiation" if negotiating else "paid_opportunity"
            time_sensitive = terms["timeline"] or re.search(r"today|urgent|tomorrow", body)
            has_price = terms["budget"] or (discussion and MONEY.search(body))
            priority = "high" if negotiating or time_sensitive or has_price else "normal"
            existing_license = bool(EXISTING_CONTENT_LICENSE.search(body))
            summary = "The brand is revisiting commercial terms." if negotiating else "The brand is proposing a paid campaign."
            if existing_license:
                summary = "The brand is requesting a license for existing content."
            missing = [k.replace("_", " ") for k in TERMS if not terms[k] and (k != "exclusivity" or "exclusiv" in body)]
            action = "Clarify " + " and ".join(missing[:2]) + "." if missing else "Review all terms before responding."
            scope = terms["deliverables"]
            reply = "Thanks for the details" + (f" on {scope}" if scope and not re.search(r"\d",scope) else "") + "! "
            if existing_license:
                action = "Clarify the placements and license duration before quoting a fee."
                reply = "Thanks for reaching out. Could you share the planned placements and how long you would need the license?"
            elif re.search(r"(?:cannot|can['’]t|must not) work with other|no competing brands",body):
                action = "Review the category restriction and whether it limits existing work."
                reply = "Thanks for the brief. Could we narrow the exclusivity period and specify which competing brands it covers?"
            elif negotiating and re.search(r"usage|licens|exclusiv|perpetu|whitelist|right to use",body):
                if re.search(r"price (?:it|this|that) separately|separate (?:quote|price|fee)",body):
                    reply = "Thanks for outlining the licensing request. Which channels and territories should a separate quote cover?"
                    action = "Check the placements before quoting a separate license."
                else:
                    action = "Review the licensing scope and fee before granting any rights."
                    reply = ("Thanks for outlining the terms. Could we separate the licensing fee from the "
                             "content fee, or narrow the rights included in this scope?")
            elif re.search(r"\b(?:amendment|reshoots?|payment terms)\b",body):
                action = "Check payment timing and the scope of revisions before agreeing."
                reply = "Thanks for the update. Could we put the payment schedule and limits on revisions in writing?"
            elif self.direct_reply and re.search(r"\b(?:your availability|(?:share|confirm) availability|are you (?:available|free)|"
                                                 r"you(?:['’]re| are) available|what dates work)\b", body):
                action = "Check your availability before confirming dates."
                if terms["timeline"]:
                    reply = "Thanks for the brief. I need to check my availability for the proposed dates before confirming."
                else:
                    reply = "Thanks for the brief. Could you share the proposed dates so I can check my availability?"
            elif self.direct_reply and re.search(r"\b(?:(?:send|share|provide).{0,24}(?:rate card|your rates)|what (?:do you charge|are your rates))\b", body):
                action = "Review the requested scope before quoting a rate."
                quote_details = [field for field, key in (("deliverables", "deliverables"), ("usage rights", "usage_rights")) if not terms[key]]
                if quote_details:
                    reply = "Thanks for reaching out. Could you share the " + " and ".join(quote_details) + " so I can quote for the scope?"
                else:
                    reply = "Thanks for outlining the scope and usage. I'd like to review the brief before quoting a rate."
            elif missing:
                reply += "Could you share the proposed " + " and ".join(missing[:2]) + "?"
            else:
                action = "Check the complete offer before deciding how to respond."
                reply = ("Thanks for sharing the brief and terms. I'm reviewing the scope before making a decision."
                         if self.direct_reply and pending_request(latest.body) else "")
        else:
            category, priority, state = "needs_review", "normal", "uncertain"
            summary, action = "The collaboration request is unclear.", "Check the brief."
        contact = next((m.sender for m in reversed(thread.messages) if m.role == "brand"), "there")
        if "@" in contact or len(contact)>35 or contact.lower().startswith("brand_rep"):
            contact = "there"
        if reply and not re.search("casual|upbeat|friendly|warm|conversational",creator.voice,re.I):
            reply = reply.replace("!",".")
        if contact.casefold() in ("brand","creator","brand team"):
            contact = "there"
        elif "," in contact or " (" in contact:
            contact = contact.split(",")[0].split(" (")[0].strip()
        contact = re.split(r" (?:from|at) ",contact,maxsplit=1)[0]
        draft = f"Hi {contact},\n\n{reply}\n\nThanks,\n{creator.name}" if reply else ""
        result = Result(thread.id, category, priority, summary, action, tuple(missing),
                        evidence, True,
                        subject(thread) if draft else "", draft, "fixture-rules", terms, None, state, sources)
        return enforce(result, creator, thread, as_of)


class AdaptionProvider(ChatProvider):
    def __init__(self, model=None):
        super().__init__("adaption", model)
