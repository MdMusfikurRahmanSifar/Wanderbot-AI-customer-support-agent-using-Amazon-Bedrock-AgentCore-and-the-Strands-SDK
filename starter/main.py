"""Customer Support AI Agent — Production-ready for AgentCore Runtime."""

import json, logging, os, uuid
from bedrock_agentcore.runtime import BedrockAgentCoreApp

from strands.hooks import HookProvider, MessageAddedEvent, AfterInvocationEvent

logging.basicConfig(level=logging.INFO) 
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
        strat_type = s.get("type") or s.get("name", "unknown")
        templates = s.get("namespaceTemplates") or s.get("namespaces") or []
        if strat_type and templates:
            ns[strat_type] = templates[0]
    return ns

# ── Memory hook ─────────────────────────────────────────────────────────────
class MemoryHook(HookProvider):
    def __init__(self, actor_id, session_id, memory_id):
        self.actor_id = actor_id
        self.session_id = session_id
        self.memory_id = memory_id
        # ADD THIS LOGGING LINE:
        logger.info(f"[MEMORY HOOK INIT] Actor: {self.actor_id} | Session: {self.session_id}")
        self.namespaces = get_namespaces(memory_id)

    def retrieve_customer_context(self, event):
        messages = event.agent.messages
        if not messages: return
        last = messages[-1]
        if last.get("role") != "user": return
        
        user_query = None
        c = last.get("content")
        if isinstance(c, str): user_query = c
        elif isinstance(c, list):
            for block in c:
                if isinstance(block, dict) and block.get("text"):
                    user_query = block["text"]
                    break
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
                    items = resp.get("memories") or resp.get("memoryRecords") or []
                elif isinstance(resp, list):
                    items = resp
                else:
                    items = []

                for mem in items:
                    text = None
                    if isinstance(mem, dict):
                        text = mem.get("text") or mem.get("content")
                        if isinstance(text, dict): text = text.get("text")
                    elif isinstance(mem, list):
                        parts = []
                        for m in mem:
                            if isinstance(m, dict) and m.get("text"): parts.append(m["text"])
                            elif isinstance(m, str): parts.append(m)
                        text = " ".join(parts) if parts else None
                    elif isinstance(mem, str):
                        text = mem

                    if text:
                        memory_texts.append(f"[{strategy_name}] {text}")
            except Exception as e:
                logger.warning(f"Memory retrieval failed for {strategy_name}: {e}")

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
        
        user_query = None
        agent_response = None

        for m in reversed(messages):
            role = m.get("role")
            c = m.get("content")
            text = None
            
            if isinstance(c, str): text = c
            elif isinstance(c, list):
                for block in c:
                    if isinstance(block, dict) and block.get("text"):
                        text = block["text"]
                        break
            
            if not text:
                continue

            if role == "assistant" and agent_response is None:
                agent_response = text
            elif role == "user" and user_query is None:
                user_query = text
                break

        if not (user_query and agent_response): return
        try:
            # ADD THIS LOGGING LINE:
            logger.info(f"[MEMORY SAVING] Saving interaction for Session: {self.session_id}")
            _get_memory_client().create_event(
                memory_id=self.memory_id, actor_id=self.actor_id,
                session_id=self.session_id,
                messages=[(user_query, "USER"), (agent_response, "ASSISTANT")],
            )
        except Exception as e:
            logger.warning(f"Failed to save memory event: {e}")

    def register_hooks(self, registry):
        registry.add_callback(MessageAddedEvent, self.retrieve_customer_context)
        registry.add_callback(AfterInvocationEvent, self.save_support_interaction)

# ── Log tool results by inspecting agent.messages (no event hooks) ──────────
def _log_tool_results(agent):
    """Walk agent.messages and log any tool-result content blocks."""
    try:
        for msg in agent.messages:
            role = msg.get("role", "")
            content = msg.get("content", [])
            if role not in ("user", "tool"):
                continue
            if isinstance(content, list):
                for block in content:
                    if not isinstance(block, dict):
                        continue
                    if "toolResult" in block or "tool_result" in block:
                        logger.info("=== GATEWAY TOOL RESULT ===")
                        logger.info(json.dumps(block, default=str))
                        logger.info("===========================")
                    elif "toolUse" in block or "tool_use" in block:
                        logger.info("=== GATEWAY TOOL CALL ===")
                        logger.info(json.dumps(block, default=str))
                        logger.info("=========================")
    except Exception as e:
        logger.warning(f"Could not log tool results: {e}")

