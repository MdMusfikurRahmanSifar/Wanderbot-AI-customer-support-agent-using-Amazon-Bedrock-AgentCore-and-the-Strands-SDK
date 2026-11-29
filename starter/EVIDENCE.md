# AgentCore Functional Tests Evidence

## Test 1 — Order Tracking
**Prompt:** `Can you track order ORD-001?`

**Output:**
```text
╭───────────────────────────────────────────────────────────────────── CustomerSupportAgent ─────────────────────────────────────────────────────────────────────╮
│ Session: 1523430b-6d99-463d-89ce-ab637de4483c                                                                                                                  │
│ Request ID: 33762e8c-4cf5-4f42-9699-37380ea321ab                                                                                                               │
│ ARN: arn:aws:bedrock-agentcore:us-east-1:005646170260:runtime/CustomerSupportAgent-z1xpq7DUhe                                                                  │
│ Logs: aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --follow       │
│       aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h     │
│ GenAI Dashboard: https://console.aws.amazon.com/cloudwatch/home?region=us-east-1#gen-ai-observability/agent-core                                               │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

Invocation failed: An error occurred (RuntimeClientError) when calling the InvokeAgentRuntime operation: Runtime initialization time exceeded. Please make sure 
that initialization completes in 30s.
```

## Test 2 — Refund Processing
**Prompt:** `I want to return my Kindle Paperwhite (ORD-002). Please initiate a refund.`

**Output:**
```text
╭───────────────────────────────────────────────────────────────────── CustomerSupportAgent ─────────────────────────────────────────────────────────────────────╮
│ Session: 1523430b-6d99-463d-89ce-ab637de4483c                                                                                                                  │
│ Request ID: 60a6d7ee-80a4-4f20-813b-a3deb5caf6bb                                                                                                               │
│ ARN: arn:aws:bedrock-agentcore:us-east-1:005646170260:runtime/CustomerSupportAgent-z1xpq7DUhe                                                                  │
│ Logs: aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --follow       │
│       aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h     │
│ GenAI Dashboard: https://console.aws.amazon.com/cloudwatch/home?region=us-east-1#gen-ai-observability/agent-core                                               │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

Invocation failed: An error occurred (RuntimeClientError) when calling the InvokeAgentRuntime operation: Received error (502) from runtime. Please check your 
CloudWatch logs for more information.
```

## Test 3 — Knowledge Base (RAG)
**Prompt:** `What are the benefits of the Platinum loyalty tier?`

**Output:**
```text
╭───────────────────────────────────────────────────────────────────── CustomerSupportAgent ─────────────────────────────────────────────────────────────────────╮
│ Session: 1523430b-6d99-463d-89ce-ab637de4483c                                                                                                                  │
│ Request ID: 47d54fd7-2eb7-47c5-bddf-dcac53339c5b                                                                                                               │
│ ARN: arn:aws:bedrock-agentcore:us-east-1:005646170260:runtime/CustomerSupportAgent-z1xpq7DUhe                                                                  │
│ Logs: aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --follow       │
│       aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h     │
│ GenAI Dashboard: https://console.aws.amazon.com/cloudwatch/home?region=us-east-1#gen-ai-observability/agent-core                                               │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

Invocation failed: An error occurred (RuntimeClientError) when calling the InvokeAgentRuntime operation: Received error (502) from runtime. Please check your 
CloudWatch logs for more information.
```

## Test 5 — Loyalty Discount Calculation
**Prompt:** `I am a Gold member with 4250 points. Calculate my discount on a $150 standard order.`

**Output:**
```text
╭───────────────────────────────────────────────────────────────────── CustomerSupportAgent ─────────────────────────────────────────────────────────────────────╮
│ Session: 1523430b-6d99-463d-89ce-ab637de4483c                                                                                                                  │
│ Request ID: 75691b4b-0c9a-4fc1-af0c-951720343591                                                                                                               │
│ ARN: arn:aws:bedrock-agentcore:us-east-1:005646170260:runtime/CustomerSupportAgent-z1xpq7DUhe                                                                  │
│ Logs: aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --follow       │
│       aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h     │
│ GenAI Dashboard: https://console.aws.amazon.com/cloudwatch/home?region=us-east-1#gen-ai-observability/agent-core                                               │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

Invocation failed: An error occurred (RuntimeClientError) when calling the InvokeAgentRuntime operation: An error occurred when starting the runtime. Please check
your CloudWatch logs for more information.
```

## Test 6 — Browser Tool
**Prompt:** `Go to https://www.udacity.com and tell me the page title.`

**Output:**
```text
╭───────────────────────────────────────────────────────────────────── CustomerSupportAgent ─────────────────────────────────────────────────────────────────────╮
│ Session: 1523430b-6d99-463d-89ce-ab637de4483c                                                                                                                  │
│ Request ID: 6585036a-46ec-470a-9cd7-b4b5161b9537                                                                                                               │
│ ARN: arn:aws:bedrock-agentcore:us-east-1:005646170260:runtime/CustomerSupportAgent-z1xpq7DUhe                                                                  │
│ Logs: aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --follow       │
│       aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h     │
│ GenAI Dashboard: https://console.aws.amazon.com/cloudwatch/home?region=us-east-1#gen-ai-observability/agent-core                                               │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

Invocation failed: An error occurred (RuntimeClientError) when calling the InvokeAgentRuntime operation: An error occurred when starting the runtime. Please check
your CloudWatch logs for more information.
```

## Test 4 — Long-Term Memory (Cross-Session)
**Session A — Introduce yourself:** `Hi, I am Jane. I prefer concise responses.`

**Output:**
```text
╭───────────────────────────────────────────────────────────────────── CustomerSupportAgent ─────────────────────────────────────────────────────────────────────╮
│ Session: 1523430b-6d99-463d-89ce-ab637de4483c                                                                                                                  │
│ Request ID: 212e39ce-394a-4e4e-9e7b-cce66b1ccc14                                                                                                               │
│ ARN: arn:aws:bedrock-agentcore:us-east-1:005646170260:runtime/CustomerSupportAgent-z1xpq7DUhe                                                                  │
│ Logs: aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --follow       │
│       aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h     │
│ GenAI Dashboard: https://console.aws.amazon.com/cloudwatch/home?region=us-east-1#gen-ai-observability/agent-core                                               │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

Invocation failed: An error occurred (RuntimeClientError) when calling the InvokeAgentRuntime operation: An error occurred when starting the runtime. Please check
your CloudWatch logs for more information.
```

**Session B — Verify recall:** `Do you remember my name and communication preference?`

**Output:**
```text
╭───────────────────────────────────────────────────────────────────── CustomerSupportAgent ─────────────────────────────────────────────────────────────────────╮
│ Session: 1523430b-6d99-463d-89ce-ab637de4483c                                                                                                                  │
│ Request ID: 08c1f2b1-2651-4f2c-9982-142a104cfbe9                                                                                                               │
│ ARN: arn:aws:bedrock-agentcore:us-east-1:005646170260:runtime/CustomerSupportAgent-z1xpq7DUhe                                                                  │
│ Logs: aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --follow       │
│       aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h     │
│ GenAI Dashboard: https://console.aws.amazon.com/cloudwatch/home?region=us-east-1#gen-ai-observability/agent-core                                               │
╰────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

Invocation failed: An error occurred (RuntimeClientError) when calling the InvokeAgentRuntime operation: Runtime initialization time exceeded. Please make sure 
that initialization completes in 30s.
```

