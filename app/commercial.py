"""Evidence-based fee comparisons for the reviewer. No FX or inferred rate cards."""
from dataclasses import replace
from decimal import Decimal
import re

UNIT = r"(?:US\$|CA\$|AU\$|USD|EUR|GBP|CAD|AUD|INR|[$€£₹])"
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d{1,10})(?:\.\d{1,2})?(?:[kK]\b)?"
MONEY = re.compile(rf"(?<![\w])(?:(?P<unit>{UNIT})\s*(?P<n>{NUMBER})(?:\s+(?P<suffix>USD|CAD|AUD|EUR|GBP|INR)\b)?|(?P<m>{NUMBER})\s*(?P<code>{UNIT}))(?!\w|[.,]\d)",re.I)
MINIMUM = re.compile(rf"\b(?:(?:min(?:imum)?[_ -]?(?:base )?(?:rate(?: card)?|fee|budget|compensation|campaign value|price|payment))|"
                     rf"(?:my |our )?(?:minimum|floor)|won['’]t (?:accept|work for) (?:under|less than)|rejects? offers under)"
                     rf"\s*(?:is|of|:|=)?\s*(?P<fee>(?:{UNIT}\s*)?{NUMBER}(?:\s+(?:USD|CAD|AUD|EUR|GBP|INR)\b)?)(?!\w|[.,]\d)",re.I)
NEGATED = re.compile(r"(?:can(?:not|['’]t)|unable to|won['’]t|couldn['’]t|not|instead of|rather than|your (?:ask|quote|rate)|worth|valued at|retails? (?:for|at)|raised from|increase of|extra|additional|bonus of|up from|previously|donation of)\b[^.;,\n]{0,29}$",re.I)
NONFEE = re.compile(r"^\s*(?:in gear|in product|worth|retail|(?:performance |signing )?bonus|CPA\b|CPM\b|subscription|per (?:click|sale|sign[ -]?up|conversion|qualified demo|lead|order|download|install)|donation|of product|commission|in sales|gift card|discount|off\b|voucher|in credit|value\b|in ad spend|deposit|travel reimbursement|reimbursement|advertising spend)",re.I)
RANGE = re.compile(rf"{UNIT}\s*{NUMBER}\s*(?:-|–|—|to\b|or\b)\s*(?:{UNIT}\s*)?\d",re.I)
NO_CASH = re.compile(r"\b(?:no (?:cash |paid |flat |base )?(?:budget|fee|payment|compensation)|unpaid|gift(?:ing|ed)?(?: opportunity)?[ -]only|commission[ -]only|(?:do not|don['’]t) (?:typically )?have (?:a )?(?:cash )?budget|can(?:not|['’]t) (?:offer|do|pay) (?:a )?(?:base |flat )?fees?)\b",re.I)
FEE_CUE = re.compile(r"offer|fee|pay|budget|flat|propos|cash|we (?:can|could|will|would)|we['’]ll|we(?:'re| are) thinking|honorarium|compensat|counter|for (?:one|two|the|a |\d)|approved|capped",re.I)
UNITS = {"US$":"USD","CA$":"CAD","AU$":"AUD","€":"EUR","£":"GBP","₹":"INR"}
COUNT = re.compile(r"\b(a|an|one|two|three|four|five|[1-9]\d?)\s+(?:instagram |ig )?(reel|post|video|tiktok|story|storie|integration)s?\b",re.I)
COUNTS = {"a":1,"an":1,"one":1,"two":2,"three":3,"four":4,"five":5}
PER = re.compile(r"(?:\bper\s+|/\s*|\beach\s+)(?:instagram |ig )?(reel|post|video|tiktok|story|month|hour|day|week|integration)\b",re.I)


def amount(raw):
    value = raw.replace(",","").lower()
    return Decimal(value.rstrip("k")) * (1000 if value.endswith("k") else 1)


def currency(match):
    unit = (match["unit"] or match["code"]).upper()
    unit = UNITS.get(unit,unit)
    suffix = (match["suffix"] or "").upper()
    if suffix and unit != suffix and not (unit=="$" and suffix in ("USD","CAD","AUD")):
        return None
    return suffix or unit


