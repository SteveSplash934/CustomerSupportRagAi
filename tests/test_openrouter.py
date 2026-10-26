
import os
import requests
import json

API_KEY = os.getenv("OPENROUTER_API_KEY", "")

MODEL = "nvidia/nemotron-3-ultra-550b-a55b:free"
URL = "https://openrouter.ai/api/v1/chat/completions"

def test_model():
    if not API_KEY:
        print("ERROR: OPENROUTER_API_KEY is not set.")
        print("Set your API key in PowerShell first.")
        return

    headers = {
        "Authorization": f"Bearer {API_KEY}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": MODEL,
        "messages": [
            {"role": "user", "content": "Say hello in one short sentence."}
        ],
        "max_tokens": 50,
    }

    print(f"Testing model: {MODEL}")
    print("Sending request...\n")

    try:
        response = requests.post(
            URL,
            headers=headers,
            json=payload,
            timeout=90,
        )

        print(f"HTTP Status: {response.status_code}")

        try:
            data = response.json()
        except ValueError:
            print("Non-JSON response:")
            print(response.text)
            return

        if response.ok:
            choices = data.get("choices", [])
            if choices:
                message = choices[0].get("message", {})
                content = message.get("content")
                print("\nSUCCESS! Model responded:")
                print(content if content else json.dumps(message, indent=2))
                print("\nModel ID:", data.get("model", MODEL))
            else:
                print("\nNo choices returned:")
                print(json.dumps(data, indent=2))
        else:
            print("\nREQUEST FAILED:")
            print(json.dumps(data, indent=2))

            error = data.get("error", {})
            if isinstance(error, dict):
                print("\nError message:", error.get("message", "Unknown error"))
                print("Error code:", error.get("code", response.status_code))

    except requests.exceptions.Timeout:
        print("TIMEOUT: The request took too long.")
    except requests.exceptions.ConnectionError:
        print("CONNECTION ERROR: Check your internet connection.")
    except requests.exceptions.RequestException as e:
        print(f"REQUEST ERROR: {e}")


if __name__ == "__main__":
    test_model()

