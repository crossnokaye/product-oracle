"""
LLM Factory - Environment-aware LLM initialization

This module provides intelligent LLM initialization that automatically:
- Uses Anthropic API directly when running locally
- Uses AWS Bedrock when running in AWS with IRSA roles
- Requires minimal configuration changes
- Sanitizes messages to prevent trailing whitespace errors
"""

import os
from typing import Optional, Dict, Any, Iterable, Union, List, AsyncIterator, Iterator
from langchain.chat_models import init_chat_model
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import BaseMessage, AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.runnables import Runnable, RunnableConfig
from botocore.config import Config

INFERENCE_PROFILE_MAP = {
    # Claude Sonnet 4.5 (default)
    "anthropic.claude-sonnet-4-5-20250929-v1:0": "arn:aws:bedrock:us-west-2:027136970022:inference-profile/us.anthropic.claude-sonnet-4-5-20250929-v1:0",
    # Claude Sonnet 4
    "anthropic.claude-sonnet-4-20250514-v1:0": "arn:aws:bedrock:us-west-2:027136970022:inference-profile/us.anthropic.claude-sonnet-4-20250514-v1:0",
    # Claude 3.5 Sonnet (fallback)
    "anthropic.claude-3-5-sonnet-20241022-v2:0": "arn:aws:bedrock:us-west-2:027136970022:inference-profile/us.anthropic.claude-3-5-sonnet-20241022-v2:0",
    "anthropic.claude-3-5-sonnet-20240620-v1:0": "arn:aws:bedrock:us-west-2:027136970022:inference-profile/us.anthropic.claude-3-5-sonnet-20240620-v1:0",
    # Claude 3 Sonnet
    "anthropic.claude-3-sonnet-20240229-v1:0": "arn:aws:bedrock:us-west-2:027136970022:inference-profile/us.anthropic.claude-3-sonnet-20240229-v1:0",
    # Claude 3 Haiku
    "anthropic.claude-3-haiku-20240307-v1:0": "arn:aws:bedrock:us-west-2:027136970022:inference-profile/us.anthropic.claude-3-haiku-20240307-v1:0",
    # Claude 3 Opus
    "anthropic.claude-3-opus-20240229-v1:0": "arn:aws:bedrock:us-west-2:027136970022:inference-profile/us.anthropic.claude-3-opus-20240229-v1:0",
}

DEFAULT_BEDROCK_MODEL_ID = "us.anthropic.claude-sonnet-4-5-20250929-v1:0"
_REGIONAL_PREFIXES = {"us", "eu", "ap", "ca", "sa", "me"}


# ========== Message Sanitization Utilities ==========


def sanitize_message_content(content: Any) -> Any:
    """
    Remove trailing whitespace from message content.
    
    Handles various content types:
    - String: Strip trailing whitespace
    - List: Recursively sanitize each item
    - Dict: Recursively sanitize text fields
    - Other: Return unchanged
    
    Args:
        content: Message content to sanitize
        
    Returns:
        Sanitized content with trailing whitespace removed
    """
    if content is None:
        return content
    
    if isinstance(content, str):
        return content.rstrip()
    
    elif isinstance(content, list):
        # Recursively sanitize list items
        return [sanitize_message_content(item) for item in content]
    
    elif isinstance(content, dict):
        # Sanitize text fields in dict (for multimodal content)
        sanitized = {}
        for key, value in content.items():
            if key == "text" and isinstance(value, str):
                sanitized[key] = value.rstrip()
            elif isinstance(value, (str, list, dict)):
                sanitized[key] = sanitize_message_content(value)
            else:
                sanitized[key] = value
        return sanitized
    
    # Return other types unchanged
    return content


def sanitize_message(message: BaseMessage) -> BaseMessage:
    """
    Sanitize a single message by removing trailing whitespace from content.
    
    Preserves all message metadata including:
    - Tool calls
    - Tool call IDs
    - Response metadata
    - Additional kwargs
    
    Args:
        message: Message to sanitize
        
    Returns:
        New message instance with sanitized content
    """
    if not hasattr(message, 'content'):
        return message
    
    # Get sanitized content
    sanitized_content = sanitize_message_content(message.content)
    
    # Create new message with sanitized content
    # Preserve all other attributes
    if hasattr(message, 'model_dump'):
        # Pydantic v2
        message_dict = message.model_dump()
    elif hasattr(message, 'dict'):
        # Pydantic v1
        message_dict = message.dict()
    else:
        # Fallback: manually construct dict
        message_dict = {
            'content': message.content,
            'additional_kwargs': getattr(message, 'additional_kwargs', {}),
        }
        if hasattr(message, 'tool_calls'):
            message_dict['tool_calls'] = message.tool_calls
        if hasattr(message, 'tool_call_id'):
            message_dict['tool_call_id'] = message.tool_call_id
        if hasattr(message, 'name'):
            message_dict['name'] = message.name
    
    # Update content
    message_dict['content'] = sanitized_content
    
    # Create new message of same type
    return type(message)(**message_dict)