def cash_offer(thread):
    """Return an exact cash quote, its message and a reason if unresolved."""
    for msg in reversed(thread.messages):
        if msg.role != "brand":
            continue
        text = msg.body
        if re.search(r"(?:no longer|withdraw|scrap|cancel|rescind).{0,35}(?:offer|cash|fee|funding|budget)",text,re.I):
            return None,None,"withdrawn"
        if re.search(r"(?:gift[ -]?card|voucher|store credit|affiliate only|exposure only)", text, re.I) and not re.search(r"\b(?:cash|flat fee|base fee)\b",text,re.I) and len(MONEY.findall(text))<=1:
            return None,None,"no_cash"
        if RANGE.search(text):
            return None,None,"alternative_amounts"
        options = {}
        for hit in MONEY.finditer(text):
            prev, after = text[:hit.start()], text[hit.end():]
            if re.search(r"(?:retail value|product value|value|costs? under|our sales|worth of|additional fee of|gift card (?:worth|of|to)|gift card value to)\s*[:=]?\s*$",prev,re.I):
                continue
            if NEGATED.search(prev[-75:]) or NONFEE.search(after):
                continue
            if re.search(r"(?:\+|plus)\s*$",prev,re.I) and not re.match(r"\s*cash",after,re.I):
                continue
            if re.match(r"\s*(?:is (?:too|out of|beyond)|was (?:your|our)|requested by you|is not possible)",after,re.I):
                continue
            clause = re.split(r"[.?!;\n]",prev)[-1][-90:]+" "+after[:45]
            if not FEE_CUE.search(clause) and not re.match(r"\s*(?:total|for\b|per\b|is (?:the|our) max)",after,re.I):
                continue
            options[(currency(hit),amount(hit["n"] or hit["m"]))] = hit.group()
        if len(options)==1:
            return next(iter(options.values())),msg,None
        if len(options)>1:
            return None,None,"multiple_amounts"
        if NO_CASH.search(text):
            return None,None,"no_cash"
        if MONEY.search(text) or re.search(r"\b(?:withdraw|rescind|cut|reduce|remove|cancel|revisit)\w*\b.{0,24}\b(?:budget|fee|offer|payment)\b",text,re.I):
            return None,None,"unclear_offer"
    return None,None,"no_offer"


def minimum(creator,thread):
    sources = [(f"{key}[{i}]",line) for key in ("preferences","restrictions")
               for i,line in enumerate(getattr(creator,key))]
    sources.extend((m.id,m.body) for m in thread.messages if m.role=="creator")
    found = {}
    for source,line in sources:
        for match in MINIMUM.finditer(line):
            text = match["fee"]
            money = MONEY.fullmatch(text)
            rest = line[match.end():]
            if re.match(r"\s*(?:%|days?|hours?|weeks?|months?|followers|posts?|views|reels?)\b",rest,re.I):
                continue
            if not money and not re.search(r"fee|rate|budget|price|compensation|payment",match[0],re.I):
                continue
            if re.search(r"(?:no|your|their|waive|waiving|previous|old)\s*$",line[:match.start()],re.I):
                continue
            per = PER.match(rest.lstrip())
            basis = per[1].lower() if per else "campaign"
            if re.match(r"\s*(?:(?:per|for) (?:a |one )?)?reel\s*\+\s*stor",rest,re.I):
                basis = "reel_and_stories"
            elif (not per and re.match(r"\s*(?:per\b|/|for\b|to\s+\d|[-–])",rest,re.I)) or re.match(r"\s*(?:if|when)\b",rest,re.I):
                basis = "unspecified_scope"
            val = amount(money["n"] or money["m"]) if money else amount(text)
            unit = currency(money) if money else None
            quote = match[0]+re.split(r"[.;\n]",rest)[0][:55]
            found.setdefault((val,unit,basis),dict(quote=quote,source=source,amount=str(val),currency=unit,basis=basis))
    if len(found)!=1:
        return None,"conflicting_minima" if found else "no_minimum"
    return next(iter(found.values())),None


STATED = re.compile(r"\b(?:my (?:standard |usual |base )?(?:rate|fee|price)|"
                    r"i (?:usually |typically |normally )?charge|i(?:'d|’d| would) require|"
                    r"my standard package|my quote)\b[^$€£₹\n.!?]{0,85}$",re.I)


