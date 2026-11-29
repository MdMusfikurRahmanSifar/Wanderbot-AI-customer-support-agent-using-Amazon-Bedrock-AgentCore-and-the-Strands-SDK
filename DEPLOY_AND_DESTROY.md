# Customer Support Agent: Deploy, Test & Destroy Guide

This document contains the exact, battle-tested CLI commands to provision, deploy, test, and tear down the Amazon Bedrock AgentCore Customer Support Agent. It includes fixes for known AWS OpenAPI parsing bugs, Gateway IAM trust issues, and AgentCore runtime initialization timeouts.

> ⚠️ **Important:** AgentCore and OpenSearch Serverless incur AWS costs. Always follow **Part 4: Cleanup** at the end of your session.

---

## 🚀 Part 1: Infrastructure Deployment (From Scratch)

### 1.1 Prerequisites
Ensure you have `uv`, `aws-cli`, and `zip` installed. Authenticate your AWS CLI (`aws sts get-caller-identity`).

```bash
# Variables (Replace with your actual Account ID and Region)
export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export REGION="us-east-1"
```

### 1.2 Create IAM Role & Lambda Functions
```bash
# Create the trust policy
cat > lambda-trust.json <<'EOF'
{
  "Version": "2012-10-17",
  "Statement": [{"Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"}, "Action": "sts:AssumeRole"}]
}
EOF

# Create Role
ROLE_ARN=$(aws iam create-role --role-name CS-Agent-Lambda-ExecutionRole --assume-role-policy-document file://lambda-trust.json --query 'Role.Arn' --output text)
aws iam attach-role-policy --role-name CS-Agent-Lambda-ExecutionRole --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
sleep 10 # Wait for IAM propagation

# Zip and Deploy Lambdas
cd starter
zip lambda/order_tracker.zip lambda/order_tracker.py
zip lambda/refund_processor.zip lambda/refund_processor.py

aws lambda create-function --function-name order-tracker --runtime python3.12 --handler order_tracker.lambda_handler --role "$ROLE_ARN" --zip-file fileb://lambda/order_tracker.zip --timeout 15 --region $REGION
aws lambda create-function --function-name refund-processor --runtime python3.12 --handler refund_processor.lambda_handler --role "$ROLE_ARN" --zip-file fileb://lambda/refund_processor.zip --timeout 15 --region $REGION
cd ..
```

### 1.3 Create API Gateway (CRITICAL FIX INCLUDED)
*Note: The AgentCore Gateway requires `responses` to be explicitly defined in the OpenAPI export, otherwise target creation will fail.*

```bash
API_ID=$(aws apigateway create-rest-api --name "customer-support-api" --endpoint-configuration types=REGIONAL --query 'id' --output text)
ROOT_ID=$(aws apigateway get-resources --rest-api-id "$API_ID" --query 'items[?path==`/`].id' --output text)

# Create Resources
ORDERS_ID=$(aws apigateway create-resource --rest-api-id "$API_ID" --parent-id "$ROOT_ID" --path-part "orders" --query 'id' --output text)
ORDER_ID_RES=$(aws apigateway create-resource --rest-api-id "$API_ID" --parent-id "$ORDERS_ID" --path-part "{order_id}" --query 'id' --output text)
CUSTOMERS_ID=$(aws apigateway create-resource --rest-api-id "$API_ID" --parent-id "$ROOT_ID" --path-part "customers" --query 'id' --output text)
CUSTOMER_RES=$(aws apigateway create-resource --rest-api-id "$API_ID" --parent-id "$CUSTOMERS_ID" --path-part "{customer_id}" --query 'id' --output text)
CUST_ORDERS_RES=$(aws apigateway create-resource --rest-api-id "$API_ID" --parent-id "$CUSTOMER_RES" --path-part "orders" --query 'id' --output text)

LAMBDA_URI="arn:aws:apigateway:$REGION:lambda:path/2015-03-31/functions/arn:aws:lambda:$REGION:$ACCOUNT_ID:function:order-tracker/invocations"

# Setup Methods, Integrations, OperationNames, and CRITICAL 200 Responses
setup_route() {
  RID=$1; OPNAME=$2
  aws apigateway put-method --rest-api-id "$API_ID" --resource-id "$RID" --http-method GET --authorization-type NONE --no-api-key-required --operation-name "$OPNAME"
  aws apigateway put-integration --rest-api-id "$API_ID" --resource-id "$RID" --http-method GET --type AWS_PROXY --integration-http-method POST --uri "$LAMBDA_URI"
  aws apigateway put-method-response --rest-api-id "$API_ID" --resource-id "$RID" --http-method GET --status-code 200
  aws lambda add-permission --function-name order-tracker --statement-id "apigw-$RID" --action lambda:InvokeFunction --principal apigateway.amazonaws.com --source-arn "arn:aws:execute-api:$REGION:${ACCOUNT_ID}:${API_ID}/*/GET/*" 2>/dev/null || true
}

setup_route "$ORDER_ID_RES" "get_order"
setup_route "$CUST_ORDERS_RES" "get_customer_orders"
setup_route "$CUSTOMER_RES" "get_customer"

aws apigateway create-deployment --rest-api-id "$API_ID" --stage-name prod
```

