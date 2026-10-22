# Model options: local gpt-oss 20B vs. hosted Grok

Status: draft for decision. Local figures were measured on this machine (Apple M5, 32 GB).
Grok figures come from a web search and general knowledge and are **not verified**.

## 1. Capabilities the app needs from a model

| # | Capability | Why Mr.Agent needs it |
| --- | --- | --- |
| 1 | Reliable structured output (tool calls or JSON) | The router, designer and coder all depend on it. This is where the local model fails today. |
| 2 | Long, accurate code generation | A whole module and its tests in a single response. |
| 3 | Self-correction from error logs | The coder reads a failed sandbox run and fixes the code. |
| 4 | Routing and instruction following | The supervisor picks advisor, design or code. |
| 5 | Reasoning and advice quality | The advisor and architecture answers. |
| 6 | Speed | Interactive use. |
| 7 | Privacy and offline use | Whether data can leave the machine. |

## 2. Resources for a local model

| Resource | Today | Notes |
| --- | --- | --- |
| Hardware | M5 Mac, 32 GB RAM, 610 GB free disk | The 20B model takes about 11 GB. Docker, Postgres and the browser share the same RAM. |
| Runtime | Docker Model Runner (llama.cpp) | The weak point: its tool-call parser fails on long outputs. |
| Cost | Free per request | Electricity only. |
| Upkeep | Owned by us | Model updates, server bugs and parser quirks are ours to fix. |
| Larger models | Not realistic | gpt-oss 120B is 63 GB, which exceeds this machine's RAM. |

Measured latency: advice about 15 s, wireframe 15-60 s, code about 2 minutes or more with retries.
Direct calls with small requests succeeded 6 of 6 times; longer outputs failed in the app.

## 3. Comparison

| Capability | Local gpt-oss 20B | Grok (hosted) |
| --- | --- | --- |
| Structured output | Fragile on long outputs | Generally robust (expected, untested) |
| Code quality | Fine for small functions, needs retries | Likely stronger (expected, untested) |
| Speed | Slow: 15 s to minutes | Faster (expected) |
| Context window | 131k | Large (confirm for the chosen model) |
| Privacy | Fully local | Data leaves the machine |
| Cost | $0 | Per token; one search result cited about $2/M input and $6/M output |
| Availability | Works today | Blocked by the corporate proxy until an Infosec exception is approved |

## 4. Failure analysis (local model) and resolution

- With the sandbox on, the coder asked for a long JSON tool call (file contents inside JSON).
  llama.cpp could not parse it and returned HTTP 500 "Failed to parse input" (seen at ~6,600
  characters). In the captured error the model emitted the call on the wrong output channel
  (`<|channel|>final <|constrain|>functions.CodeBundle`).
- The sandbox was also Python-only and offline, so browser or network code (for example a
  `window.fetch` interceptor) could never pass it.
- Not a context limit: the window is 131k tokens.
- **Resolved for the default path:** code generation is now plain text (markdown code blocks,
  any language, no sandbox), so there is nothing to parse. A request for a JavaScript fetch
  interceptor succeeded on the local model. The sandbox is an opt-in UI switch (Python only);
  the tool-call failure can still occur there.
- Still unconfirmed: whether output length or large retry prompts trigger the tool-call
  failure. A direct probe was not completed.

## 5. Code trimmed or still trimmable

- Done: the default code route no longer uses a tool call or the sandbox.
- Still possible: drop the analytics node (one extra model call that mostly returns nothing),
  use fenced JSON for the designer instead of tool calls, and remove the sandbox entirely if
  it is not needed.
- Keep the API, memory and UI; they do not depend on the model.

## 6. Decisions still open

1. Is local-only a requirement, or a stopgap until the Grok exception is approved?
2. Do we keep the opt-in sandbox, or remove it?
3. If local-only, evaluate a code-tuned model (`qwen3-coder` 30B is about 18 GB of weights and
   might fit; untested).
