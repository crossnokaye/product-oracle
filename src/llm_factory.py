"""
LLM Factory - Environment-aware LLM initialization

This module provides intelligent LLM initialization that automatically:
- Uses Anthropic API directly when running locally
- Uses AWS Bedrock when running in AWS with IRSA roles
- Requires minimal configuration changes
"""

import os
from typing import Optional, Dict, Any
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel


def create_llm(
    model_name: Optional[str] = None, temperature: float = 0.1, **kwargs
) -> BaseChatModel:
    """
    Create an LLM instance that automatically uses the appropriate provider.

    When DEPLOYMENT_ENV=aws or AWS_REGION is set:
    - Uses AWS Bedrock with IRSA role authentication
    - Model names are automatically mapped to Bedrock equivalents

    Otherwise:
    - Uses Anthropic API directly with API key

    Args:
        model_name: Optional model name override. If not provided, uses environment
                   variable or defaults to Claude Sonnet 4
        temperature: Model temperature (default 0.1)
        **kwargs: Additional arguments passed to init_chat_model

    Returns:
        Configured LLM instance

    Examples:
        # Default usage (auto-detects environment)
        llm = create_llm()

        # Override model
        llm = create_llm(model_name="claude-sonnet-4-5-20250929")

        # Pass additional options
        llm = create_llm(max_tokens=4096, streaming=True)
    """

    # Check if we're running in AWS
    deployment_env = os.getenv("DEPLOYMENT_ENV", "").lower()
    aws_region = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION"))
    is_aws = deployment_env == "aws" or aws_region is not None

    # Determine the model name
    if model_name is None:
        if is_aws:
            # Default Bedrock model
            model_name = os.getenv(
                "BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0"
            )
        else:
            # Default Anthropic model
            model_name = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5-20250929")
            # model_name = "gpt-5-mini-2025-08-07"
    # Map common model names to Bedrock equivalents if needed
    if is_aws and not model_name.startswith("anthropic."):
        model_name = map_to_bedrock_model(model_name)

    # Prepare the configuration
    config: Dict[str, Any] = {
        "model": model_name,
        "temperature": temperature,
        "max_tokens": 8000,  # Default max tokens for comprehensive responses
        **kwargs,  # Pass through any additional arguments (can override max_tokens)
    }

    if is_aws:
        # AWS Bedrock configuration
        # The AWS SDK will automatically use IRSA role credentials
        # No need to pass credentials explicitly
        config["model_provider"] = "bedrock"

        # Ensure region is set
        if aws_region:
            config["region_name"] = aws_region

        # Remove any Anthropic-specific config
        config.pop("api_key", None)

        print(f"Using AWS Bedrock with model: {model_name}")
        print(f"AWS Region: {aws_region or 'default'}")

    else:
        # Anthropic API configuration
        api_key = os.getenv("ANTHROPIC_API_KEY")
        if api_key:
            config["api_key"] = api_key

        print(f"Using Anthropic API with model: {model_name}")

        # OpenAI API configuration
        # api_key = os.getenv("OPENAI_API_KEY")
        # if api_key:
        #     config["api_key"] = api_key

        # config["model_provider"] = "openai"

        # print(f"Using OpenAI API with model: {model_name}")

    # Create and return the LLM
    return init_chat_model(**config)


def map_to_bedrock_model(model_name: str) -> str:
    """
    Map common Anthropic model names to their Bedrock equivalents.

    Args:
        model_name: Anthropic model name

    Returns:
        Bedrock model ID
    """

    # Mapping of Anthropic names to Bedrock IDs
    # Updated with latest available models
    model_mapping = {
        # Claude 3.5 Sonnet
        "claude-3.5-sonnet": "anthropic.claude-3-5-sonnet-20241022-v2:0",
        "claude-3-5-sonnet-20241022": "anthropic.claude-3-5-sonnet-20241022-v2:0",
        "claude-sonnet-4-5-20250929": "anthropic.claude-3-5-sonnet-20241022-v2:0",  # Map Sonnet 4 to 3.5
        # Claude 3 Opus
        "claude-3-opus": "anthropic.claude-3-opus-20240229-v1:0",
        "claude-3-opus-20240229": "anthropic.claude-3-opus-20240229-v1:0",
        # Claude 3 Sonnet
        "claude-3-sonnet": "anthropic.claude-3-sonnet-20240229-v1:0",
        "claude-3-sonnet-20240229": "anthropic.claude-3-sonnet-20240229-v1:0",
        # Claude 3 Haiku
        "claude-3-haiku": "anthropic.claude-3-haiku-20240307-v1:0",
        "claude-3-haiku-20240307": "anthropic.claude-3-haiku-20240307-v1:0",
        # Claude Instant
        "claude-instant-1.2": "anthropic.claude-instant-v1",
        "claude-instant": "anthropic.claude-instant-v1",
        # Claude 2
        "claude-2.1": "anthropic.claude-v2:1",
        "claude-2": "anthropic.claude-v2",
    }

    # Return mapped model or assume it's already a Bedrock ID
    return model_mapping.get(model_name, model_name)


def get_llm_info() -> Dict[str, Any]:
    """
    Get information about the current LLM configuration.

    Returns:
        Dictionary with configuration details
    """

    deployment_env = os.getenv("DEPLOYMENT_ENV", "local")
    aws_region = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION"))
    is_aws = deployment_env == "aws" or aws_region is not None

    info = {
        "deployment_env": deployment_env,
        "provider": "bedrock" if is_aws else "anthropic",
        "aws_region": aws_region if is_aws else None,
        "has_anthropic_key": bool(os.getenv("ANTHROPIC_API_KEY")),
        "has_aws_credentials": bool(os.getenv("AWS_ACCESS_KEY_ID"))
        or bool(os.getenv("AWS_ROLE_ARN")),
        "default_model": (
            os.getenv("BEDROCK_MODEL_ID") if is_aws else os.getenv("ANTHROPIC_MODEL")
        ),
    }

    return info


# Singleton instance for consistent LLM usage across the application
_default_llm: Optional[BaseChatModel] = None


def get_default_llm(**kwargs) -> BaseChatModel:
    """
    Get or create the default LLM instance.

    This ensures consistent LLM usage across the application while
    allowing for environment-specific configuration.

    Args:
        **kwargs: Arguments passed to create_llm on first call

    Returns:
        The default LLM instance
    """
    global _default_llm

    if _default_llm is None:
        _default_llm = create_llm(**kwargs)

    return _default_llm


# For backward compatibility - export a pre-configured instance
# This can be imported directly: from src.llm_factory import llm
llm = None  # Will be initialized on first import
