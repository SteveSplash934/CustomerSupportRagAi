from typing import Any

ESCALATE_TO_HUMAN_SCHEMA: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "escalate_to_human",
        "description": (
            "Escalates the customer conversation to a live human support agent when "
            "the customer asks a complex question not covered in documentation, "
            "or explicitly requests to speak to a human."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Reason for transferring user to human agent.",
                }
            },
            "required": ["reason"],
        },
    },
}