def sanitize_messages(messages: Union[List[BaseMessage], BaseMessage]) -> Union[List[BaseMessage], BaseMessage]:
    """
    Sanitize message(s) by removing trailing whitespace.
    
    Args:
        messages: Single message or list of messages to sanitize
        
    Returns:
        Sanitized message(s) with same structure as input
    """
    if isinstance(messages, list):
        return [sanitize_message(msg) for msg in messages]
    else:
        return sanitize_message(messages)


# ========== LLM Wrapper for Message Sanitization ==========


class SanitizedLLMWrapper(Runnable):
    """
    Wrapper that automatically sanitizes messages before LLM invocation.
    
    This wrapper prevents the Anthropic API error:
    "messages: final assistant content cannot end with trailing whitespace"
    
    The wrapper:
    1. Intercepts all invoke/ainvoke/stream/astream calls
    2. Sanitizes the messages parameter to remove trailing whitespace
    3. Passes sanitized messages to the underlying LLM
    4. Returns the LLM response unchanged
    5. Preserves all LLM functionality including structured output
    
    Usage:
        base_llm = ChatAnthropic(model="claude-3-5-sonnet-20241022")
        llm = SanitizedLLMWrapper(base_llm)
        
        # All calls automatically sanitize messages
        response = llm.invoke([HumanMessage(content="Hello\n\n")])  # Safe!
    """
    
    def __init__(self, llm: BaseChatModel):
        """
        Initialize wrapper with base LLM.
        
        Args:
            llm: Base LLM instance to wrap
        """
        self._llm = llm
    
    def _sanitize_input(self, input: Any) -> Any:
        """
        Sanitize input before passing to LLM.
        
        Handles:
        - List of messages
        - Single message
        - Dict with 'messages' key
        - Other inputs (passed through unchanged)
        
        Args:
            input: Input to sanitize
            
        Returns:
            Sanitized input
        """
        if isinstance(input, list):
            # List of messages
            return sanitize_messages(input)
        elif isinstance(input, BaseMessage):
            # Single message
            return sanitize_message(input)
        elif isinstance(input, dict) and 'messages' in input:
            # Dict with messages key
            sanitized = input.copy()
            sanitized['messages'] = sanitize_messages(input['messages'])
            return sanitized
        else:
            # Other input types - pass through unchanged
            return input
    
    def invoke(self, input: Any, config: Optional[RunnableConfig] = None, **kwargs) -> Any:
        """Invoke LLM with sanitized input."""
        sanitized_input = self._sanitize_input(input)
        return self._llm.invoke(sanitized_input, config=config, **kwargs)
    
    async def ainvoke(self, input: Any, config: Optional[RunnableConfig] = None, **kwargs) -> Any:
        """Async invoke LLM with sanitized input."""
        sanitized_input = self._sanitize_input(input)
        return await self._llm.ainvoke(sanitized_input, config=config, **kwargs)
    
    def stream(self, input: Any, config: Optional[RunnableConfig] = None, **kwargs) -> Iterator:
        """Stream LLM response with sanitized input."""
        sanitized_input = self._sanitize_input(input)
        return self._llm.stream(sanitized_input, config=config, **kwargs)
    
    async def astream(self, input: Any, config: Optional[RunnableConfig] = None, **kwargs) -> AsyncIterator:
        """Async stream LLM response with sanitized input."""
        sanitized_input = self._sanitize_input(input)
        return self._llm.astream(sanitized_input, config=config, **kwargs)
    
    def with_structured_output(self, schema: Any, **kwargs) -> Any:
        """
        Return structured output LLM directly WITHOUT additional wrapping.
        
        The base LLM is already sanitized, so messages going into 
        with_structured_output are clean. Double-wrapping breaks the
        structured output mechanism and causes hangs.
        
        Args:
            schema: Pydantic model or schema for structured output
            **kwargs: Additional arguments for with_structured_output
            
        Returns:
            Structured output LLM (not wrapped again)
        """
        # Get structured output LLM from the underlying (already sanitized) LLM
        structured_llm = self._llm.with_structured_output(schema, **kwargs)
        
        # Return it directly - messages are already sanitized through base LLM
        return structured_llm
    
    def __getattr__(self, name: str) -> Any:
        """
        Forward any other attribute access to underlying LLM.
        
        This ensures compatibility with any LLM-specific methods or properties.
        """
        return getattr(self._llm, name)


