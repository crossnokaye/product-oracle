# LLM Configuration (Concise)

Product Oracle is LLM-agnostic and works with any LangChain-compatible model. It’s optimized and tested with Anthropic Claude models. For reliable multi-agent investigations, use models with a 200K+ token context window.

Why Anthropic Claude?
Claude was selected as the best all-rounder at the time: reliable structured outputs, 200K+ context, and strong multi-agent coordination. The system has been tuned against Claude models in production.

## Quick Start

Development (Anthropic API)
```bash
# .env
ANTHROPIC_API_KEY=sk-ant-api03-your-key
# Optional: choose model
# ANTHROPIC_MODEL=claude-3-5-sonnet-20241022
```

Production (AWS Bedrock)
```bash
# .env
AWS_REGION=us-west-2
# Optional: choose model or inference profile
# BEDROCK_MODEL_ID=anthropic.claude-sonnet-4-5-20250929-v1:0
# BEDROCK_INFERENCE_PROFILE_ARN=arn:aws:bedrock:...
```

Provider selection (precedence):
- DEPLOYMENT_ENV=aws → Bedrock
- Else if AWS_REGION set and no ANTHROPIC_API_KEY → Bedrock
- Else if ANTHROPIC_API_KEY set → Anthropic API

## Model Selection

Critical requirement: 200K+ token context window
- Investigations combine multiple large sources (often 100K+ tokens).
- Multi-agent flow needs prior context preserved.
- Our memory hook summarizes large tool outputs to avoid overflow, but a large window is still important.

Choose a tier:
- Fast (e.g., Claude 3 Haiku): lowest cost and latency; good for simple checks and dev.
- Balanced (e.g., Claude 3.5 Sonnet): default for most production investigations.
- Smart (e.g., Claude Sonnet 4/4.5): best for complex, high-stakes investigations.

## Essential Environment Variables

- ANTHROPIC_API_KEY: Use Anthropic API locally/dev.
- ANTHROPIC_MODEL: Optional model override (e.g., claude-3-5-sonnet-20241022).
- AWS_REGION: Enables Bedrock in that region.
- BEDROCK_MODEL_ID: Bedrock foundation model (anthropic.{model}-{version}).
- BEDROCK_INFERENCE_PROFILE_ARN / BEDROCK_INFERENCE_PROFILE_ID: Use Bedrock inference profiles (optional).

Model selection precedence:
- Anthropic API: ANTHROPIC_MODEL if set; else defaults to Claude Sonnet 4.5.
- Bedrock: INFERENCE_PROFILE (ARN/ID) if set; else BEDROCK_MODEL_ID; else defaults to Claude Sonnet 4.5 profile.

See full variable list in ENV_TEMPLATE.md.

## Minimal Configuration Examples

Development (Anthropic)
```bash
ANTHROPIC_API_KEY=sk-ant-api03-your-key
# Optional:
# ANTHROPIC_MODEL=claude-3-5-sonnet-20241022
```

Production (Bedrock)
```bash
AWS_REGION=us-west-2
# Optional:
# BEDROCK_MODEL_ID=anthropic.claude-sonnet-4-5-20250929-v1:0
# or BEDROCK_INFERENCE_PROFILE_ARN=arn:aws:bedrock:...
```

## Implementation Notes (Brief)

- Message sanitization: outbound messages are trimmed to prevent API formatting errors.
- Memory management: a custom pre-model hook monitors tool outputs and triggers summarization at ~20K tokens using chunked summarization (large outputs are split and condensed to fit context). This reduces overflow while preserving essential facts.
- For internals, see ARCHITECTURE.md.

## Troubleshooting (Common)

- Authentication
  - Anthropic: verify ANTHROPIC_API_KEY is loaded.
  - Bedrock: verify AWS permissions and model access in the target region.
- Model not found (Bedrock)
  - Use a valid BEDROCK_MODEL_ID or an inference profile available in your region.
- Context window exceeded
  - Summarization automatically kicks in; reduce investigation scope or use a 200K context model.
- Structured output parsing
  - Prefer balanced/smarter models for reliability; keep temperature low (default 0.1).

More details: TROUBLESHOOTING.md and FAQ.md.

## Links

- ENV variables template: ../reference/ENV_TEMPLATE.md
- Architecture overview: ../../getting-started/ARCHITECTURE.md
- Troubleshooting guide: ../../guides/TROUBLESHOOTING.md
- Getting started: ../../getting-started/OVERVIEW.md
