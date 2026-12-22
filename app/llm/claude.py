"""The model provider: Claude (API or Claude Code) or Gemini through Google Antigravity.

Structured outputs, prompt caching, effort control, refusal fallback and usage logging. Every caller
goes through generate() / generate_text(), whichever backend Settings picks."""

import contextvars
import os
import re
import threading
from types import SimpleNamespace
from typing import TypeVar

import anthropic
from anthropic.lib._parse._transform import to_json_output_format  # the schema the SDK sends as output_format
from pydantic import BaseModel, ValidationError

from .. import config, db
from . import antigravity, auth, claude_code

T = TypeVar("T", bound=BaseModel)

# $ per 1M tokens: (input, output, cache read). Cache writes (5-minute TTL) cost 1.25x input.
PRICES = {
    "claude-fable-5-2": (8.00, 40.00, 0.20),
    "claude-opus-5-5": (4.00, 20.00, 0.20),
    "claude-opus-5": (5.00, 25.00, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00, 0.10),
    "claude-sonnet-5": (2.00, 10.00, 0.20),
    "claude-haiku-5-5": (0.10, 0.50, 0.01),
}
# Models that accept the server-side refusal fallback ("default" routing).
FALLBACK_MODELS = {"claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-5", "claude-opus-5", "claude-sonnet-5-5"}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMError(Exception):
    """An error with a message that is safe and useful to show in the UI."""


def _is_missing_credentials(e: Exception) -> bool:
    # With no credential at all the SDK raises a plain TypeError at request time.
    return isinstance(e, TypeError) and "authentication" in str(e).lower()


_clients: dict[tuple, anthropic.Anthropic] = {}  # one per credential (profiles can have different ones)
_client_method = "none"
_client_lock = threading.Lock()


def client() -> anthropic.Anthropic:
    """A client for the credential auth.resolve() picks. Re-checked on every call, so running
    `ant auth login` / `ant auth logout` or changing the setting takes effect without a restart."""
    global _client_method
    info = auth.resolve()
    method = info["method"]
    if method == "none":
        raise LLMError(auth.missing_message(info))
    if method == "signin":
        # Passing the profile explicitly makes the SDK ignore ANTHROPIC_API_KEY / ANTHROPIC_AUTH_TOKEN,
        # so a stray key in .env or the shell can't silently take over from the sign-in.
        ident = ("signin", info["profile"])
        make = lambda: anthropic.Anthropic(profile=info["profile"], max_retries=3)  # noqa: E731
    elif method == "api_key":
        key = auth.api_key()
        ident = ("api_key", key)
        make = lambda: anthropic.Anthropic(api_key=key, max_retries=3)  # noqa: E731
    else:  # auth_token
        token = os.getenv("ANTHROPIC_AUTH_TOKEN")
        ident = ("auth_token", token)
        make = lambda: anthropic.Anthropic(auth_token=token, max_retries=3)  # noqa: E731
    with _client_lock:
        if ident not in _clients:
            try:
                _clients[ident] = make()
            except anthropic.AnthropicError as e:
                raise _credentials_error(e, method) from e
            except Exception as e:  # noqa: BLE001 - SDK raises if no credentials at all
                raise LLMError(auth.missing_message(info)) from e
        _client_method = method
        return _clients[ident]


def _credentials_error(e: Exception, method: str) -> LLMError:
    if method == "signin":
        return LLMError(
            f"Your Claude sign-in has expired or can't be used. In a terminal, run `{auth.login_command()}` again, "
            f"then retry (no restart needed). Details: {e}"
        )
    return LLMError(f"Claude credentials problem: {e}")


def cost_usd(model: str, usage) -> float | None:
    price = PRICES.get(model)
    if not price:
        return None
    inp, out, cache_read = price
    read = getattr(usage, "cache_read_input_tokens", 0) or 0
    write = getattr(usage, "cache_creation_input_tokens", 0) or 0
    return (
        usage.input_tokens * inp
        + write * inp * 1.25
        + read * cache_read
        + usage.output_tokens * out
    ) / 1_000_000


# The last call made in this job or request: which model and backend actually answered.
last_usage: contextvars.ContextVar[dict | None] = contextvars.ContextVar("last_usage", default=None)


def _record_usage(model: str, purpose: str, usage, provider: str = "claude") -> dict:
    row = {
        "model": model,
        "provider": provider,
        "input_tokens": usage.input_tokens,
        "output_tokens": usage.output_tokens,
        "cache_read_tokens": getattr(usage, "cache_read_input_tokens", 0) or 0,
        "cache_write_tokens": getattr(usage, "cache_creation_input_tokens", 0) or 0,
        # Claude Code and Antigravity calls run on a subscription: no per-call charge, so no cost is recorded.
        "cost_usd": cost_usd(model, usage) if provider == "claude" else None,
    }
    db.execute(
        "INSERT INTO usage(provider, model, purpose, input_tokens, output_tokens, cache_read_tokens, "
        "cache_write_tokens, cost_usd, created_at) VALUES(?,?,?,?,?,?,?,?,?)",
        (provider, model, purpose, row["input_tokens"], row["output_tokens"], row["cache_read_tokens"],
         row["cache_write_tokens"], row["cost_usd"], db.now()),
    )
    last_usage.set(row)
    return row


