"""
Customer Support AI Agent — Production-ready for AgentCore Runtime.
Lazy imports (cold start < 5s), managed KB, correct __main__ entrypoint.
"""

import argparse, asyncio, json, logging, os, uuid
from bedrock_agentcore.runtime import BedrockAgentCoreApp

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger("CSAI_Agent")
app = BedrockAgentCoreApp()
os.environ["BYPASS_TOOL_CONSENT"] = "true"

# ── Configuration ───────────────────────────────────────────────────────────
GATEWAY_URL = "https://customersupportgateway-n5poqolcoq.gateway.bedrock-agentcore.us-east-1.amazonaws.com/mcp"
KB_ID = "A0GVRE6LJP"
REGION = "us-east-1"
MEMORY_ID = "CustomerSupportMemory-t1bzbhDvmI"

# ── Lazy factories ──────────────────────────────────────────────────────────
_model = None
_memory_client = None
_bedrock_runtime = None
_control_client = None

def _get_model():
    global _model
    if _model is None:
        from strands.models import BedrockModel
        _model = BedrockModel(model_id="global.amazon.nova-2-lite-v1:0")
    return _model

def _get_memory_client():
    global _memory_client
    if _memory_client is None:
        from bedrock_agentcore.memory import MemoryClient
        _memory_client = MemoryClient(region_name=REGION)
    return _memory_client

def _get_bedrock_runtime():
    global _bedrock_runtime
    if _bedrock_runtime is None:
        import boto3
        _bedrock_runtime = boto3.client("bedrock-agent-runtime", region_name=REGION)
    return _bedrock_runtime

def _get_control_client():
    global _control_client
    if _control_client is None:
        import boto3
        _control_client = boto3.client("bedrock-agentcore-control", region_name=REGION)
    return _control_client

# ── Namespace helper ────────────────────────────────────────────────────────
def get_namespaces(memory_id):
    try:
        resp = _get_control_client().get_memory(memoryId=memory_id)
        strategies = resp.get("memory", {}).get("strategies", [])
    except Exception as e:
        logger.warning(f"Could not fetch memory strategies: {e}")
        return {}
    ns = {}
    for s in strategies:
        name = s.get("name")
        templates = s.get("namespaceTemplates") or s.get("namespaces") or []
        if name and templates:
            ns[name] = templates[0]
    return ns

# ── Memory hook ─────────────────────────────────────────────────────────────
class MemoryHook(HookProvider):
    def __init__(self, actor_id, session_id, memory_id):
        self.actor_id = actor_id
        self.session_id = session_id
        self.memory_id = memory_id
        self.namespaces = get_namespaces(memory_id)

    def _last_user_text(self, messages):
        for m in reversed(messages):
            if m.get("role") == "user":
                c = m.get("content")
                if isinstance(c, str): return c
                if isinstance(c, list) and c and isinstance(c[0], dict):
                    return c[0].get("text")
        return None

    def retrieve_customer_context(self, event):
        messages = event.agent.messages
        if not messages: return
        last = messages[-1]
        if last.get("role") != "user": return
        c = last.get("content")
        if isinstance(c, str): user_query = c
        elif isinstance(c, list) and c and isinstance(c[0], dict):
            user_query = c[0].get("text")
        else: return
        if not user_query: return

        memory_texts = []
        for strategy_name, ns_template in self.namespaces.items():
            namespace = ns_template.replace("{actorId}", self.actor_id)
            try:
                resp = _get_memory_client().retrieve_memories(
                    memory_id=self.memory_id, namespace=namespace,
                    query=user_query, top_k=5,
                )
                if isinstance(resp, dict):
                    items = (resp.get("memories") or resp.get("memoryRecords")
                             or resp.get("records") or [])
                elif isinstance(resp, list):
                    items = resp
                else:
                    items = []

                for mem in items:
                    text = None
                    if isinstance(mem, dict):
                        text = mem.get("text") or mem.get("content")
                        if isinstance(text, dict):
                            text = text.get("text")
                    elif isinstance(mem, str):
                        text = mem
                    elif isinstance(mem, list):
                        parts = []
                        for m in mem:
                            if isinstance(m, dict):
                                t = m.get("text") or m.get("content")
                                if isinstance(t, str): parts.append(t)
                            elif isinstance(m, str):
                                parts.append(m)
                            elif isinstance(m, (list, tuple)) and len(m) >= 2:
                                if isinstance(m[0], str): parts.append(m[0])
                        text = " ".join(parts) if parts else None
                    if text:
                        memory_texts.append(f"[{strategy_name}] {text}")
            except Exception as e:
                logger.warning(f"Memory retrieval failed for {strategy_name}: {e}")

        logger.warning(f"Memory context items: {len(memory_texts)}")
        if memory_texts:
            ctx = "\n---\n".join(memory_texts)
            new_text = f"Customer Context:\n{ctx}\n\n{user_query}"
            if isinstance(last.get("content"), list) and last["content"]:
                last["content"][0]["text"] = new_text
            else:
                last["content"] = new_text

    def save_support_interaction(self, event):
        messages = event.agent.messages
        if len(messages) < 2: return
        user_query = self._last_user_text(messages)
        agent_response = None
        for m in reversed(messages):
            if m.get("role") == "assistant":
                c = m.get("content")
                if isinstance(c, str): agent_response = c
                elif isinstance(c, list) and c and isinstance(c[0], dict):
                    agent_response = c[0].get("text")
                if agent_response: break
        if not (user_query and agent_response): return
        try:
            _get_memory_client().create_event(
                memory_id=self.memory_id, actor_id=self.actor_id,
                session_id=self.session_id,
                messages=[(user_query, "USER"), (agent_response, "ASSISTANT")],
            )
        except Exception as e:
            logger.warning(f"Failed to save memory event: {e}")

    def register_hooks(self, registry):
        from strands.hooks import HookProvider
