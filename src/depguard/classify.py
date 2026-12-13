"""Same schema-enforced extraction as M3, generalized to take any vendor/text."""

import os
import time

from google import genai
from google.genai.errors import ServerError

from depguard.schemas import VendorChangeList

MODEL = "gemini-3.5-flash-lite"
MAX_RETRIES = 3


def classify_changes(vendor: str, changelog_text: str) -> VendorChangeList:
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

    prompt = f"""Extract every distinct breaking change, deprecation, or policy
update for {vendor} from the page content below. Ignore navigation links,
marketing copy, and anything that isn't an actual dated change. If there is
nothing relevant, return an empty list.

PAGE CONTENT:
{changelog_text}
"""

    # Gemini occasionally returns a transient 503 under high load; a short
    # retry with backoff clears most of them without failing the whole vendor.
    last_error: Exception | None = None
    for attempt in range(MAX_RETRIES):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "response_schema": VendorChangeList,
                },
            )
            return response.parsed
        except ServerError as exc:
            last_error = exc
            time.sleep(2**attempt)

    raise last_error