# ---------------- Claude Code backend (the user's own claude.ai subscription) ----------------

BACKENDS = ("api", "claude_code", "antigravity")


def backend() -> str:
    chosen = config.get("claude_backend")
    return chosen if chosen in BACKENDS else "api"


def provider_name() -> str:
    """For messages shown while a task is generated or graded."""
    return "Gemini" if backend() == "antigravity" else "Claude"


def _via_antigravity(system: str, user: str, *, purpose: str, json_schema: dict | None) -> tuple[dict, dict]:
    try:
        model = config.get("agy_model") or antigravity.auto_model()
        data = antigravity.run(system, user, model=model, json_schema=json_schema)
    except antigravity.AntigravityError as e:
        raise LLMError(str(e)) from e
    return data, _record_usage(model or "antigravity (account default)", purpose, _agy_usage(data), provider="antigravity")


def _agy_usage(data: dict) -> SimpleNamespace:
    u = data.get("usage") or {}
    return SimpleNamespace(
        input_tokens=u.get("input_tokens", 0) or 0,
        output_tokens=(u.get("output_tokens", 0) or 0) + (u.get("thinking_tokens", 0) or 0),
        cache_read_input_tokens=u.get("cache_read_tokens", 0) or 0,
        cache_creation_input_tokens=0,
    )


def make_image(description: str, *, purpose: str) -> tuple[bytes, str, dict]:
    """A picture of a scene, made by Gemini's image tool. Only the Gemini backend makes pictures; with Claude,
    scenes are described in words. Returns (image bytes, file suffix, usage row)."""
    if backend() != "antigravity":
        raise LLMError("Pictures are made with Gemini; with Claude the scene is described in words.")
    try:
        model = config.get("agy_model") or antigravity.auto_model()
        data, suffix, result = antigravity.make_image(description, model=model)
    except antigravity.AntigravityError as e:
        raise LLMError(str(e)) from e
    return data, suffix, _record_usage(model or "antigravity (account default)", purpose, _agy_usage(result),
                                       provider="antigravity")


def _json_text(text: str) -> str:
    """The JSON in a text answer, without a ```json fence around it."""
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    return (m.group(1) if m else text).strip()


def _via_claude_code(system: str, user: str, *, effort: str, purpose: str, json_schema: dict | None) -> tuple[dict, dict]:
    model = config.get("claude_model")
    try:
        data = claude_code.run(system, user, model=model, effort=effort, json_schema=json_schema)
    except claude_code.ClaudeCodeError as e:
        raise LLMError(str(e)) from e
    u = data.get("usage") or {}
    usage = SimpleNamespace(
        input_tokens=u.get("input_tokens", 0) or 0,
        output_tokens=u.get("output_tokens", 0) or 0,
        cache_read_input_tokens=u.get("cache_read_input_tokens", 0) or 0,
        cache_creation_input_tokens=u.get("cache_creation_input_tokens", 0) or 0,
    )
    used_model = next(iter(data.get("modelUsage") or {}), None) or model
    return data, _record_usage(used_model, purpose, usage, provider="claude_code")


def _friendly(e: Exception, model: str) -> LLMError:
    signin = _client_method == "signin"
    if isinstance(e, anthropic.AuthenticationError):
        if signin:
            return LLMError("Claude rejected your sign-in (it may have expired). "
                            f"In a terminal, run `{auth.login_command()}` again, then retry.")
        return LLMError("Claude rejected the API key. Check ANTHROPIC_API_KEY in .env.")
    if isinstance(e, anthropic.PermissionDeniedError):
        who = "Your Claude Console account" if signin else "This API key"
        return LLMError(f"{who} can't use {model}: {e.message}")
    if isinstance(e, anthropic.NotFoundError):
        return LLMError(f"Model '{model}' was not found. Pick another model in Settings.")
    if isinstance(e, anthropic.RateLimitError):
        return LLMError("Claude rate limit reached (after retries). Wait a minute and try again.")
    if isinstance(e, (anthropic.BadRequestError, anthropic.PaymentRequiredError)) and "credit balance" in str(e).lower():
        where = "the organization you signed in to" if signin else "the organization this API key belongs to"
        return LLMError(f"No Claude API credits left in {where}. Add credits in the Claude Console "
                        "(platform.claude.com → Plans & Billing), then try again. Nothing was charged.")
    if isinstance(e, anthropic.BadRequestError):
        return LLMError(f"Claude rejected the request: {e.message}")
    if isinstance(e, anthropic.APIStatusError):
        return LLMError(f"Claude API error {e.status_code}: {e.message}")
    if isinstance(e, anthropic.APIConnectionError):
        return LLMError("Can't reach the Claude API. Check your internet connection.")
    # CredentialsError / WorkloadIdentityError: the sign-in couldn't be read or refreshed.
    return _credentials_error(e, _client_method)


