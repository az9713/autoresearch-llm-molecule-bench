"""
LLM interface: send prompts to models via litellm and return raw text responses.

litellm (https://github.com/BerriAI/litellm) wraps 100+ LLM providers behind
a single OpenAI-compatible interface. We use it so adding a new model requires
only one line in config.py, not provider-specific SDK code.

API keys are read automatically from environment variables:
  OPENAI_API_KEY       → OpenAI (GPT models)
  ANTHROPIC_API_KEY    → Anthropic (Claude models)
  GEMINI_API_KEY       → Google (Gemini models)
  TOGETHERAI_API_KEY   → Together AI (Llama and other open models)
"""

from __future__ import annotations

import os
import time

import litellm

from benchmark.config import (
    API_CALL_DELAY,
    API_TIMEOUT,
    MAX_TOKENS,
    MODEL_MAP,
    TEMPERATURE,
)

# Suppress litellm's verbose logging by default
litellm.set_verbose = False


class BenchmarkLLMError(Exception):
    """Raised when an LLM call fails after all retries."""


def build_system_prompt() -> str:
    """Return the system prompt sent to every model.

    This establishes the context and enforces the output format across all
    providers. We keep it short to minimise input token cost.
    """
    return (
        "You are a computational chemist with expertise in molecular design. "
        "When asked to design or generate molecules, you respond with a single "
        "valid SMILES string and absolutely nothing else — no explanation, "
        "no markdown, no extra text, just the SMILES."
    )


def query_llm(
    model_key: str,
    prompt: str,
    temperature: float = TEMPERATURE,
    max_tokens: int = MAX_TOKENS,
    max_retries: int = 3,
) -> str:
    """Send a prompt to an LLM and return the raw text response.

    Parameters
    ----------
    model_key:    Short model alias defined in config.MODEL_MAP.
    prompt:       The user message to send.
    temperature:  Sampling temperature (0 = deterministic).
    max_tokens:   Maximum output tokens (SMILES are short; 256 is generous).
    max_retries:  Number of attempts on transient failures (rate limits, timeouts).

    Returns
    -------
    str: Raw text content of the model's response.

    Raises
    ------
    BenchmarkLLMError: If all retries are exhausted.
    KeyError: If model_key is not in MODEL_MAP.
    """
    if model_key not in MODEL_MAP:
        raise KeyError(
            f"Unknown model '{model_key}'. Available: {sorted(MODEL_MAP.keys())}"
        )
    litellm_model = MODEL_MAP[model_key]

    messages = [
        {"role": "system", "content": build_system_prompt()},
        {"role": "user", "content": prompt},
    ]

    last_error: Exception | None = None
    for attempt in range(max_retries):
        try:
            response = litellm.completion(
                model=litellm_model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=API_TIMEOUT,
            )
            return response.choices[0].message.content or ""

        except litellm.exceptions.RateLimitError as e:
            wait = 2 ** attempt * 5  # 5, 10, 20 seconds
            last_error = e
            time.sleep(wait)

        except litellm.exceptions.Timeout as e:
            last_error = e
            time.sleep(2)

        except Exception as e:
            # Non-retryable errors (bad API key, model not found, etc.)
            raise BenchmarkLLMError(
                f"Non-retryable error calling '{model_key}': {e}"
            ) from e

    raise BenchmarkLLMError(
        f"All {max_retries} attempts failed for model '{model_key}'. "
        f"Last error: {last_error}"
    )


def estimate_cost(
    model_key: str,
    num_calls: int,
    avg_input_tokens: int = 400,
    avg_output_tokens: int = 80,
) -> float:
    """Estimate total API cost in USD for a given number of calls.

    Used by --dry-run to show cost before spending money.
    """
    from benchmark.config import COST_PER_1M_INPUT, COST_PER_1M_OUTPUT

    input_cost = (avg_input_tokens / 1_000_000) * COST_PER_1M_INPUT.get(model_key, 5.0)
    output_cost = (avg_output_tokens / 1_000_000) * COST_PER_1M_OUTPUT.get(model_key, 15.0)
    return num_calls * (input_cost + output_cost)


def list_available_models() -> list[str]:
    """Return all configured model aliases."""
    return sorted(MODEL_MAP.keys())
