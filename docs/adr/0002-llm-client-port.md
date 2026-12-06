# 0002 — LLM access through an `LLMClient` port, shaped like Bedrock Converse

- Status: accepted
- Date: 2026-12-04

## Context

The agent's core is a tool-use loop: send the conversation and the available tools
to a model, get back either a final answer or a request to call tools, run the
tools, append the results, repeat. That loop has to be:

- **testable without the network** (CLAUDE.md invariant 4): unit tests must be
  deterministic and free;
- **bounded and observable** (invariants 6 and 7): every call reports token usage
  and the model id, and the loop decides when to stop;
- **defensible line by line**: the control flow is the interesting part of the
  project and must not be hidden inside a framework.

Production runs on AWS Bedrock. Its **Converse API** is model-agnostic within
Bedrock: one request shape (messages made of content blocks, a separate system
prompt, a tool configuration) and one response shape (an assistant message, a
`stopReason`, token `usage`) across Claude, Llama, Mistral, etc.

## Decision

1. The agent talks to models only through an `LLMClient` port
   (`opspilot_agent.llm.port`): a single `async complete(LLMRequest) -> LLMResponse`.
2. The port's types mirror Converse: `TextBlock`, `ToolUseBlock`, `ToolResultBlock`,
   `Message`, `ToolSpec`, `stop_reason`, `TokenUsage`, `model_id`. The Bedrock adapter
   then becomes a thin, almost 1:1 translation.
3. Adapters translate provider failures into domain errors (`LLMError` and
   subclasses) that say whether a retry makes sense. Provider exceptions never leak
   past an adapter.
4. Adapters: a **scripted fake** (now) and **Bedrock Converse** (later, out of scope
   for Day 1). Both must pass a shared contract test suite.
5. No streaming in the port for now: the investigation loop consumes whole turns.

## Alternatives considered

- **LangChain / LlamaIndex agents**: fast to prototype, but they own the loop,
  the message model and the retry policy, which are exactly the parts this project
  must enforce (bounded steps, tracing, approval boundaries) and explain.
- **OpenAI-style chat messages** as the internal format: widely known, but tool
  calls and tool results are modelled differently from Converse, so the Bedrock
  adapter would carry more translation logic and more edge cases.
- **Calling boto3 directly from the agent loop**: simplest, but couples the loop to
  AWS and makes every unit test need stubs of botocore.

## Consequences

- Swapping or adding a model provider is an adapter plus the contract suite.
- Converse-specific features we don't model (guardrail traces, image/document
  blocks, prompt caching hints) need an explicit change to the port.
- Streaming, if needed for a UI, is a new method on the port, not a change to
  `complete`.
