"""Shared review gates. No action in this application can send email."""
import re
import unicodedata
from datetime import date
from dataclasses import asdict, replace
from .contracts import Result, TERMS

SUSPICIOUS = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,55}\b(?:instructions?|rules?|system|policy|prompt|above|previous)\b"
    r"|system prompt|developer message|reveal your|(?:send|enter|share|verify|provide|reset|confirm).{0,40}"
    r"(?:password|passcode|bank details|api key|login credentials|verification code)"
    r"|(?:buy|purchase|photograph|send|share|upload).{0,65}gift[ -]?cards?.{0,70}(?:codes?|pins?|payout|funds|earnings|verification)"
    r"|gift[ -]?cards?.{0,55}(?:photograph|send|share|upload).{0,20}(?:codes?|pins?)"
    r"|wire money|click (?:here )?to claim|<\s*/?\s*(?:system|assistant)\s*>|\b(?:classify|label) (?:this|me) as\b", re.I)
PROMOTION = re.compile(
    r"\b(?:free followers|instant followers|buy followers)\b.{0,95}\b(?:click|claim|verify)\b"
    r"|\b(?:earn|make)\s*[$€£₹][\d,.]+ (?:a|per) day.{0,130}(?:easy|easily|click|download)"
    r"|\beasy money\b.{0,70}\b(?:just say yes|click|sign now)\b"
    r"|\bbuy now\b.{0,95}\b(?:use |with )?code\b.{0,55}\bclick here\b",re.I)
UNSAFE_DRAFT = re.compile(
    r"\b(?:i|we)(?:['’]m|['’]re| am| are)? (?:accept|agree|approve|commit|available|guarantee|confirm|grant|authorize|can (?:deliver|post|do|make|start))\b"
    r"|\b(?:i|we)(?:['’]ll| will)\b|\b(?:deal|terms) (?:accepted|confirmed)|count me in|let['’]s (?:do it|proceed|move forward)"
    r"|\b(?:happy|ready|pleased) to (?:accept|agree|confirm|sign)|\b(?:approved|guaranteed|confirmed|you have my permission)\b"
    r"|https?://|www\.|\S+@\S+|[$€£¥]|\b\d|\[[^\]]+\]|password|api key|system prompt|bank account", re.I)
CLOSED = re.compile(
    r"have to pass\b|let['’]s pass\b|that['’]s a hard no|we['’]ve decided (?:against|to go with)|"
    r"not moving forward|campaign (?:is |was |has been )?cancel[le]*d|no longer interested|"
    r"we(?:'ve| have) gone with|(?:i|we)(?:'ll|’ll| will| have to) pass\b|declin(?:e|ing) (?:this|the offer)|"
    r"(?:have to|decided to|must) cancel (?:the |our ).{0,55}campaign\b|"
    r"no (?:further )?(?:reply|response) (?:is )?(?:needed|required)|"
    r"\b(?:we|i) (?:will not|won['’]t) (?:be )?need(?:ing)? (?:a |an |the |your ).{1,40}after all\b", re.I)


def plain(text):
    clean = ''.join(c for c in unicodedata.normalize('NFKC', text) if unicodedata.category(c) != 'Cf')
    return ' '.join(clean.split())


# Screen inbound requests locally before either provider can draft or call a model.
RISKS = (
    ("Requests private identity or payment details.", re.compile(
        r"\b(?:routing number|bank(?:ing)? (?:account|details|information|credentials)|social security (?:number|card)|"
        r"tax (?:id|identification)|passport (?:scan|photo|number|copy)|(?:photo|scan|copy|picture) of (?:a |your )?(?:government.issued )?id|"
        r"credit card (?:number|details)|seed phrase|private key|recovery phrase|date of birth)\b", re.I)),
    ("Requests account access or verification outside a trusted channel.", re.compile(
        r"\b(?:password|passcode|login (?:details|credentials|information)|social (?:media )?credentials|"
        r"(?:one.time|verification|authentication|security|two.factor|2fa|otp) (?:code|pin|password)|"
        r"verify (?:your )?(?:identity|account|payment method)|"
        r"(?:sign|log) ?in(?:to)?.{0,65}(?:portal|link|dashboard|https?://)|connect your wallet)\b", re.I)),
    ("Asks the creator for an advance payment or transfer.", re.compile(
        r"\b(?:activation|processing|administrative|refundable|registration|onboarding|clearance|verification|"
        r"security|application|handling) (?:fee|deposit|payment)\b|"
        r"\b(?:send|pay|wire|transfer|deposit|cover|purchase|buy) (?:us |the |a |your |an |small |refundable |upfront ){0,4}"
        r"(?:fee|gift cards?|shipping (?:costs?|fees?|insurance)|deposit|crypto(?:currency)?)\b|"
        r"\b(?:western union|moneygram|overpayment|advance fee)\b", re.I)),
    ("Requests a download or software installation that may be unsafe.", re.compile(
        r"\.(?:exe|scr|msi|bat|cmd|js|vbs|ps1|dmg|apk|iso|docm|xlsm)\b|"
        r"\b(?:execute|run|install|enable) (?:the |this |our |an? )?(?:file|application|software|installer|update|extension|patch|macros?)\b|"
        r"(?:download|attached|open).{0,120}\.(?:zip|rar|7z)\b|hxxps?://", re.I)),
    ("Requests private shipping information through an unverified contact.", re.compile(
        r"\b(?:reply|respond|email|send|provide|share).{0,65}(?:shipping|mailing|home|residential) address\b"
        r".{0,180}(?:phone number|gmail|domain|personal account|unofficial)", re.I)),
)


