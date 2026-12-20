"""Time-bounded, draft-only analysis for one conversation."""
from concurrent.futures import Future
from threading import Lock, Thread
from time import perf_counter

from .providers import FixtureProvider
from .service import analyze_normalized, provider_for


LIVE_REPLY_SECONDS = 180
LIVE_SLOT = Lock()
REPLY_GUIDANCE = (
    "This is a one-email quick reply. For a safe open brand request, draft a reply that addresses "
    "the latest question first. If asked about availability, say the creator needs to check their "
    "schedule or ask for proposed dates. If asked for rates, ask only for scope or usage details "
    "that are still missing. When the offer is complete and a response is due, acknowledge it "
    "without accepting, confirming dates or inventing a price. For a concrete pitch to localize "
    "or distribute existing creator content in exchange for a share of revenue, use negotiation "
    "with an open state when there is no conflict. Leave budget null unless a guaranteed fee "
    "is quoted. Address whether the proposal is a fit by asking about the revenue split and "
    "the relevant channel ownership or content rights. Preserve all abstention rules."
)


def analyze_reply(creators, threads, as_of, provider_name):
    started = perf_counter()
    local = analyze_normalized(creators, threads, as_of, FixtureProvider(direct_reply=True))
    response = local
    fallback = None
    if provider_name != "fixture" and local["items"][0]["result"]["provider"] != "local-safety":
        if not LIVE_SLOT.acquire(blocking=False):
            fallback = "live_busy"
        else:
            result = Future()

            def run_live():
                try:
                    provider = provider_for(provider_name)
                    provider.retries = 0
                    provider.timeout = min(provider.timeout, LIVE_REPLY_SECONDS)
                    provider.prompt += "\n\n" + REPLY_GUIDANCE
                    result.set_result(analyze_normalized(creators, threads, as_of, provider))
                except Exception as exc:
                    result.set_exception(exc)
                finally:
                    LIVE_SLOT.release()

            try:
                Thread(target=run_live, daemon=True).start()
            except RuntimeError:
                LIVE_SLOT.release()
                fallback = "live_unavailable"
            else:
                try:
                    response = result.result(timeout=max(0, LIVE_REPLY_SECONDS - (perf_counter() - started)))
                except TimeoutError:
                    fallback = "live_timeout"
                except Exception:
                    fallback = "live_unavailable"
    return {**response, "requested_provider": provider_name, "fallback_reason": fallback,
            "elapsed_ms": round(1000 * (perf_counter() - started), 2)}
