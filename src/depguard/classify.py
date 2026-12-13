"""Same schema-enforced extraction as M3, generalized to take any vendor/text."""

import os

from google import genai

from depguard.schemas import VendorChangeList

MODEL = "gemini-3.5-flash-lite"


def classify_changes(vendor: str, changelog_text: str) -> VendorChangeList:
    client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

    prompt = f"""Extract every distinct breaking change, deprecation, or policy
update for {vendor} from the page content below. Ignore navigation links,
marketing copy, and anything that isn't an actual dated change. If there is
nothing relevant, return an empty list.

PAGE CONTENT:
{changelog_text}
"""

    response = client.models.generate_content(
        model=MODEL,
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": VendorChangeList,
        },
    )
    return response.parsed