def creator_quote(thread):
    """The most recent unambiguous self-quote is an ask, never a binding floor."""
    for message in reversed(thread.messages):
        if message.role!="creator":
            continue
        body = message.body
        amounts = list(MONEY.finditer(body))
        if not amounts:
            continue
        match = amounts[-1]
        prev,tail = body[:match.start()],body[match.end():]
        cue = STATED.search(prev)
        if not cue or RANGE.search(body) or re.search(r"\b(?:or|instead)\b",prev[-12:],re.I):
            return None
        fragment = body[cue.start():match.end()]
        if re.search(r"\b(?:if|would consider|previous|old|used to|around|about|closer to|higher than|lower than|above|starts? at|instead|depending|discount|was|might|could|over)\b",
                     body[max(0,cue.start()-30):match.end()+20],re.I):
            return None
        if NONFEE.search(tail) or re.match(r"\s*(?:/|per\b|each\b|monthly|a month|\+|plus\b)",tail,re.I):
            return None
        if re.search(r"\bper\b|\bmonthly\b|\bhourly\b",fragment,re.I):
            return None
        return dict(quote=fragment,source=message.id,currency=currency(match),
                    amount=str(amount(match["n"] or match["m"])),basis="campaign")
    return None


def compare(creator, thread, offer=None):
    floor,issue = minimum(creator,thread)
    stated = creator_quote(thread) if issue=="no_minimum" else None
    text, msg, reason = offer or cash_offer(thread)
    info = dict(status=issue or reason,minimum=floor,offer=None,quantity=None,
                required_total=None,shortfall=None,opportunity=False)
    info["stated_rate"] = stated
    if stated:
        floor, info["status"] = stated,reason
    if not text:
        return info
    hit = MONEY.fullmatch(text)
    value,unit = amount(hit["n"] or hit["m"]),currency(hit)
    info["offer"] = dict(quote=text,message_id=msg.id,amount=str(value),currency=unit)
    if not floor:
        return info
    def stop(status):
        info["status"] = status
        return info
    if not unit or not floor["currency"]:
        return stop("verify_currency")
    if unit!=floor["currency"]:
        return stop("currency_mismatch")
    after = msg.body.partition(text)[2]
    before = msg.body.partition(text)[0]
    if re.search(r"(?:around|approx(?:imately)?|roughly|up to|starting at|about|less than|under|more than)\s*$",before,re.I) or re.match(r"\s*(?:if\b|depending on|subject to)",after,re.I):
        return stop("conditional_offer")
    if re.search(r"\b(?:if you|if the|contingent|subject to|depending on|provided that)\b",re.split(r"[.!?\n]",after)[0][:80],re.I):
        return stop("conditional_offer")
    basis = floor["basis"]
    per = PER.match(after.lstrip())
    if re.search(r"(?:^|\s)(?:each|a (?:month|week|day)|per \w+)",after[:22],re.I) and not per:
        return stop("verify_scope")
    if re.search(r"(?:per[- ](?:reel|post|video|month|day|integration)|monthly|hourly)\s*(?:fee|budget|offer|rate)?\s*(?:is|of|:)?\s*$",before,re.I):
        return stop("verify_scope")
    if basis=="campaign" and not per and any(
            m.role=="brand" and m.id!=msg.id and MONEY.search(m.body) and PER.search(m.body)
            for m in thread.messages) and not re.search(r"\b(?:total|all.in|entire package)\b",msg.body,re.I):
        return stop("verify_scope")
    if basis=="unspecified_scope" or (per and per[1].lower()!=basis):
        return stop("verify_scope")
    quantity = 1
    if basis!="campaign" and not per:
        scope = " ".join(m.body.lower() for m in thread.messages if m.role=="brand")
        if basis=="reel_and_stories":
            if not re.search(r"\breel\b.{0,20}\bstor(?:ies|y)\b",scope):
                return stop("verify_scope")
        else:
            counts = {COUNTS.get(n,int(n) if n.isdigit() else None)
                      for n,kind in COUNT.findall(scope) if kind.lower()==basis}
            if basis in ("day","month","week","hour") or len(counts)!=1 or re.search(r"\d\s*(?:-|–|to|or)\s*\d+\s*(?:reels?|videos?|posts?)\b|per (?:week|month)|each month",scope):
                return stop("verify_scope")
            quantity = counts.pop()
    threshold = Decimal(floor["amount"]) * quantity
    if not threshold:
        return stop("verify_scope")
    delta = max(Decimal(0),threshold-value)
    if stated:
        info.update(status="below_stated_rate" if delta else "meets_stated_rate",
                    rate_difference=str(delta),opportunity=delta>0)
        return info
    info.update(status="below_minimum" if delta else "meets_minimum",quantity=quantity,
                required_total=str(threshold),shortfall=str(delta),opportunity=delta>0)
    return info


