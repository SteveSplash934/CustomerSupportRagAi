from typing import Any

ESCALATE_TO_HUMAN_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "escalate_to_human",
        "description": (
            "Escalates the conversation to a live human support agent when the user "
            "explicitly requests to speak with a person or live representative, or when "
            "a documented company procedure mandates live operator intervention."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Specific reason for transferring user to a human agent.",
                }
            },
            "required": ["reason"],
        },
    },
}