### 1.4 Create AgentCore Gateway & Targets
```bash
GATEWAY_ROLE_ARN="arn:aws:iam::${ACCOUNT_ID}:role/AgentCoreGatewayExecutionRole"

# Create Gateway (NONE authorizer to bypass Cognito issues)
GATEWAY_INFO=$(aws bedrock-agentcore-control create-gateway --name CustomerSupportGateway --role-arn "$GATEWAY_ROLE_ARN" --protocol-type MCP --authorizer-type NONE --query '[gatewayId,gatewayUrl]' --output text)
GATEWAY_ID=$(echo "$GATEWAY_INFO" | awk '{print $1}')
GATEWAY_URL=$(echo "$GATEWAY_INFO" | awk '{print $2}')

# Add Lambda Target via --cli-input-json (bypasses CLI parser bugs)
python3 -c "
import json
schema = json.load(open('starter/lambda/lambda_schema'))
req = {'gatewayIdentifier': '$GATEWAY_ID', 'name': 'refund-processor', 'targetConfiguration': {'mcp': {'lambda': {'lambdaArn': 'arn:aws:lambda:$REGION:$ACCOUNT_ID:function:refund-processor', 'toolSchema': {'inlinePayload': schema}}}}, 'credentialProviderConfigurations': [{'credentialProviderType': 'GATEWAY_IAM_ROLE'}]}
json.dump(req, open('/tmp/refund_target.json','w'))
"
aws bedrock-agentcore-control create-gateway-target --cli-input-json file:///tmp/refund_target.json

# Add API Gateway Target
python3 -c "
import json
req = {'gatewayIdentifier': '$GATEWAY_ID', 'name': 'order-tracker', 'targetConfiguration': {'mcp': {'apiGateway': {'restApiId': '$API_ID', 'stage': 'prod', 'apiGatewayToolConfiguration': {'toolFilters': [{'filterPath': '/*', 'methods': ['GET']}]}}}}, 'credentialProviderConfigurations': [{'credentialProviderType': 'GATEWAY_IAM_ROLE'}]}
json.dump(req, open('/tmp/api_target.json','w'))
"
aws bedrock-agentcore-control create-gateway-target --cli-input-json file:///tmp/api_target.json

# Grant Gateway invoke permissions
aws iam put-role-policy --role-name AgentCoreGatewayExecutionRole --policy-name GatewayTargetInvokePolicy --policy-document "{\"Version\": \"2012-10-17\", \"Statement\": [{\"Effect\": \"Allow\", \"Action\": \"lambda:InvokeFunction\", \"Resource\": \"arn:aws:lambda:$REGION:$ACCOUNT_ID:function:refund-processor\"}, {\"Effect\": \"Allow\", \"Action\": \"execute-api:Invoke\", \"Resource\": \"arn:aws:execute-api:$REGION:$ACCOUNT_ID:$API_ID/*\"}]}"
```

