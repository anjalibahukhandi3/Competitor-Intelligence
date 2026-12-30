"""Turns what went wrong in a job into a sentence for the user."""

from src.ai.exceptions import AIConfigurationException, GeminiQuotaException
from src.exceptions import AIExecutionException, AppException


def sentence_for(error: Exception) -> str:
    """Returns a plain sentence without technical details."""
    if isinstance(error, AIConfigurationException):
        return "This needs a Firecrawl key and a Gemini key. Add them to .env and restart the worker."
    if isinstance(error, GeminiQuotaException):
        return "Today's Gemini requests are used up. Please try again tomorrow."
    if isinstance(error, AIExecutionException):
        return "The page or the AI did not answer. Please try again in a few minutes."
    if isinstance(error, AppException):
        return error.message
    return "Something went wrong. Please try again."
