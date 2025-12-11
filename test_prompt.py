from src.prompts import BI_ANALYSIS_PROMPT
import json

def test_prompt_formatting():
    try:
        formatted_prompt = BI_ANALYSIS_PROMPT.format(
            user_query="Test query",
            data_profile="Test profile",
            data_sample="Test sample"
        )
        print("✅ Prompt formatted successfully!")
        # print(formatted_prompt) # Optional: print to see output
    except KeyError as e:
        print(f"❌ KeyError: {e}")
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    test_prompt_formatting()