# ── Tool: Knowledge Base (managed KB) ───────────────────────────────────────
def _kb_tool():
    from strands import tool
    @tool
    def search_knowledge_base(query: str) -> str:
        """Search the Amazon product catalog and support knowledge base for product specs, return policies, warranty details, loyalty tier benefits, and order status definitions."""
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
            result = "\n---\n".join(chunks) if chunks else "No relevant information found."
            logger.info(f"=== KB TOOL RESULT ===\n{result}\n=====================")
            return result
        except Exception as e:
            return f"Knowledge Base error: {e}"
    return search_knowledge_base

# ── Tool: Loyalty discount (Code Interpreter) ───────────────────────────────
def _loyalty_tool():
    from strands import tool
    @tool
    def calculate_loyalty_discount(loyalty_points: int, tier: str, order_total: float, product_category: str = "standard") -> str:
        """Calculate loyalty discount using the AgentCore Code Interpreter."""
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
                result = session.invoke("executeCode", {"language": "python", "code": code, "clearContext": True})
            output = json.dumps(result) if isinstance(result, dict) else str(result)
            logger.info(f"=== LOYALTY TOOL RESULT ===\n{output}\n===========================")
            return output
        except Exception as e:
            logger.warning(f"Code Interpreter unavailable, fallback: {e}")
            rate = {"Silver":0.0,"Gold":0.10,"Platinum":0.15}.get(tier, 0.0)
            discount = order_total * rate
            final = round(order_total - discount, 2)
            fallback = {
                "fallback": True, "tier": tier, "tier_discount_pct": rate * 100,
                "tier_discount_usd": round(discount, 2), "final_total": final,
                "points_redeemed": 0, "remaining_points": loyalty_points + int(final)
            }
            logger.info(f"=== LOYALTY FALLBACK RESULT ===\n{json.dumps(fallback)}\n===============================")
            return json.dumps(fallback)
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
            """Fetch the HTML <title> of a web page."""
            import urllib.request, re
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    html = r.read().decode("utf-8", errors="ignore")
                m = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
                if m:
                    result = f"Page title: {m.group(1).strip()}"
                else:
                    result = "No <title> found"
                logger.info(f"=== BROWSER TOOL RESULT ===\n{result}\n===========================")
                return result
            except Exception as e:
                return f"Browser error: {e}"
        return [fetch_page_title]

# ── System prompt ───────────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are a friendly, concise customer support agent for an Amazon store.

TOOL USE RULES (MANDATORY — follow exactly):
1. When the user mentions an order ID like ORD-001, immediately call the order-tracker gateway tool `get_order` with that order_id.
2. When asked to return/refund an item, immediately call the refund-processor gateway tool `initiate_refund` with order_id and reason.
3. For product specs, return policies, warranty info, loyalty tier benefits, or order status definitions, call `search_knowledge_base`.
4. For ANY numeric calculation involving points, discounts, or order totals, ALWAYS call `calculate_loyalty_discount`.
5. For live web pages, call the browser tool.

The first line of every user message contains `(Customer ID: XXXX)` — that is the customer's ID. Use it where a tool schema requires `customer_id`. Never ask the customer for their ID again.
"""

# ── Entrypoint ──────────────────────────────────────────────────────────────
@app.entrypoint
async def invoke(payload, context=None):
    from strands import Agent
    from strands.tools.mcp.mcp_client import MCPClient
    from mcp.client.streamable_http import streamable_http_client

    user_input = payload.get("prompt") or payload.get("message") or "Hello!"
    actor_id = payload.get("customer_id", "anonymous")
    session_id = (payload.get("session_id") or (getattr(context, "session_id", None) if context else None) or str(uuid.uuid4()))

    memory_hook = MemoryHook(actor_id, session_id, MEMORY_ID)
    base_tools = [_kb_tool(), _loyalty_tool()] + _browser_tools()
    enriched = f"(Customer ID: {actor_id})\n\n{user_input}"

    with MCPClient(lambda: streamable_http_client(url=GATEWAY_URL)) as client:
        gateway_tools = client.list_tools_sync()
        logger.info(f"Loaded {len(gateway_tools)} gateway tools")
        tools = base_tools + gateway_tools

        agent = Agent(
            model=_get_model(), 
            system_prompt=SYSTEM_PROMPT, 
            tools=tools, 
            hooks=[memory_hook]
        )
        
        result = agent(enriched)
        
        _log_tool_results(agent)
        logger.info(f"RAW_RESULT: {result}")
        
        try:
            return result.message["content"][0]["text"]
        except (AttributeError, KeyError, TypeError, IndexError):
            return str(result)

if __name__ == "__main__":
    app.run()