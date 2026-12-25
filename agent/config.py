"""Loads and checks every setting the project uses.

Order of priority: real environment variables, then the .env file,
then the defaults written in this file.
"""

import math
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class ConfigError(Exception):
    """Raised when a setting has a value we cannot use."""


@dataclass(frozen=True)
class Config:
    # Model
    provider: str
    model: str
    base_url: str
    # repr=False keeps the key hidden if this object is ever printed or logged
    api_key: str = field(repr=False)

    # Prices in US dollars per 1 million tokens, at peak hours
    price_input_cache_hit: float
    price_input_cache_miss: float
    price_output: float
    off_peak_multiplier: float

    # Limits
    sandbox_timeout_seconds: int
    sandbox_memory_mb: int
    sandbox_cpus: float
    max_attempts: int
    max_cost_per_task: float
    max_cost_per_evaluation: float


def _text(settings, name, default):
    """Return a setting as text. Missing or blank settings use the default."""
    return (settings.get(name) or "").strip() or default


def _number(settings, name, default, kind, minimum, maximum=math.inf):
    """Return a setting as a number, checking it is within the allowed range."""
    raw = _text(settings, name, str(default))
    try:
        value = kind(raw)  # kind is int or float
    except ValueError:
        expected = "a whole number" if kind is int else "a number"
        raise ConfigError(f"{name} must be {expected}, but it is '{raw}'.") from None

    if not math.isfinite(value) or not minimum <= value <= maximum:
        allowed = f"at least {minimum}"
        if maximum != math.inf:
            allowed = f"between {minimum} and {maximum}"
        raise ConfigError(f"{name} must be {allowed}, but it is '{raw}'.")
    return value


def load_config(settings=None):
    """Build a Config. Tests pass a dictionary; normal use reads .env."""
    if settings is None:
        settings = {**dotenv_values(PROJECT_ROOT / ".env"), **os.environ}

    provider = _text(settings, "LLM_PROVIDER", "deepseek").lower()
    if provider == "deepseek":
        # A missing key is allowed here: the sandbox works without one.
        # The DeepSeek client will insist on it.
        api_key = _text(settings, "DEEPSEEK_API_KEY", "")
        model = _text(settings, "DEEPSEEK_MODEL", "deepseek-flash")
        base_url = _text(settings, "DEEPSEEK_BASE_URL", "https://api.deepseek.com")
        cache_hit = _number(settings, "PRICE_INPUT_CACHE_HIT", 0.006, float, 0)
        cache_miss = _number(settings, "PRICE_INPUT_CACHE_MISS", 0.30, float, 0)
        output = _number(settings, "PRICE_OUTPUT", 1.20, float, 0)
    elif provider == "ollama":
        # Ollama runs on this Mac, so it needs no key and costs nothing.
        api_key = ""
        model = _text(settings, "OLLAMA_MODEL", "qwen2.5-coder:3b")
        base_url = _text(settings, "OLLAMA_BASE_URL", "http://localhost:11434/v1")
        cache_hit = cache_miss = output = 0.0
    else:
        raise ConfigError(
            f"LLM_PROVIDER must be 'deepseek' or 'ollama', but it is '{provider}'."
        )

    return Config(
        provider=provider,
        model=model,
        base_url=base_url,
        api_key=api_key,
        price_input_cache_hit=cache_hit,
        price_input_cache_miss=cache_miss,
        price_output=output,
        off_peak_multiplier=_number(settings, "OFF_PEAK_MULTIPLIER", 0.5, float, 0, 1),
        sandbox_timeout_seconds=_number(settings, "SANDBOX_TIMEOUT_SECONDS", 30, int, 1, 300),
        sandbox_memory_mb=_number(settings, "SANDBOX_MEMORY_MB", 512, int, 64, 1024),
        sandbox_cpus=_number(settings, "SANDBOX_CPUS", 1.0, float, 0.1, 2),
        max_attempts=_number(settings, "MAX_ATTEMPTS", 3, int, 1, 5),
        max_cost_per_task=_number(settings, "MAX_COST_PER_TASK", 0.05, float, 0),
        max_cost_per_evaluation=_number(settings, "MAX_COST_PER_EVALUATION", 1.00, float, 0),
    )


if __name__ == "__main__":
    # Run "python3 -m agent.config" to see the settings in use.
    try:
        config = load_config()
    except ConfigError as error:
        raise SystemExit(f"Configuration error: {error}")

    for name, value in vars(config).items():
        if name == "api_key":
            value = "set" if value else "not set"
        print(f"{name:26} {value}")
