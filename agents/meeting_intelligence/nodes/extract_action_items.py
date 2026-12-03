"""
Node 2 — Extract Action Items

Second node in Meeting Intelligence Agent.
Takes cleaned transcript and extracts:
- Action items with owners and deadlines
- Decisions made during meeting
- Blockers identified

This is the most valuable node for teams.
After every meeting people forget what was
decided and who owns what. This node
captures everything automatically.


Outputs require human review; no follow-up is sent automatically.
"""

import json
import logging
import os
import re
from langchain_groq import ChatGroq
from langchain_ollama import ChatOllama
from langchain_core.prompts import ChatPromptTemplate
from agents.meeting_intelligence.state import MeetingState

logger = logging.getLogger(__name__)


def get_llm():
    """
    Dual LLM routing — same pattern across all agents.
    """
    provider = os.getenv("DEFAULT_LLM_PROVIDER", "groq")
    if provider == "ollama":
        logger.info("Using Ollama — local GDPR compliant LLM")
        return ChatOllama(
            base_url=os.getenv(
                "OLLAMA_BASE_URL",
                "http://localhost:11434"
            ),
            model=os.getenv("OLLAMA_MODEL", "llama3.2")
        )
    logger.info("Using Groq — cloud LLM")
    return ChatGroq(
        api_key=os.getenv("GROQ_API_KEY"),
        model=os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile"),
        temperature=0.1
    )


EXTRACT_ACTION_ITEMS_PROMPT = ChatPromptTemplate.from_messages([
    (
        "system",
        """You are an expert meeting analyst specialising
        in extracting actionable information.

        Extract action items, decisions, and blockers from the transcript only.
        Do not invent owners, deadlines, commitments, or decisions.
        Use null when the owner or deadline was not explicitly stated.
        Preserve relative deadlines as stated; do not infer calendar dates.

        Return ONLY one valid JSON object, without markdown:
        {{"action_items": [{{"task": "description", "owner": null,
        "deadline": null, "priority": "medium"}}],
        "decisions_made": "decisions or None identified",
        "blockers_identified": "blockers or None identified"}}
        Use an empty action_items list when none were stated.
        Keep task descriptions specific. Values for owner and deadline must
        be strings or null. Do not assign tasks based solely on a discussion.
        """
    ),
    (
        "human",
        """Extract action items from this meeting:

        Meeting Type: {meeting_type}
        Attendees: {attendees}
        Topics: {topics_discussed}

        Transcript:
        {cleaned_transcript}

        Extract all action items, decisions, blockers."""
    )
])


def parse_action_items_response(response_text: str) -> dict:
    """
    Parses LLM action items response.
    Action items are JSON — requires careful parsing.
    """
    if not isinstance(response_text, str):
        raise ValueError("Invalid model response")
    text = response_text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text, count=1, flags=re.I)
        text = re.sub(r"\s*```\s*$", "", text, count=1)
    labelled = re.search(r"(?im)^\s*ACTION_ITEMS\s*:\s*", text)
    try:
        if labelled:
            payload = text[labelled.end():].lstrip()
            payload = re.sub(r"^```(?:json)?\s*", "", payload, count=1, flags=re.I)
            items, _ = json.JSONDecoder().raw_decode(payload)
            decisions_match = re.search(r"(?ims)^\s*DECISIONS_MADE\s*:\s*(.*?)(?=^\s*BLOCKERS_IDENTIFIED\s*:|\Z)", text)
            blockers_match = re.search(r"(?ims)^\s*BLOCKERS_IDENTIFIED\s*:\s*(.*)\Z", text)
            decisions = decisions_match.group(1).strip() if decisions_match else "Not provided"
            blockers = blockers_match.group(1).strip() if blockers_match else "Not provided"
        else:
            payload = json.loads(text)
            if not isinstance(payload, dict) or "action_items" not in payload:
                raise ValueError("Missing action item list")
            items = payload["action_items"]
            decisions = payload.get("decisions_made") or "Not provided"
            blockers = payload.get("blockers_identified") or "Not provided"
            if not isinstance(decisions, str) or not isinstance(blockers, str):
                raise ValueError("Invalid meeting details")
    except (ValueError, TypeError) as exc:
        raise ValueError("Invalid action item response") from exc
    if not isinstance(items, list):
        raise ValueError("Action items must be a list")
    validated = []
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("task"), str) or not item["task"].strip():
            raise ValueError("Each action item needs a task description")
        if any(item.get(key) is not None and not isinstance(item[key], str) for key in ("owner", "deadline", "priority")):
            raise ValueError("Invalid action item field")
        validated.append({
            "task": item["task"].strip(),
            "owner": item.get("owner") or None,
            "deadline": item.get("deadline") or None,
            "priority": item.get("priority") or "medium",
        })
    return {"action_items": validated, "decisions_made": decisions, "blockers_identified": blockers}


async def extract_action_items(
    state: MeetingState
) -> MeetingState:
    """
    Node 2 — Extract action items from cleaned transcript.

    What it does:
    1. Checks if Node 1 failed
    2. Extracts structured action items as JSON
    3. Extracts decisions made
    4. Identifies blockers
    5. Updates state

    Input state fields used:
        cleaned_transcript, meeting_type,
        attendees, topics_discussed

    Output state fields added:
        action_items, decisions_made,
        blockers_identified, action_items_count
    """

    # ==========================================
    # Step 1 — Check if previous node failed
    # ==========================================
    if state.get("error"):
        logger.warning(
            f"[{state.get('request_id')}] "
            f"Node 2: Skipping — previous node failed"
        )
        return state

    logger.info(
        f"[{state.get('request_id')}] "
        f"Node 2: Extracting action items from "
        f"{state.get('meeting_type')} meeting"
    )

    # ==========================================
    # Step 2 — Call LLM for extraction
    # ==========================================
    try:
        llm = get_llm()
        chain = EXTRACT_ACTION_ITEMS_PROMPT | llm

        model_input = {
            "meeting_type": state.get(
                "meeting_type", "general"
            ),
            "attendees": state.get(
                "attendees", "Not specified"
            ),
            "topics_discussed": state.get(
                "topics_discussed", "Not identified"
            ),
            "cleaned_transcript": state.get("transcript", "")
        }
        response = await chain.ainvoke(model_input)
        try:
            action_data = parse_action_items_response(response.content)
        except ValueError:
            # Retry a malformed response once; do not retry provider failures.
            logger.warning("[%s] Invalid action response; retrying once", state.get("request_id"))
            response = await chain.ainvoke(model_input)
            action_data = parse_action_items_response(response.content)

        # ==========================================
        # Step 4 — Update state
        # ==========================================
        state["action_items"] = action_data["action_items"]
        state["decisions_made"] = action_data["decisions_made"]
        state["blockers_identified"] = action_data[
            "blockers_identified"
        ]
        state["action_items_count"] = len(
            action_data["action_items"]
        )

        logger.info(
            f"[{state.get('request_id')}] "
            f"Node 2: Extraction complete — "
            f"{state['action_items_count']} action items found"
        )

    except Exception:
        logger.exception("[%s] Action item extraction failed", state.get("request_id"))
        state["error"] = "Action item extraction failed; please retry or review the transcript manually."
        state["completed"] = False

    return state
