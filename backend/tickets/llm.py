import logging

import anthropic
from django.conf import settings

from .models import Ticket
from .prompts import CLASSIFY_TOOL, SYSTEM_PROMPT, USER_PROMPT_TEMPLATE

logger = logging.getLogger(__name__)

MAX_DESCRIPTION_CHARS = 4000


def classify_description(description):
    """Ask the LLM for a category and priority.

    Returns {"suggested_category": ..., "suggested_priority": ...}, or None when
    no valid suggestion could be obtained (missing key, network error, timeout,
    malformed output). Callers must treat None as "no suggestion", never as an
    error, so ticket submission keeps working without the LLM.
    """
    if not settings.ANTHROPIC_API_KEY:
        logger.warning("ANTHROPIC_API_KEY is not set; skipping classification")
        return None

    client = anthropic.Anthropic(
        api_key=settings.ANTHROPIC_API_KEY,
        timeout=settings.LLM_TIMEOUT_SECONDS,
        max_retries=1,
    )
    try:
        response = client.messages.create(
            model=settings.LLM_MODEL,
            max_tokens=100,
            temperature=0,
            system=SYSTEM_PROMPT,
            tools=[CLASSIFY_TOOL],
            tool_choice={"type": "tool", "name": CLASSIFY_TOOL["name"]},
            messages=[
                {
                    "role": "user",
                    "content": USER_PROMPT_TEMPLATE.format(
                        description=description[:MAX_DESCRIPTION_CHARS]
                    ),
                }
            ],
        )
    except anthropic.AnthropicError:
        logger.exception("LLM classification request failed")
        return None

    return _parse_response(response)


def _parse_response(response):
    for block in response.content:
        if getattr(block, "type", None) != "tool_use":
            continue
        data = block.input if isinstance(block.input, dict) else {}
        category = data.get("category")
        priority = data.get("priority")
        if category in Ticket.Category.values and priority in Ticket.Priority.values:
            return {"suggested_category": category, "suggested_priority": priority}
    logger.warning("LLM returned no valid classification")
    return None
