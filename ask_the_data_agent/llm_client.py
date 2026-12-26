import os
from dataclasses import dataclass

from dotenv import load_dotenv
from openai import (OpenAI, APIError, APIConnectionError, APIStatusError,
                    APITimeoutError, RateLimitError)


load_dotenv()


@dataclass(frozen=True)
class LLMConfig:
    api_key: str
    model: str
    base_url: str
    http_referer: str
    app_title: str


class LLMConfigurationError(RuntimeError):
    pass


class LLMUnavailableError(RuntimeError):
    pass


def get_llm_config() -> LLMConfig:
    api_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    return LLMConfig(
        api_key=api_key,
        model=os.getenv("OPENROUTER_MODEL", "openai/gpt-oss-20b").strip(),
        base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1").strip(),
        http_referer=os.getenv("OPENROUTER_HTTP_REFERER", "").strip(),
        app_title=os.getenv("OPENROUTER_APP_TITLE", "Zippto Night Owl Intelligence").strip(),
    )


class OpenRouterClient:
    def __init__(self, timeout: float = 45.0, max_tokens: int = 1800):
        self.config = get_llm_config()
        self.timeout = timeout
        self.max_tokens = max_tokens
        self._client = None

    def is_configured(self) -> bool:
        return bool(self.config.api_key and not self.config.api_key.startswith("PASTE_YOUR_"))

    def chat(self, system_prompt: str, user_prompt: str) -> str:
        if not self.is_configured():
            raise LLMConfigurationError(
                "OpenRouter is not configured. Add OPENROUTER_API_KEY to the .env file."
            )

        if self._client is None:
            headers = {}
            if self.config.http_referer:
                headers["HTTP-Referer"] = self.config.http_referer
            if self.config.app_title:
                headers["X-Title"] = self.config.app_title
            self._client = OpenAI(
                api_key=self.config.api_key,
                base_url=self.config.base_url,
                timeout=self.timeout,
                default_headers=headers or None,
            )

        try:
            response = self._client.chat.completions.create(
                model=self.config.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0,
                max_tokens=self.max_tokens,
            )
            content = response.choices[0].message.content
            if not content:
                raise LLMUnavailableError("The model returned an empty response.")
            return content.strip()
        except APITimeoutError as exc:
            raise LLMUnavailableError("The OpenRouter request timed out. Please try again.") from exc
        except RateLimitError as exc:
            raise LLMUnavailableError(
                "OpenRouter is currently rate-limited. Please wait briefly and retry."
            ) from exc
        except APIConnectionError as exc:
            raise LLMUnavailableError("Could not connect to OpenRouter. Check connectivity and retry.") from exc
        except APIStatusError as exc:
            messages = {
                401: "OpenRouter rejected the API key. Check the configured key.",
                402: "OpenRouter reports insufficient credits.",
                403: "OpenRouter denied this request for the configured account or model.",
            }
            raise LLMUnavailableError(messages.get(
                exc.status_code, "OpenRouter or its model provider could not complete the request."
            )) from exc
        except APIError as exc:
            raise LLMUnavailableError("OpenRouter could not complete the request. Please retry.") from exc
        except Exception as exc:
            raise LLMUnavailableError("The language model request failed. Please retry.") from exc