def create_llm_for_agents(
    model_name: Optional[str] = None, temperature: float = 0.1, **kwargs
) -> BaseChatModel:
    """
    Create an UNWRAPPED LLM instance specifically for use in agents.
    
    Agents don't need the SanitizedLLMWrapper because:
    - They sanitize messages in pre_model_hook before LLM sees them
    - LangGraph's response_format expects a raw ChatModel, not a wrapper
    - Wrapping causes type errors when LangGraph calls with_structured_output
    
    Use this function when:
    - Creating agents with create_react_agent
    - Using response_format parameter
    - Working with LangGraph's built-in structured output
    
    For direct LLM usage (like summarization), use create_llm() instead.
    
    Args:
        model_name: Optional model name override
        temperature: Model temperature (default 0.1)
        **kwargs: Additional arguments passed to init_chat_model
        
    Returns:
        Unwrapped ChatModel instance ready for agent use
    """
    return _create_base_llm(model_name, temperature, **kwargs)


def create_llm(
    model_name: Optional[str] = None, temperature: float = 0.1, **kwargs
) -> BaseChatModel:
    """
    Create a WRAPPED LLM instance with message sanitization.
    
    Use this function for:
    - Direct LLM invocations (like summarization)
    - Cases where you're calling with_structured_output yourself
    - Non-agent LLM usage
    
    For agents, use create_llm_for_agents() instead to avoid type conflicts
    with LangGraph's response_format parameter.

    Args:
        model_name: Optional model name override. If not provided, uses environment
                   variable or defaults to Claude Sonnet 4
        temperature: Model temperature (default 0.1)
        **kwargs: Additional arguments passed to init_chat_model

    Returns:
        Wrapped LLM instance with message sanitization

    Examples:
        # Default usage (auto-detects environment)
        llm = create_llm()

        # Override model
        llm = create_llm(model_name="claude-sonnet-4-5-20250929")

        # Pass additional options
        llm = create_llm(max_tokens=4096, streaming=True)
    """
    base_llm = _create_base_llm(model_name, temperature, **kwargs)
    
    # Wrap with sanitization for direct usage
    wrapped_llm = SanitizedLLMWrapper(base_llm)
    print(f"✅ LLM wrapped with message sanitization")
    
    return wrapped_llm


