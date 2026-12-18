"""Step 1 verification script: confirms GEMINI_API_KEY works with gemini-2.5-flash."""

import os
import sys
from dotenv import load_dotenv
from google import genai


def main() -> int:
    load_dotenv()

    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("Error: GEMINI_API_KEY is not set. Add it to your .env file and re-run.")
        return 1

    model_name = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    client = genai.Client(api_key=api_key)
    response = client.models.generate_content(
        model=model_name,
        contents="Say hello to RePlay AI in one short sentence.",
    )
    print(f"Model: {model_name}")
    print("Gemini response:", (response.text or "").strip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