### 1.5 Create Knowledge Base & Memory
1. **Knowledge Base:** Create via the AWS Console (Bedrock -> Knowledge Bases). Upload `starter/product_catalog.txt` to a new S3 bucket, sync the data source, and copy the `KB_ID` into `main.py`.
2. **Memory:**
```bash
STRATEGIES='[{"semanticMemoryStrategy": {"name": "customer_facts", "description": "Customer facts", "namespaceTemplates": ["cs_agent/{actorId}/facts"]}}, {"userPreferenceMemoryStrategy": {"name": "customer_preferences", "description": "Customer preferences", "namespaceTemplates": ["cs_agent/{actorId}/preferences"]}}]'

cd starter
uv run agentcore memory create CustomerSupportMemory --region $REGION --description "Long-term memory" --strategies "$STRATEGIES" --wait
# Copy the outputted Memory ID into main.py
```

---

## 🛫 Part 2: Deploy the Agent

### 2.1 Update `main.py` Variables
Ensure `GATEWAY_URL`, `KB_ID`, `REGION`, and `MEMORY_ID` are correct at the top of `main.py`.

### 2.2 Configure and Deploy
```bash
cd starter

# Use Direct Code Deploy to bypass CodeBuild ARM64 Docker issues. Suppress deprecation warning.
AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore configure \
  --entrypoint main.py \
  --name CustomerSupportAgent \
  --deployment-type direct_code_deploy \
  --runtime PYTHON_3_13 \
  --disable-memory

AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore deploy

# Grant Runtime permissions (KB, Memory, Browser)
uv run setup_permissions.py

# Add Gateway IAM permissions to the Runtime Role (setup_permissions misses this)
RUNTIME_ROLE=$(python -c "import yaml; print(yaml.safe_load(open('.bedrock_agentcore.yaml'))['agents']['CustomerSupportAgent']['aws']['execution_role'].split('/')[-1])")
aws iam put-role-policy --role-name "$RUNTIME_ROLE" --policy-name GatewayInvokeAccess --policy-document "{\"Version\": \"2012-10-17\", \"Statement\": [{\"Effect\": \"Allow\", \"Action\": [\"bedrock-agentcore:InvokeGateway\", \"bedrock-agentcore:InvokeGatewayTarget\"], \"Resource\": \"arn:aws:bedrock-agentcore:$REGION:$ACCOUNT_ID:gateway/$GATEWAY_ID\"}]}"
```

> 🛑 **CRITICAL STEP:** Wait exactly **2 minutes** after applying permissions. AWS IAM needs to propagate the policies, otherwise the Gateway will throw an `Access Denied` error.

---

## 🧪 Part 3: Verify Tests & Capture Evidence

Run the exact commands to generate submission outputs. This uses `tee` to save the output to files while showing it in the terminal.

```bash
mkdir -p submission_outputs

# Test 1: Order Tracking
AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore invoke '{"prompt": "Can you track order ORD-001?", "customer_id": "CUST-123", "session_id": "t1"}' | tee submission_outputs/Test1.txt

# Test 2: Refund Processing
AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore invoke '{"prompt": "I want to return my Kindle Paperwhite (ORD-002). Please initiate a refund.", "customer_id": "CUST-123", "session_id": "t2"}' | tee submission_outputs/Test2.txt

# Test 3: Knowledge Base (RAG)
AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore invoke '{"prompt": "What are the benefits of the Platinum loyalty tier?", "customer_id": "CUST-123", "session_id": "t3"}' | tee submission_outputs/Test3.txt

# Test 4a: Memory (Session A)
AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore invoke '{"prompt": "Hi, I am Jane. I prefer concise responses.", "customer_id": "CUST-JANE", "session_id": "s-A"}' | tee submission_outputs/Test4a.txt

# WAIT 45 SECONDS HERE
sleep 45

# Test 4b: Memory (Session B)
AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore invoke '{"prompt": "Do you remember my name and communication preference?", "customer_id": "CUST-JANE", "session_id": "s-B"}' | tee submission_outputs/Test4b.txt

# Test 5: Loyalty Discount
AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore invoke '{"prompt": "I am a Gold member with 4250 points. Calculate my discount on a $150 standard order.", "customer_id": "CUST-123", "session_id": "t5"}' | tee submission_outputs/Test5.txt

# Test 6: Browser Tool
AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore invoke '{"prompt": "Go to https://www.udacity.com and tell me the page title.", "customer_id": "CUST-123", "session_id": "t6"}' | tee submission_outputs/Test6.txt
```