def _create_base_llm(
    model_name: Optional[str] = None, temperature: float = 0.1, **kwargs
) -> BaseChatModel:
    """
    Internal function to create the base LLM without wrapping.
    
    Args:
        model_name: Optional model name override
        temperature: Model temperature (default 0.1)
        **kwargs: Additional arguments passed to init_chat_model
        
    Returns:
        Base ChatModel instance
    """

    # Check if we're running in AWS
    deployment_env = os.getenv("DEPLOYMENT_ENV", "").lower()
    aws_region = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION"))
    is_aws = deployment_env == "aws" or aws_region is not None
    # is_aws = False

    # Determine the model name
    if model_name is None:
        model_name = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-5-20250929")

    # Prepare the configuration
    config: Dict[str, Any] = {
        "temperature": temperature,

        **kwargs,  # Pass through any additional arguments first
    }
    # Force max_tokens to 60000 - cannot be overridden by kwargs
    config["max_tokens"] = 60000

    if is_aws:
        # AWS Bedrock configuration
        # The AWS SDK will automatically use IRSA role credentials
        # No need to pass credentials explicitly
        config["model_provider"] = "bedrock"

        # Ensure region is set
        if aws_region:
            config["region_name"] = aws_region

        # Configure boto3 timeouts and retries for long-running operations
        # This prevents ReadTimeoutErrors during report generation
        boto_config = Config(
            # Timeouts - generous for long report generation with structured output
            read_timeout=300,           # 5 minutes for structured output generation
            connect_timeout=60,         # Standard connection timeout
            
            # Retries - adaptive is best for production resilience
            retries={
                'max_attempts': 3,
                'mode': 'adaptive'      # Adjusts retry behavior based on service responses
            },
            
            # Connection pooling - supports concurrent investigations
            max_pool_connections=50,
            
            # User agent - helps with debugging in CloudWatch logs
            user_agent_extra='product-oracle-v2'
        )
        config["config"] = boto_config
        
        print(f"✅ Boto3 Config applied: read_timeout=300s, adaptive retries, max_pool=50")

        # Remove any Anthropic-specific config
        config.pop("api_key", None)

        inference_profile_arn = os.getenv("BEDROCK_INFERENCE_PROFILE_ARN")
        inference_profile_id = os.getenv("BEDROCK_INFERENCE_PROFILE_ID")

        model_name, inference_profile_id, inference_profile_arn = resolve_bedrock_identifiers(
            model_name, inference_profile_id, inference_profile_arn
        )

        if model_name and not inference_profile_arn:
            inference_profile_arn = INFERENCE_PROFILE_MAP.get(model_name)

        if inference_profile_arn and not inference_profile_id:
            inference_profile_id = inference_profile_arn.rsplit("/", 1)[-1]

        if not model_name and inference_profile_id:
            model_name, inference_profile_id, inference_profile_arn = resolve_bedrock_identifiers(
                inference_profile_id, inference_profile_id, inference_profile_arn
            )

        bedrock_model_identifier = model_name

        if inference_profile_arn:
            # InvokeModel expects the inference profile identifier as the model ID;
            # extra inference_profile_* parameters cause a ValidationException.
            if inference_profile_id:
                bedrock_model_identifier = inference_profile_id
            else:
                bedrock_model_identifier = inference_profile_arn
            print(f"Using AWS Bedrock inference profile: {inference_profile_arn}")
            if model_name:
                print(f"Resolved Bedrock foundation model: {model_name}")
            print(f"AWS Region: {aws_region or 'default'}")
        elif inference_profile_id:
            bedrock_model_identifier = inference_profile_id
            print(f"Using AWS Bedrock inference profile ID: {inference_profile_id}")
            if model_name:
                print(f"Resolved Bedrock foundation model: {model_name}")
            print(f"AWS Region: {aws_region or 'default'}")
        else:
            print(f"Using AWS Bedrock foundation model: {model_name}")
            print(f"AWS Region: {aws_region or 'default'}")

        if bedrock_model_identifier:
            config["model"] = bedrock_model_identifier

    else:
        config["model"] = model_name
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

    base_llm = init_chat_model(**config)
    
    # Return unwrapped base LLM
    # Wrapping happens in create_llm() if needed
    return base_llm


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
        "claude-sonnet-4-5-20250929": "anthropic.claude-sonnet-4-5-20250929-v1:0",
        "claude-4.5-sonnet": "anthropic.claude-sonnet-4-5-20250929-v1:0",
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

    if model_name.startswith("global."):
        # Bedrock global identifiers don't work with chat models; strip the prefix.
        model_name = model_name[len("global.") :]

    # Return mapped model or assume it's already a Bedrock ID
    return model_mapping.get(model_name, model_name)


def resolve_bedrock_identifiers(
    identifier: Optional[str],
    inference_profile_id: Optional[str],
    inference_profile_arn: Optional[str],
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Normalize the various ways a Bedrock target can be specified.

    Supports foundation model names (e.g., "claude-3-sonnet"),
    full Bedrock IDs (e.g., "anthropic.claude-3-sonnet-20240229-v1:0"),
    inference profile IDs (e.g., "us.anthropic.claude-3-sonnet-20240229-v1:0"),
    and inference profile ARNs.
    """

    if not identifier:
        return None, inference_profile_id, inference_profile_arn

    value = identifier.strip()

    if value.startswith("arn:aws:bedrock:"):
        if not inference_profile_arn:
            inference_profile_arn = value
        if not inference_profile_id:
            inference_profile_id = value.rsplit("/", 1)[-1]
        return None, inference_profile_id, inference_profile_arn

    if value.startswith("global."):
        value = value[len("global.") :]

    prefix, sep, remainder = value.partition(".")
    if sep and prefix in _REGIONAL_PREFIXES and remainder:
        if not inference_profile_id:
            inference_profile_id = value
        value = remainder

    model_name = map_to_bedrock_model(value)

    return model_name, inference_profile_id, inference_profile_arn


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
