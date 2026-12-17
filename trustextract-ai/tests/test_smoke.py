import logging

import pytest

from trustextract import __version__
from trustextract.config import load_settings
from trustextract.exceptions import (
    ConfigurationError,
    DocumentError,
    ExtractionError,
    MalformedDocumentError,
    ScannedDocumentError,
    SchemaValidationError,
    TrustExtractError,
    UnsupportedFormatError,
)
from trustextract.logging_setup import LOGGER_NAME, setup_logging


def test_defaults_to_mock_without_api_key():
    s = load_settings(env={}, use_dotenv=False)
    assert s.llm_provider == "mock"
    assert s.active_api_key() == ""
    assert s.max_upload_bytes == 20 * 1024 * 1024
    assert s.auto_approve_threshold == 0.90


def test_invalid_provider_rejected():
    with pytest.raises(ConfigurationError):
        load_settings(env={"LLM_PROVIDER": "banana"}, use_dotenv=False)


@pytest.mark.parametrize("provider", ["anthropic", "openai"])
def test_real_provider_requires_api_key(provider):
    with pytest.raises(ConfigurationError):
        load_settings(env={"LLM_PROVIDER": provider}, use_dotenv=False)


def test_api_key_hidden_from_repr():
    s = load_settings(
        env={"LLM_PROVIDER": "openai", "OPENAI_API_KEY": "sk-secret-123"},
        use_dotenv=False,
    )
    assert s.active_api_key() == "sk-secret-123"
    assert "sk-secret-123" not in repr(s)


def test_invalid_numeric_values_rejected():
    with pytest.raises(ConfigurationError):
        load_settings(env={"MAX_UPLOAD_MB": "abc"}, use_dotenv=False)
    with pytest.raises(ConfigurationError):
        load_settings(env={"AUTO_APPROVE_THRESHOLD": "1.5"}, use_dotenv=False)


def test_invalid_log_level_rejected():
    with pytest.raises(ConfigurationError):
        load_settings(env={"LOG_LEVEL": "LOUD"}, use_dotenv=False)


def test_logging_setup_is_idempotent(tmp_path):
    setup_logging("INFO")
    setup_logging("DEBUG", tmp_path / "t.log")
    logger = logging.getLogger(LOGGER_NAME)
    assert len(logger.handlers) == 2  # console + file, no duplicates
    setup_logging("INFO")
    assert len(logging.getLogger(LOGGER_NAME).handlers) == 1
    for h in list(logger.handlers):
        logger.removeHandler(h)
        h.close()


def test_exception_hierarchy():
    for exc in (ConfigurationError, DocumentError, ExtractionError):
        assert issubclass(exc, TrustExtractError)
    for exc in (UnsupportedFormatError, MalformedDocumentError, ScannedDocumentError):
        assert issubclass(exc, DocumentError)
    assert issubclass(SchemaValidationError, ExtractionError)


def test_core_dependencies_import():
    import docx  # noqa: F401
    import pymupdf  # noqa: F401  (PyMuPDF)
    import pandas  # noqa: F401
    import pydantic  # noqa: F401
    import streamlit  # noqa: F401

    assert __version__ == "0.1.0"