from strands.hooks import MessageAddedEvent, AfterInvocationEvent
        registry.add_callback(MessageAddedEvent, self.retrieve_customer_context)
        registry.add_callback(AfterInvocationEvent, self.save_support_interaction)

# ── Tool: Knowledge Base (managed KB) ───────────────────────────────────────
def _kb_tool():
    from strands import tool
    @tool
    def search_knowledge_base(query: str) -> str:
        """Search the Amazon product catalog and support knowledge base.

        Use this for product specifications, return policies, warranty details,
        loyalty tier benefits, and order status definitions.

        Args:
            query: The question or topic to search for.

        Returns:
            Relevant text from the knowledge base.
        """
        if not KB_ID: return "Knowledge Base is not configured."
        try:
            response = _get_bedrock_runtime().retrieve(
                knowledgeBaseId=KB_ID,
                retrievalQuery={"text": query},
                retrievalConfiguration={
                    "managedSearchConfiguration": {"numberOfResults": 5}
                },
            )
            chunks = [r["content"]["text"] for r in response.get("retrievalResults", [])
                      if r.get("content", {}).get("text")]
            return "\n---\n".join(chunks) if chunks else "No relevant information found."
        except Exception as e:
            return f"Knowledge Base error: {e}"
    return search_knowledge_base

# ── Tool: Loyalty discount (Code Interpreter) ───────────────────────────────
def _loyalty_tool():
    from strands import tool
    @tool
    def calculate_loyalty_discount(loyalty_points: int, tier: str,
                                   order_total: float,
                                   product_category: str = "standard") -> str:
        """Calculate loyalty discount using the AgentCore Code Interpreter.

        Args:
            loyalty_points: Customer's current points balance.
            tier: Silver, Gold, or Platinum.
            order_total: Order total in USD.
            product_category: standard, device, or fresh.

        Returns:
            JSON string with points redeemed, tier discount, final total,
            points earned, and remaining points.
        """
        code = f"""
import json
earn = {{"standard":1,"device":2,"fresh":5}}
rates = {{"Silver":0.0,"Gold":0.10,"Platinum":0.15}}
points = {loyalty_points}; tier = "{tier}"; total = {order_total}; cat = "{product_category}"
max_redeem = min(points, int(total * 0.5 * 100))
redeemed = (max_redeem // 500) * 500
value = redeemed / 100.0
subtotal = total - value
rate = rates.get(tier, 0.0)
discount = subtotal * rate
final = subtotal - discount
earned = int(final * earn.get(cat, 1))
remaining = points - redeemed + earned
print(json.dumps({{"points_redeemed":redeemed,"points_value_usd":round(value,2),
"subtotal_after_points":round(subtotal,2),"tier":tier,"tier_discount_pct":rate * 100,
"tier_discount_usd":round(discount,2),"final_total":round(final,2),
"total_savings":round(value+discount,2),"points_earned":earned,"remaining_points":remaining}}))
"""
        try:
            from bedrock_agentcore.tools.code_interpreter_client import code_session
            with code_session(REGION) as session:
                result = session.invoke("executeCode",
                    {"language": "python", "code": code, "clearContext": True})
            return json.dumps(result) if isinstance(result, dict) else str(result)
        except Exception as e:
            logger.warning(f"Code Interpreter unavailable, fallback: {e}")
            rate = {"Silver":0.0,"Gold":0.10,"Platinum":0.15}.get(tier, 0.0)
            discount = order_total * rate
            return json.dumps({
                "fallback": True, "tier": tier, "tier_discount_pct": rate * 100,
                "tier_discount_usd": round(discount, 2),
                "final_total": round(order_total - discount, 2),
            })
    return calculate_loyalty_discount