def _request_kwargs(model: str, system: str, user, max_tokens: int, effort: str) -> tuple[dict, object]:
    kwargs = dict(
        model=model,
        max_tokens=max_tokens,
        # The system prompt (rubric, instructions, anchors) is stable, so it is cached.
        system=[{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        messages=[{"role": "user", "content": user}],
        output_config={"effort": effort},
    )
    use_beta = bool(config.get("claude_fallbacks")) and model in FALLBACK_MODELS
    if use_beta:
        kwargs["betas"] = [FALLBACK_BETA]
        kwargs["fallbacks"] = "default"
    api = client().beta.messages if use_beta else client().messages
    return kwargs, api


def _check_stop(msg) -> None:
    if msg.stop_reason == "refusal":
        raise LLMError("Claude declined this request. Try generating a different task.")
    if msg.stop_reason == "max_tokens":
        raise LLMError("Claude's answer was cut off (too long). Please try again.")


def generate(
    schema: type[T],
    system: str,
    user: str | list,
    *,
    effort: str,
    purpose: str,
    max_tokens: int = 16000,
) -> tuple[T, dict]:
    """Run one structured-output request. Returns (parsed object, usage row)."""
    if backend() == "antigravity":
        data, usage = _via_antigravity(system, user, purpose=purpose, json_schema=to_json_output_format(schema)["schema"])
        out = data.get("structured_output")
        try:
            parsed = schema.model_validate(out) if out is not None else schema.model_validate_json(_json_text(data.get("response") or ""))
        except ValidationError as e:
            raise LLMError("Gemini returned an answer in an unexpected format. Please try again.") from e
        return parsed, usage

    if backend() == "claude_code":
        data, usage = _via_claude_code(system, user, effort=effort, purpose=purpose,
                                       json_schema=to_json_output_format(schema)["schema"])
        out = data.get("structured_output")
        try:
            parsed = schema.model_validate(out) if out is not None else schema.model_validate_json(data.get("result") or "")
        except ValidationError as e:
            raise LLMError("Claude returned an answer in an unexpected format. Please try again.") from e
        return parsed, usage

    model = config.get("claude_model")
    kwargs, api = _request_kwargs(model, system, user, max_tokens, effort)
    kwargs["output_format"] = schema

    try:
        if max_tokens > 16000:
            # Long outputs stream so the HTTP request can't time out.
            with api.stream(**kwargs) as stream:
                msg = stream.get_final_message()
        else:
            msg = api.parse(**kwargs)
    except anthropic.AnthropicError as e:
        raise _friendly(e, model) from e
    except TypeError as e:
        if _is_missing_credentials(e):
            raise LLMError(auth.missing_message(auth.resolve())) from e
        raise
    except ValidationError as e:
        raise LLMError("Claude returned an answer in an unexpected format. Please try again.") from e

    usage = _record_usage(msg.model or model, purpose, msg.usage)

    _check_stop(msg)

    parsed = getattr(msg, "parsed_output", None)
    if parsed is None:
        text = "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")
        try:
            parsed = schema.model_validate_json(text)
        except ValidationError as e:
            raise LLMError("Claude returned an answer in an unexpected format. Please try again.") from e
    return parsed, usage


def generate_text(system: str, user: str, *, effort: str, purpose: str, max_tokens: int = 32000) -> tuple[str, dict]:
    """Free-form text output (used for SVG illustrations). Always streams."""
    if backend() == "antigravity":
        data, usage = _via_antigravity(system, user, purpose=purpose, json_schema=None)
        return str(data.get("response") or ""), usage

    if backend() == "claude_code":
        data, usage = _via_claude_code(system, user, effort=effort, purpose=purpose, json_schema=None)
        return str(data.get("result") or ""), usage

    model = config.get("claude_model")
    kwargs, api = _request_kwargs(model, system, user, max_tokens, effort)
    try:
        with api.stream(**kwargs) as stream:
            msg = stream.get_final_message()
    except anthropic.AnthropicError as e:
        raise _friendly(e, model) from e
    except TypeError as e:
        if _is_missing_credentials(e):
            raise LLMError(auth.missing_message(auth.resolve())) from e
        raise
    usage = _record_usage(msg.model or model, purpose, msg.usage)
    _check_stop(msg)
    return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text"), usage


def list_models() -> list[str]:
    model = config.get("claude_model")
    if backend() == "antigravity":
        try:
            return [m["id"] for m in antigravity.models()]
        except antigravity.AntigravityError as e:
            raise LLMError(str(e)) from e
    if backend() == "claude_code":
        try:
            claude_code.require_ready()
        except claude_code.ClaudeCodeError as e:
            raise LLMError(str(e)) from e
        return list(claude_code.MODELS)
    try:
        return sorted((m.id for m in client().models.list()), reverse=True)
    except anthropic.AnthropicError as e:
        raise _friendly(e, model) from e
    except TypeError as e:
        if _is_missing_credentials(e):
            raise LLMError(auth.missing_message(auth.resolve())) from e
        raise
