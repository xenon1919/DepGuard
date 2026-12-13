"""
M3: turn messy changelog text into a strict, typed structure with Gemini.

This is the first milestone with no MCP calls at all -- on purpose, so we
can isolate the new concept: schema-enforced LLM output. The input text
below is real Stripe changelog content (the kind of thing M1+M2 would hand
us). We feed it to Gemini and force the response to match VendorChangeList
from schemas.py, instead of asking for free text and hoping to parse it.
"""

import os

from dotenv import load_dotenv
from google import genai

from depguard.schemas import VendorChangeList

load_dotenv()

MODEL = "gemini-3.5-flash-lite"

# Real changelog text pulled from Exa's search result in M1.
SAMPLE_CHANGELOG_TEXT = """
## 19.0.0 - 2025-09-30
This release changes the pinned API version to `2025-09-30.basil` and contains breaking changes.

* Move `V2.Event` API resources to `V2.Core.Events`
 - Move event related interfaces and types from `Stripe.V2` to `Stripe.V2.Core`.
* Rename function `StripeClient.parseThinEvent` to `StripeClient.parseEventNotification`
 - This function now returns a `Stripe.V2.EventNotification` instead of `Stripe.ThinEvent`.
* Drop support for Node versions < 16
 - Node 16 support is deprecated and will be removed in the next scheduled major release (March 2026)
* Change `EventNotification`'s `context` property from `string` to `StripeContext`

## 18.0.0 - 2025-04-01
Support for APIs in the new API version 2025-03-31.basil.
Breaking changes due to changes in the Stripe API:
* Remove support for resources `SubscriptionItemUsageRecordSummary` and `SubscriptionItemUsageRecord`
* Remove support for `invoice` on `Charge` and `PaymentIntent`
* Remove support for `shipping_details` on `Checkout.Session`
"""


def main() -> None:
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

    prompt = f"""Extract every distinct vendor change from this Stripe changelog excerpt.
Treat each dated release section as one or more changes; split out changes that
differ meaningfully in what they affect (e.g. SDK support vs. API resource removal).

CHANGELOG:
{SAMPLE_CHANGELOG_TEXT}
"""

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": VendorChangeList,
        },
    )

    result: VendorChangeList = response.parsed
    print(f"=== Extracted {len(result.changes)} changes ===\n")
    for change in result.changes:
        print(f"[{change.severity.value.upper()}] {change.vendor} - {change.title}")
        print(f"  effective: {change.effective_date} | breaking: {change.breaking}")
        print(f"  {change.summary}\n")


if __name__ == "__main__":
    main()