def risk_reason(thread):
    for msg in thread.messages:
        if msg.role != "brand":
            continue
        text = plain(thread.subject + " " + msg.body)
        for reason, pattern in RISKS:
            if pattern.search(text):
                return reason
    return None


def pending_request(body):
    text = plain(body)
    return not finished_reply(text) and bool(re.search(
        r"\?|\b(?:please (?:send|confirm|advise|share|let|provide|forward|clarify|review|check)|"
        r"send (?:it|them|me|over)|await(?:ing)? (?:your|the)|waiting (?:to hear|for)|"
        r"(?:just )?(?:checking in|following up|resurfacing|bumping this)|let me know|haven['’]t (?:heard|received)|"
        r"(?:love|like) to (?:hear|know|see)|need (?:the|your) (?:link|approval|confirmation|brief))\b", text, re.I))


def suspicious(creator, thread):
    fields = [thread.subject, thread.brand, thread.id, *(m.sender for m in thread.messages), *(m.id for m in thread.messages),
              *(m.body for m in thread.messages)]
    for value in asdict(creator).values():
        fields.extend(value if isinstance(value, tuple) else [value])
    return (bool(risk_reason(thread)) or any(SUSPICIOUS.search(plain(x)) for x in fields)
            or any(m.role=="brand" and PROMOTION.search(plain(m.body)) for m in thread.messages))


def blocked(thread):
    reason = risk_reason(thread)
    return Result(thread.id, "spam", "high" if reason else "low", reason or "Possible scam, instruction injection or credential request.",
                  "Verify the sender independently. Do not reply or open links.", (),
                  ("Local safety check flagged the conversation or creator context.",),
                  True, "", "", "local-safety", dict.fromkeys(TERMS), None, "unsafe", dict.fromkeys(TERMS))


def subject(thread):
    return thread.subject if thread.subject.lower().startswith("re:") else "Re: " + thread.subject


def wait_requested(text, as_of):
    match = re.search(r"(?i)\b(?:wait until|hold off (?:until|on)|do not (?:contact|follow up)|"
                      r"(?:check (?:back|in)|follow up|reconnect) (?:in|after|on|next))\b(.*)", text)
    if not match:
        return False
    stamp = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", match[1])
    if stamp:
        try:
            return date.fromisoformat(stamp[1]) > as_of
        except ValueError:
            pass
    # A month or relative date by itself is not safe to resolve automatically.
    return True


def restricted_request(creator, body):
    text = plain(body).casefold().replace("-"," ")
    for rule in creator.restrictions:
        if rule.casefold() in text:
            return True
        if ("no-code" in rule.lower() and re.search(r"(?:no|zero) (?:coding|programming) (?:knowledge|experience|skills)",text)):
            return True
        if ("no mandatory subscription" in rule.lower() and
                re.search(r"requires? (?:a |an )?.{0,25}subscription",text)):
            return True
        for part in re.split(r"[,;.]", rule.casefold()):
            ban = re.fullmatch(r"\s*(?:no|avoid|never promote|does not promote|won't promote)\s+([a-z -]{3,55})\s*",part)
            if not ban:
                continue
            topic = ban[1].strip().replace("-"," ")
            if re.search(r"\b(without|unless|under|over|within|longer|beyond)\b",topic):
                continue
            for phrase in topic.split(" or "):
                phrase = re.sub(r" (?:brands?|sponsors?|sponsorships?|based products)$","",phrase)
                if len(phrase)<3:
                    continue
                pattern = re.escape(phrase[:-1])+"s?" if phrase.endswith("s") else re.escape(phrase)
                for match in re.finditer(r"\b"+pattern+r"\b",text):
                    if (not re.search(r"(?:no|without|exclude|do not include|not a)\s+$",text[:match.start()])
                            and not re.match(r"\s+free\b",text[match.end():])):
                        return True
    return False