CAP = re.compile(
    r"final (?:approved )?(?:budget|offer)|non-negotiable|no room to (?:move|negotiate)|"
    r"absolute limit|budget is (?:strictly )?(?:firm|capped|fixed)|is our cap|hard cap|can(?:not|['’]t) (?:budge|go higher)|\bmax(?:imum)?\b", re.I)


def creator_accepted(thread, offer):
    """Hold a counter if the creator has already indicated this amount works."""
    for msg in thread.messages:
        if msg.role != "creator":
            continue
        for hit in MONEY.finditer(msg.body):
            if currency(hit)!=offer["currency"] or amount(hit["n"] or hit["m"])!=Decimal(offer["amount"]):
                continue
            if (re.match(r"\s+(?:works|is fine|sounds good|is acceptable)\b",msg.body[hit.end():],re.I)
                    or re.search(r"\b(?:i accept|i can do|i agree to|i'm fine with)\s*$",msg.body[:hit.start()],re.I)):
                return True
    return False


def apply_comparison(result, creator, thread):
    if result.state=="unsafe":
        return result,{"status":"blocked","opportunity":False}
    info = compare(creator,thread)
    if result.state!="open":
        info["opportunity"] = False
    if info["status"] in ("below_minimum","meets_minimum","meets_stated_rate","below_stated_rate") and result.provider!="fixture-rules" and (
            result.term_sources["budget"] != info["offer"]["message_id"]
            or info["offer"]["quote"] not in (result.deal_terms["budget"] or "")):
        info.update(opportunity=False,status="verify_offer",shortfall=None,required_total=None,rate_difference=None)
        if result.state=="open":
            result = replace(result,category="needs_review",state="uncertain",needs_review=True,
                             next_action="Check which cash offer is current. The two extractions disagree.",
                             draft_subject="",draft_body="")
    if info["opportunity"] and creator_accepted(thread,info["offer"]):
        info["opportunity"] = False
        result = replace(result,category="needs_review",state="conflict",needs_review=True,
                         next_action="Check the creator’s earlier response and the scope before countering.",
                         summary="The creator indicated this amount might work despite the rate difference.",
                         draft_subject="",draft_body="")
    if info["opportunity"] and any(CAP.search(m.body) for m in thread.messages
                                   if m.role=="brand" and m.id in (thread.latest.id,info["offer"]["message_id"])):
        info["opportunity"] = False
        result = replace(result,category="needs_review",state="conflict",needs_review=True,
                         next_action="Review whether to decline or reduce scope. The brand states a firm cap.",
                         summary="The brand’s stated maximum is below the creator’s rate.",
                         draft_subject="",draft_body="")
    if info["opportunity"]:
        reply = result.draft_body
        if result.provider=="fixture-rules" and reply:
            greeting = reply.split("\n")[0]
            reply = (greeting+"\n\nThanks for outlining the project. The fee is below my rate for this scope. "
                     "Is there room to increase the budget or reduce the deliverables?\n\nThanks,\n"+creator.name)
        result = replace(result,category="negotiation",priority="high",needs_review=True,
                         next_action="Ask about a higher fee or a smaller scope before discussing acceptance.",
                         summary=("The brand offered less than the creator’s quoted rate. Verify that the scope is unchanged."
                                  if info["stated_rate"] else "The latest cash offer falls below the creator’s stated minimum."),
                         draft_body=reply)
    if result.provider=="fixture-rules" and result.state=="open" and result.draft_body and info["status"] in (
            "verify_currency","currency_mismatch","conditional_offer","verify_scope","conflicting_minima"):
        greeting = result.draft_body.split("\n")[0]
        question = ("Could you confirm the currency and guaranteed cash fee for the requested scope?"
                    if info["status"] in ("verify_currency","currency_mismatch","conditional_offer")
                    else "Could you confirm which deliverables and licensing rights the fee covers?")
        result = replace(result,draft_body=f"{greeting}\n\nThanks for the details. {question}\n\nBest,\n{creator.name}")
    if result.state == "open" and info["status"] in ("verify_currency","currency_mismatch",
                                                       "verify_scope","conflicting_minima","conditional_offer"):
        result = replace(result, needs_review=True,
                         next_action="Verify the currency, scope and fee conditions before comparing rates.")
    return result,info
