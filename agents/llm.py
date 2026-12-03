"""Optional LLM calls for plain-English explanations.

Uses Anthropic if ANTHROPIC_API_KEY is set, otherwise OpenAI if OPENAI_API_KEY is
set, otherwise returns None and the caller falls back to a template. Decisions are
never made by the LLM; it only writes explanations.
"""

import os


def complete(prompt, max_tokens=160):
    try:
        if os.getenv("ANTHROPIC_API_KEY"):
            import anthropic

            model = os.getenv("LLM_MODEL", "claude-haiku-5-5")
            resp = anthropic.Anthropic().messages.create(
                model=model, max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            return {"text": resp.content[0].text.strip(), "model": model,
                    "input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
        if os.getenv("OPENAI_API_KEY"):
            from openai import OpenAI

            model = os.getenv("LLM_MODEL", "gpt-4o-mini")
            resp = OpenAI().chat.completions.create(
                model=model, max_tokens=max_tokens,
                messages=[{"role": "user", "content": prompt}],
            )
            return {"text": resp.choices[0].message.content.strip(), "model": model,
                    "input_tokens": resp.usage.prompt_tokens, "output_tokens": resp.usage.completion_tokens}
    except Exception as e:  # never let an explanation failure stop a decision
        print(f"  (LLM explanation skipped: {type(e).__name__}: {e})")
    return None