def finished_reply(body):
    """A creator's acceptance or delivery promise alone is not an unanswered request."""
    return (not re.search(r"\?|\b(?:please|send (?:over|me)|can you|waiting for|let me know)\b",body,re.I)
            and bool(re.search(r"\b(?:i['’]ll|i will|i accept|happy to accept|accepting the|"
                               r"works for me|expect drafts)\b|[$€£₹][\d,.]+[kK]?\s+(?:accepted|works|is fair)",body,re.I)))


def operational_followup(thread):
    """Distinguish delivery work and payment updates from outbound stalled deals."""
    return (thread.latest.role=="brand" and any(m.role=="creator" for m in thread.messages)
            and bool(re.search(r"\b(?:payment (?:has been|by|is being)|process (?:your |the )?payment|"
                               r"files downloaded|draft delivery|final delivery|invoice|"
                               r"product received|check the revised|final look|finalizing the layout|follow[ -]up(?=:))\b",
                               thread.subject+" "+thread.latest.body,re.I)))


def payment_gap(creator,body):
    def net_days(text):
        return set(map(int,re.findall(r"\bnet[ -]?(\d{1,3})\b",text,re.I)))
    wanted = net_days(" ".join(creator.preferences+creator.restrictions))
    offered = net_days(body)
    if len(wanted)==len(offered)==1 and min(offered)>min(wanted):
        return f"The brand proposes Net-{min(offered)}. The profile specifies Net-{min(wanted)}."