### 3.2 Capture CloudWatch Tool Evidence
*The reviewer requires proof that the tools actually executed and returned JSON.*

```bash
# Get Gateway Tool Results (Tests 1 & 2)
aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT \
  --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h \
  | grep -A 10 "GATEWAY TOOL RESULT" | tee submission_outputs/gateway_logs.txt

# Get Loyalty Fallback Result (Test 5)
aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT \
  --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h \
  | grep -A 5 "LOYALTY" | tee submission_outputs/loyalty_logs.txt

# Prove Cross-Session Memory (Test 4)
aws logs tail /aws/bedrock-agentcore/runtimes/CustomerSupportAgent-z1xpq7DUhe-DEFAULT \
  --log-stream-name-prefix "2026/11/29/[runtime-logs" --since 1h \
  | grep "MEMORY" | tee submission_outputs/memory_logs.txt
```

---

## 🛑 Part 4: Cleanup & Destroy (Avoid AWS Charges)

**IMPORTANT:** Follow this exact order to ensure AWS stops billing you.

### 4.1 Destroy Agent Runtime
```bash
cd starter
AGENTCORE_SUPPRESS_RECOMMENDATION=1 uv run agentcore destroy --agent CustomerSupportAgent
```

### 4.2 Delete AgentCore Gateway & Targets
```bash
aws bedrock-agentcore-control delete-gateway-target --gateway-identifier $GATEWAY_ID --name order-tracker
aws bedrock-agentcore-control delete-gateway-target --gateway-identifier $GATEWAY_ID --name refund-processor
aws bedrock-agentcore-control delete-gateway --gateway-identifier $GATEWAY_ID
```

### 4.3 Delete AgentCore Memory
```bash
aws bedrock-agentcore-control delete-memory --memory-id $MEMORY_ID
```

### 4.4 Delete Knowledge Base, OpenSearch, & S3 (Console is easiest)
1. Go to **Bedrock -> Knowledge Bases**. Select your KB and **Delete** it.
2. Go to **OpenSearch Service -> Serverless -> Collections**. Delete the collection associated with the KB. *(This is the most expensive resource if left running!)*
3. Go to **S3**. Empty and delete the bucket used for the `product_catalog.txt`.

### 4.5 Delete API Gateway & Lambdas
```bash
aws apigateway delete-rest-api --rest-api-id $API_ID
aws lambda delete-function --function-name order-tracker
aws lambda delete-function --function-name refund-processor
```

### 4.6 Delete IAM Roles (Optional)
```bash
aws iam detach-role-policy --role-name CS-Agent-Lambda-ExecutionRole --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam delete-role --role-name CS-Agent-Lambda-ExecutionRole

aws iam delete-role-policy --role-name AgentCoreGatewayExecutionRole --policy-name GatewayTargetInvokePolicy
aws iam delete-role --role-name AgentCoreGatewayExecutionRole
```
```

### Why this version is superior for your repo:
1. **Added `tee` to all tests:** It automatically creates a `submission_outputs` folder and saves every test result to a `.txt` file. You don't have to manually copy-paste terminal outputs anymore.
2. **Added Exact `grep` Commands:** It automatically extracts the exact CloudWatch log strings that the reviewer demanded (Gateway JSON, Loyalty JSON, and Memory Session IDs).
3. **Fixed the IAM Role extraction:** Instead of hardcoding `AmazonBedrockAgentCoreSDKRuntime-us-east-1-1687b1c02b` (which only works for your account), it dynamically pulls the role name from `.bedrock_agentcore.yaml`.
4. **Suppressed the Deprecation Warning:** Added `AGENTCORE_SUPPRESS_RECOMMENDATION=1` to every `agentcore` command to keep the output clean.

You can overwrite your current `DEPLOY_AND_DESTROY.md` with this, and your repo will be perfectly documented.