# ── Tool: Browser (AgentCoreBrowser with urllib fallback) ───────────────────
def _browser_tools():
    try:
        from strands_tools.browser import AgentCoreBrowser
        return [AgentCoreBrowser(region=REGION).browser]
    except Exception as e:
        logger.warning(f"AgentCoreBrowser unavailable, using urllib fallback: {e}")
        from strands import tool
        @tool
        def fetch_page_title(url: str) -> str:
            """Fetch the HTML <title> of a web page.

            Args:
                url: Full URL to fetch, e.g. 'https://www.udacity.com'.
            """
            import urllib.request, re
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    html = r.read().decode("utf-8", errors="ignore")
                m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
                if m:
                    return f"Page title: {m.group(1).strip()}"
                return "No <title> found"
            except Exception as e:
                return f"Browser error: {e}"
        return [fetch_page_title]

# ── System prompt ───────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are a friendly, concise customer support agent for an Amazon store.

TOOL USE RULES (MANDATORY — follow exactly):
1. When the user mentions an order ID like ORD-001, immediately call the
   order-tracker gateway tool `get_order` with that order_id. Do NOT ask
   for a customer ID unless the tool errors.
2. When asked to return/refund an item, immediately call the refund-processor
   gateway tool `initiate_refund` with order_id and reason. Do NOT ask for
   confirmation first.
3. For product specs, return policies, warranty info, loyalty tier benefits,
   or order status definitions, call `search_knowledge_base`.
4. For ANY numeric calculation involving points, discounts, or order totals,
   ALWAYS call `calculate_loyalty_discount`. NEVER do the math yourself.
5. For live web pages, call the browser tool.

The first line of every user message contains `(Customer ID: XXXX)` — that is
the customer's ID. Use it where a tool schema requires `customer_id`. Never ask
the customer for their ID again.
"""

# ── Entrypoint ──────────────────────────────────────────────────────────────
@app.entrypoint
@app.entrypoint
async def invoke(payload, context=None):
    from strands import Agent
    from strands.tools.mcp.mcp_client import MCPClient
    from mcp.client.streamable_http import streamable_http_client

    user_input = payload.get("prompt") or payload.get("message") or "Hello!"
    actor_id = payload.get("customer_id", "anonymous")
    session_id = (payload.get("session_id")
                  or (getattr(context, "session_id", None) if context else None)
                  or str(uuid.uuid4()))

    memory_hook = MemoryHook(actor_id, session_id, MEMORY_ID)
    base_tools = [_kb_tool(), _loyalty_tool()] + _browser_tools()
    enriched = f"(Customer ID: {actor_id})\n\n{user_input}"

    # Try WITH gateway tools first (agent lives inside the MCP context)
    try:
        with MCPClient(lambda: streamable_http_client(url=GATEWAY_URL)) as client:
            gateway_tools = client.list_tools_sync()
            logger.warning(f"Loaded {len(gateway_tools)} gateway tools")
            tools = base_tools + gateway_tools

            agent = Agent(model=_get_model(), system_prompt=SYSTEM_PROMPT,
                          tools=tools, hooks=[memory_hook])
            result = agent(enriched)
            try:
                return result.message["content"][0]["text"]
            except (AttributeError, KeyError, TypeError, IndexError):
                return str(result)
    except Exception as e:
        logger.warning(f"Gateway flow failed, running tools-only: {e}")

    # Fallback: run without gateway tools (KB + loyalty + browser only)
    try:
        agent = Agent(model=_get_model(), system_prompt=SYSTEM_PROMPT,
                      tools=base_tools, hooks=[memory_hook])
        result = agent(enriched)
        try:
            return result.message["content"][0]["text"]
        except (AttributeError, KeyError, TypeError, IndexError):
            return str(result)
    except Exception as e:
        logger.exception("Agent invocation failed")
        return f"I encountered an error: {e}"
# ── Correct entrypoint for AgentCore Runtime ────────────────────────────────
if __name__ == "__main__":
    app.run()