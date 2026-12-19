import os
from collections.abc import AsyncIterator

import anthropic

from ..config import KEY_PLACEHOLDER
from ..prompting import SYSTEM_PROMPT, build_user_message
from ..retrieval import Hit
from .base import ProviderError


class AnthropicProvider:
    name = "anthropic"
    is_llm = True

    def __init__(self, model: str, client: anthropic.AsyncAnthropic | None = None):
        self.model = model
        self.label = f"Anthropic ({model})"
        if os.environ.get("ANTHROPIC_API_KEY") == KEY_PLACEHOLDER:
            # Otherwise the placeholder would shadow an `ant auth login` profile.
            del os.environ["ANTHROPIC_API_KEY"]
        self.client = client or anthropic.AsyncAnthropic()

    async def draft(self, subject: str, body: str, hits: list[Hit]) -> AsyncIterator[str]:
        try:
            async with self.client.beta.messages.stream(
                model=self.model,
                max_tokens=16000,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": build_user_message(subject, body, hits)}],
                output_config={"effort": "low"},  # short grounded replies; latency matters to the agent
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            ) as stream:
                async for text in stream.text_stream:
                    yield text
                final = await stream.get_final_message()
        except anthropic.AuthenticationError as error:
            raise ProviderError("Anthropic rejected the credentials. Check backend/.env.") from error
        except anthropic.RateLimitError as error:
            raise ProviderError("Anthropic rate limit reached. Try again shortly.") from error
        except anthropic.APIStatusError as error:
            raise ProviderError(f"Anthropic API error ({error.status_code}).") from error
        except anthropic.APIConnectionError as error:
            raise ProviderError("Could not reach the Anthropic API.") from error
        except (anthropic.AnthropicError, TypeError) as error:
            # The SDK raises TypeError when it finds no credentials at all.
            raise ProviderError("Anthropic provider is not configured. See backend/.env.example.") from error
        if final.stop_reason == "refusal":
            raise ProviderError("The model declined to draft this ticket. Write the reply by hand.")
        if final.stop_reason == "max_tokens":
            raise ProviderError("The draft was cut off before it finished. Try again.")
