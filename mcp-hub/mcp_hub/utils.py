from typing import Dict, Any


def build_openai_response(content: str) -> Dict[str, Any]:
    return {
        "id": "chatcmpl",
        "object": "chat.completion",
        "choices": [
            {
                "message": {
                    "role": "assistant",
                    "content": content,
                }
            }
        ],
    }