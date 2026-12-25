"""Tests for agent/config.py. They never read your real .env file."""

from dataclasses import FrozenInstanceError

import pytest
from dotenv import dotenv_values

from agent.config import PROJECT_ROOT, ConfigError, load_config


def test_defaults():
    config = load_config({})
    assert config.provider == "deepseek"
    assert config.model == "deepseek-flash"
    assert config.max_attempts == 3
    assert config.sandbox_timeout_seconds == 30
    assert config.sandbox_memory_mb == 512
    assert config.max_cost_per_task == 0.05
    assert config.max_cost_per_evaluation == 1.00


def test_env_example_matches_the_defaults():
    example = dotenv_values(PROJECT_ROOT / ".env.example")
    assert load_config(example) == load_config({})
    assert load_config({**example, "LLM_PROVIDER": "ollama"}) == load_config(
        {"LLM_PROVIDER": "ollama"}
    )


def test_custom_values_replace_defaults():
    config = load_config({"MAX_ATTEMPTS": "5", "SANDBOX_CPUS": "0.5"})
    assert config.max_attempts == 5
    assert config.sandbox_cpus == 0.5


def test_switching_to_ollama_changes_model_address_and_price():
    config = load_config({"LLM_PROVIDER": "ollama", "DEEPSEEK_API_KEY": "fake-key"})
    assert config.model == "qwen2.5-coder:3b"
    assert "localhost" in config.base_url
    assert config.price_output == 0
    assert config.api_key == ""  # the DeepSeek key is not passed to Ollama


@pytest.mark.parametrize(
    "name, bad_value",
    [
        ("LLM_PROVIDER", "banana"),
        ("MAX_ATTEMPTS", "banana"),
        ("MAX_ATTEMPTS", "2.5"),
        ("MAX_ATTEMPTS", "0"),
        ("MAX_ATTEMPTS", "100"),
        ("SANDBOX_MEMORY_MB", "99999"),
        ("MAX_COST_PER_TASK", "-1"),
        ("MAX_COST_PER_TASK", "nan"),
        ("MAX_COST_PER_EVALUATION", "inf"),
    ],
)
def test_bad_values_give_an_error_naming_the_setting(name, bad_value):
    with pytest.raises(ConfigError, match=name):
        load_config({name: bad_value})


def test_api_key_is_hidden_when_config_is_printed():
    config = load_config({"DEEPSEEK_API_KEY": "fake-key"})
    assert config.api_key == "fake-key"
    assert "fake-key" not in repr(config)


def test_config_cannot_be_changed_after_loading():
    with pytest.raises(FrozenInstanceError):
        load_config({}).max_attempts = 99