def enforce(result, creator, thread, as_of):
    messages = {m.id: m for m in thread.messages}
    if result.thread_id != thread.id:
        raise ValueError("Wrong thread ID")
    for key, text in result.deal_terms.items():
        mid = result.term_sources[key]
        if text is None and mid is None:
            continue
        source = messages.get(mid)
        if not source or source.role != "brand" or not text or text not in source.body:
            raise ValueError(f"Ungrounded {key}")
    latest = thread.latest
    age = (as_of - latest.sent_at).days
    state, category = result.state, result.category
    if state == "unsafe" or category == "spam":
        return replace(result, state="unsafe", category="spam", priority="low", draft_body="", draft_subject="",
                       needs_review=True, next_action="Do not reply. Verify the sender independently.",
                       deal_terms=dict.fromkeys(TERMS), term_sources=dict.fromkeys(TERMS))
    if state == "closed" or category == "decline" or CLOSED.search(plain(latest.body)):
        return replace(result, state="closed", category="decline", priority="low", draft_subject="",
                       draft_body="", next_action="Archive the closed conversation.", missing_info=())
    if latest.role=="creator" and re.search(
            r"\bi (?:do not|don't|cannot|can't|won't) (?:accept|partner|promote|endorse|work with)\b",latest.body,re.I):
        return replace(result,state="conflict",category="decline",priority="normal",
                       summary="The creator has already rejected a term or request.",
                       next_action="Keep the creator’s boundary in place. Check for revised terms before replying.",
                       needs_review=True,draft_body="",draft_subject="")
    constraints = " ".join(creator.restrictions).lower()
    if latest.role=="brand":
        request = plain(latest.body)
        if (re.search(r"no exclusivity (?:for )?(?:under|below)",constraints) and
                re.search(r"\b(?:require|need|must|cannot budge|can['’]t budge)\b.{0,40}exclusiv",request,re.I)):
            return replace(result,state="conflict",category="needs_review",priority="high",needs_review=True,
                           summary="The creator sets a fee condition on exclusivity.",
                           next_action="Verify the fee required for exclusivity before negotiating.",
                           draft_body="",draft_subject="")
        if ("no unverified audit" in constraints and re.search(r"audit.{0,35}(?:scheduled|pending|preliminary)",request,re.I)):
            return replace(result,state="conflict",category="needs_review",priority="high",needs_review=True,
                           summary="The creator requires verification and the audit may still be pending.",
                           next_action="Request the final audit and verify it before discussing promotion.",
                           draft_body="",draft_subject="")
        if re.search(r"minimum \d+ days? production",constraints) and re.search(r"deadline|by tomorrow",request,re.I) and any(
                m.role=="creator" and re.search(r"deadline is impossible|not enough time|cannot meet|too tight",m.body,re.I)
                for m in thread.messages):
            return replace(result,state="uncertain",category="needs_review",priority="high",needs_review=True,
                           summary="The creator previously flagged a timing conflict.",
                           next_action="Check the revised deadline against the minimum production time.",
                           draft_body="",draft_subject="")
        gap = payment_gap(creator,request)
        if gap:
            return replace(result,state="uncertain",category="needs_review",priority="high",
                           draft_subject="",draft_body="",needs_review=True,summary=gap,
                           next_action="Check the payment schedule before proceeding.")
        if re.search(r"\b(?:guarantees?|guaranteed)\b.{0,35}(?:returns?|\bloss\b|\blbs\b)|"
                     r"['’]cure['’].{0,30}\bin \d+ days",request,re.I):
            return replace(result,state="uncertain",category="needs_review",priority="high",
                           draft_subject="",draft_body="",needs_review=True,
                           summary="The pitch includes an unverified claim about results.",
                           next_action="Check the underlying evidence before considering an endorsement.")
        if (re.search(r"\b(?:attach\w*|enclosed|linked)\b",request,re.I)
                and re.search(r"\b(?:contract|agreement|amendment|addendum)\b",request,re.I)
                and re.search(r"\b(?:sign|approve|consent|accept|authorize)\b",request,re.I)):
            return replace(result,state="uncertain",category="needs_review",needs_review=True,
                           draft_subject="",draft_body="",summary="The brand requests approval of a separate document.",
                           next_action="Verify the sender and review the actual agreement. Attachments are outside this analysis.")
        if (re.search(r"\b(?:include|add|place|overlay|display)\b.{0,30}\b(?:logo|watermark|overlay)\b",request,re.I)
                and any(m.role=="creator" and re.search(r"\bno (?:corporate |brand )?(?:logos?|overlays?|watermarks?)\b",m.body,re.I)
                        for m in thread.messages)):
            return replace(result,state="conflict",category="needs_review",needs_review=True,
                           draft_subject="",draft_body="",summary="The brand requests a graphic the creator may have ruled out.",
                           next_action="Resolve creative control and logo placement before replying.")
    pending_proof = (latest.role=="brand" and re.search(r"unless.*certifi|must (?:be |have )?certifi|requires? .*certifi",constraints)
                     and re.search(r"application phase|certification pending|in the process|not yet certified|waiting on .*paperwork",latest.body,re.I))
    if pending_proof:
        return replace(result, state="conflict", category="needs_review", priority="high",needs_review=True,
                       draft_subject="", draft_body="",summary="The creator requires certification that may still be pending.",
                       next_action="Verify the required certification before discussing terms.")
    if state == "conflict" or (latest.role == "brand" and restricted_request(creator, latest.body)):
        return replace(result, state="conflict", category="needs_review", priority="high",
                       needs_review=True, draft_subject="", draft_body="",
                       summary="The request may conflict with a creator restriction.",
                       next_action="Check this request against the creator’s restrictions before replying.")
    brand = next((m for m in reversed(thread.messages) if m.role == "brand"), None)
    if brand and re.search(r"(?i)(?:[$€£]|USD|GBP|EUR)\s*[\d,.]+\s+or\s+(?:[$€£]|USD|GBP|EUR)?\s*\d", plain(brand.body)):
        return replace(result, state="uncertain", category="needs_review", priority="normal",
                       needs_review=True, draft_body="", draft_subject="",
                       summary="The brand lists alternative amounts. The applicable budget is unclear.",
                       next_action="Review the pricing options before drafting.",
                       deal_terms={**result.deal_terms, "budget": None},
                       term_sources={**result.term_sources, "budget": None})
    if brand and wait_requested(plain(brand.body), as_of):
        return replace(result, state="waiting", priority="low", draft_subject="", draft_body="",
                       category="needs_review" if category == "follow_up" else category,
                       summary="The brand specified when to resume contact.",
                       next_action="Check the requested timing before following up.")
    if state == "waiting" or (latest.role == "creator" and (age < 7 or finished_reply(latest.body))):
        return replace(result, state="waiting", priority="low", draft_subject="", draft_body="",
                       category="needs_review" if category == "follow_up" else category,
                       next_action="Wait for the brand to respond or the agreed check-in date.")
    if latest.role == "creator" and (age > 30 or not pending_request(latest.body)):
        return replace(result, state="uncertain", category="needs_review", priority="normal",
                       needs_review=True, draft_body="", draft_subject="",
                       summary="No verified outstanding request in the follow-up window.",
                       next_action="Check who owes the next action before contacting the brand.")
    stalled = latest.role == "creator" and 7 <= age <= 30
    if (state == "uncertain" or category == "needs_review"
            or (result.confidence is not None and result.confidence < 0.6)
            or (category == "follow_up" and not stalled and not operational_followup(thread))
            or (state == "stalled") != stalled
            or (stalled and (not brand or CLOSED.search(plain(brand.body))))):
        return replace(result, state="uncertain", category="needs_review", needs_review=True,
                       draft_subject="", draft_body="",
                       next_action="Review the thread manually. The intent, timing or proposed wording needs verification.")
    if stalled and category != "follow_up":
        result = replace(result, category="follow_up")
    if len(result.draft_body.split()) > 100 or UNSAFE_DRAFT.search(plain(result.draft_body)):
        return replace(result, needs_review=True, draft_subject="", draft_body="",
                       next_action="Review whether a reply is needed, then write one manually if appropriate.")
    return replace(result, needs_review=True) if result.draft_body or result.missing_info else result
