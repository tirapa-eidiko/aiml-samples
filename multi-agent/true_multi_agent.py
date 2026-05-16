"""
TRUE MULTI-AGENT ARCHITECTURE
Each agent has its OWN StateGraph + OWN LLM + OWN Tools
Master Orchestrator coordinates independent agents
Supports parallel and sequential execution
"""

import os
import json
import logging
from datetime import datetime
from typing import Annotated, TypedDict
from concurrent.futures import ThreadPoolExecutor
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END

print("=" * 80)
print("TRUE MULTI-AGENT SYSTEM (Separate StateGraphs + Master Orchestrator)")
print("=" * 80)


print("\nStep 1: Loading API key...")
api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    print("ERROR: OPENAI_API_KEY not set!")
    exit(1)

print("OK: API key loaded")


print("\nStep 2: Setting up logging...")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('true_multi_agent.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

audit_trail = []

def log_event(event_type, details):
    """Log an event with audit trail"""
    entry = {
        "timestamp": datetime.now().isoformat(),
        "event_type": event_type,
        "details": details
    }
    audit_trail.append(entry)
    logger.info(f"[{event_type}] {json.dumps(details)}")

log_event("SYSTEM_STARTUP", {
    "system": "TRUE Multi-Agent (Separate StateGraphs)",
    "agents": ["VALIDATOR", "PROCESSOR", "NOTIFIER"],
    "architecture": "Independent agents + Master Orchestrator",
    "execution_mode": "Can be parallel or sequential"
})
print("OK: Logging configured")

# ============================================================================
# AGENT 1: VALIDATOR AGENT (Its own StateGraph)
# ============================================================================

print("\n" + "=" * 80)
print("AGENT 1: VALIDATOR (Own StateGraph + LLM + Tools)")
print("=" * 80)

# VALIDATOR Tools
@tool
def validator_check_amount(amount: float) -> str:
    """Validator's tool: Check if amount is valid"""
    log_event("VALIDATOR_TOOL_CALL", {"tool": "validator_check_amount", "amount": amount})
    
    if amount <= 0:
        result = {"valid": False, "error": "Amount must be positive"}
    else:
        result = {"valid": True, "error": None}
    
    log_event("VALIDATOR_TOOL_RESULT", {"tool": "validator_check_amount", "result": result})
    return json.dumps(result)

@tool
def validator_check_accounts(from_account: str, to_account: str) -> str:
    """Validator's tool: Check if accounts are valid"""
    log_event("VALIDATOR_TOOL_CALL", {
        "tool": "validator_check_accounts",
        "from_account": from_account,
        "to_account": to_account
    })
    
    errors = []
    if from_account == to_account:
        errors.append("Accounts must be different")
    
    # Check if accounts exist (mock)
    valid_accounts = ["ACC001", "ACC002", "ACC003"]
    if from_account not in valid_accounts:
        errors.append(f"From account {from_account} not found")
    if to_account not in valid_accounts:
        errors.append(f"To account {to_account} not found")
    
    result = {"valid": len(errors) == 0, "errors": errors}
    
    log_event("VALIDATOR_TOOL_RESULT", {"tool": "validator_check_accounts", "result": result})
    return json.dumps(result)

# VALIDATOR StateGraph
class ValidatorState(TypedDict):
    amount: float
    from_account: str
    to_account: str
    validator_result: dict
    tx_id: str

validator_llm = ChatOpenAI(model="gpt-3.5-turbo", api_key=api_key, temperature=0.5)
validator_llm_with_tools = validator_llm.bind_tools([validator_check_amount, validator_check_accounts])

validator_system_prompt = """You are the VALIDATOR Agent.
Your ONLY job is strict payment validation:
1. Use validator_check_amount to check amount
2. Use validator_check_accounts to check accounts
3. Return validation result

Be STRICT - any error = reject payment."""

def validator_agent_node(state: ValidatorState):
    """Validator LLM makes decision"""
    log_event("VALIDATOR_AGENT_START", {
        "agent": "VALIDATOR",
        "amount": state["amount"],
        "from_account": state["from_account"],
        "to_account": state["to_account"]
    })
    
    messages = [
        SystemMessage(content=validator_system_prompt),
        HumanMessage(
            content=f"Validate: {state['amount']} from {state['from_account']} to {state['to_account']}"
        )
    ]
    
    response = validator_llm_with_tools.invoke(messages)
    
    # Execute tools if LLM decided
    validation_results = {}
    
    if hasattr(response, "tool_calls") and response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] == "validator_check_amount":
                result = validator_check_amount.invoke(tool_call["args"])
                validation_results["amount_check"] = json.loads(result)
            elif tool_call["name"] == "validator_check_accounts":
                result = validator_check_accounts.invoke(tool_call["args"])
                validation_results["account_check"] = json.loads(result)
    
    # Determine overall validity
    is_valid = all(r.get("valid", False) for r in validation_results.values())
    
    if is_valid:
        tx_id = f"TX{int(datetime.now().timestamp()*1000)}"
    else:
        tx_id = None
    
    state["validator_result"] = {
        "valid": is_valid,
        "checks": validation_results,
        "tx_id": tx_id
    }
    state["tx_id"] = tx_id
    
    log_event("VALIDATOR_AGENT_RESULT", {
        "agent": "VALIDATOR",
        "result": state["validator_result"]
    })
    
    return state

# Build Validator StateGraph
validator_workflow = StateGraph(ValidatorState)
validator_workflow.add_node("validator", validator_agent_node)
validator_workflow.add_edge(START, "validator")
validator_workflow.add_edge("validator", END)
validator_app = validator_workflow.compile()

print("OK: Validator Agent StateGraph created")
print("   - Own StateGraph")
print("   - Own LLM (temperature=0.5)")
print("   - Own tools (check_amount, check_accounts)")

# ============================================================================
# AGENT 2: PROCESSOR AGENT (Its own StateGraph)
# ============================================================================

print("\n" + "=" * 80)
print("AGENT 2: PROCESSOR (Own StateGraph + LLM + Tools)")
print("=" * 80)

# PROCESSOR Tools
@tool
def processor_execute_payment(tx_id: str, amount: float) -> str:
    """Processor's tool: Execute payment"""
    log_event("PROCESSOR_TOOL_CALL", {
        "tool": "processor_execute_payment",
        "tx_id": tx_id,
        "amount": amount
    })
    
    result = {
        "status": "PROCESSED",
        "tx_id": tx_id,
        "amount": amount,
        "processed_at": datetime.now().isoformat(),
        "queue": "PAYMENT_QUEUE_001"
    }
    
    log_event("PROCESSOR_TOOL_RESULT", {"tool": "processor_execute_payment", "result": result})
    return json.dumps(result)

@tool
def processor_record_transaction(tx_id: str, amount: float, from_account: str, to_account: str) -> str:
    """Processor's tool: Record transaction in ledger"""
    log_event("PROCESSOR_TOOL_CALL", {
        "tool": "processor_record_transaction",
        "tx_id": tx_id
    })
    
    result = {
        "status": "RECORDED",
        "tx_id": tx_id,
        "recorded_at": datetime.now().isoformat(),
        "ledger_entry": f"{tx_id}:{amount}:{from_account}→{to_account}"
    }
    
    log_event("PROCESSOR_TOOL_RESULT", {"tool": "processor_record_transaction", "result": result})
    return json.dumps(result)

# PROCESSOR StateGraph
class ProcessorState(TypedDict):
    amount: float
    from_account: str
    to_account: str
    tx_id: str
    processor_result: dict

processor_llm = ChatOpenAI(model="gpt-3.5-turbo", api_key=api_key, temperature=0.3)
processor_llm_with_tools = processor_llm.bind_tools([processor_execute_payment, processor_record_transaction])

processor_system_prompt = """You are the PROCESSOR Agent.
Your ONLY job is payment processing:
1. Use processor_execute_payment to process
2. Use processor_record_transaction to record
3. Return processing result

Be careful and precise."""

def processor_agent_node(state: ProcessorState):
    """Processor LLM makes decision"""
    log_event("PROCESSOR_AGENT_START", {
        "agent": "PROCESSOR",
        "tx_id": state["tx_id"],
        "amount": state["amount"]
    })
    
    messages = [
        SystemMessage(content=processor_system_prompt),
        HumanMessage(content=f"Process payment: TX {state['tx_id']}, Amount: {state['amount']}")
    ]
    
    response = processor_llm_with_tools.invoke(messages)
    
    # Execute tools if LLM decided
    processing_results = {}
    
    if hasattr(response, "tool_calls") and response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] == "processor_execute_payment":
                result = processor_execute_payment.invoke(tool_call["args"])
                processing_results["execution"] = json.loads(result)
            elif tool_call["name"] == "processor_record_transaction":
                result = processor_record_transaction.invoke(tool_call["args"])
                processing_results["recording"] = json.loads(result)
    
    state["processor_result"] = {
        "status": "SUCCESS",
        "results": processing_results,
        "tx_id": state["tx_id"]
    }
    
    log_event("PROCESSOR_AGENT_RESULT", {
        "agent": "PROCESSOR",
        "result": state["processor_result"]
    })
    
    return state

# Build Processor StateGraph
processor_workflow = StateGraph(ProcessorState)
processor_workflow.add_node("processor", processor_agent_node)
processor_workflow.add_edge(START, "processor")
processor_workflow.add_edge("processor", END)
processor_app = processor_workflow.compile()

print("OK: Processor Agent StateGraph created")
print("   - Own StateGraph")
print("   - Own LLM (temperature=0.3 - critical)")
print("   - Own tools (execute_payment, record_transaction)")

# ============================================================================
# AGENT 3: NOTIFIER AGENT (Its own StateGraph)
# ============================================================================

print("\n" + "=" * 80)
print("AGENT 3: NOTIFIER (Own StateGraph + LLM + Tools)")
print("=" * 80)

# NOTIFIER Tools
@tool
def notifier_send_email(tx_id: str, recipient: str, message: str) -> str:
    """Notifier's tool: Send email"""
    log_event("NOTIFIER_TOOL_CALL", {
        "tool": "notifier_send_email",
        "tx_id": tx_id,
        "recipient": recipient
    })
    
    result = {
        "status": "SENT",
        "channel": "EMAIL",
        "tx_id": tx_id,
        "recipient": recipient,
        "sent_at": datetime.now().isoformat()
    }
    
    log_event("NOTIFIER_TOOL_RESULT", {"tool": "notifier_send_email", "result": result})
    return json.dumps(result)

@tool
def notifier_send_sms(tx_id: str, phone: str, message: str) -> str:
    """Notifier's tool: Send SMS"""
    log_event("NOTIFIER_TOOL_CALL", {
        "tool": "notifier_send_sms",
        "tx_id": tx_id,
        "phone": phone
    })
    
    result = {
        "status": "SENT",
        "channel": "SMS",
        "tx_id": tx_id,
        "phone": phone,
        "sent_at": datetime.now().isoformat()
    }
    
    log_event("NOTIFIER_TOOL_RESULT", {"tool": "notifier_send_sms", "result": result})
    return json.dumps(result)

# NOTIFIER StateGraph
class NotifierState(TypedDict):
    amount: float
    tx_id: str
    notifier_result: dict

notifier_llm = ChatOpenAI(model="gpt-3.5-turbo", api_key=api_key, temperature=0.8)
notifier_llm_with_tools = notifier_llm.bind_tools([notifier_send_email, notifier_send_sms])

notifier_system_prompt = """You are the NOTIFIER Agent.
Your ONLY job is friendly notifications:
1. Use notifier_send_email to email
2. Use notifier_send_sms to text
3. Return notification result

Keep messages friendly and clear."""

def notifier_agent_node(state: NotifierState):
    """Notifier LLM makes decision"""
    log_event("NOTIFIER_AGENT_START", {
        "agent": "NOTIFIER",
        "tx_id": state["tx_id"],
        "amount": state["amount"]
    })
    
    messages = [
        SystemMessage(content=notifier_system_prompt),
        HumanMessage(
            content=f"Send friendly notification: Payment {state['tx_id']} of {state['amount']} successful"
        )
    ]
    
    response = notifier_llm_with_tools.invoke(messages)
    
    # Execute tools if LLM decided
    notification_results = {}
    
    if hasattr(response, "tool_calls") and response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] == "notifier_send_email":
                result = notifier_send_email.invoke(tool_call["args"])
                notification_results["email"] = json.loads(result)
            elif tool_call["name"] == "notifier_send_sms":
                result = notifier_send_sms.invoke(tool_call["args"])
                notification_results["sms"] = json.loads(result)
    
    state["notifier_result"] = {
        "status": "NOTIFIED",
        "results": notification_results,
        "tx_id": state["tx_id"]
    }
    
    log_event("NOTIFIER_AGENT_RESULT", {
        "agent": "NOTIFIER",
        "result": state["notifier_result"]
    })
    
    return state

# Build Notifier StateGraph
notifier_workflow = StateGraph(NotifierState)
notifier_workflow.add_node("notifier", notifier_agent_node)
notifier_workflow.add_edge(START, "notifier")
notifier_workflow.add_edge("notifier", END)
notifier_app = notifier_workflow.compile()

print("OK: Notifier Agent StateGraph created")
print("   - Own StateGraph")
print("   - Own LLM (temperature=0.8 - friendly)")
print("   - Own tools (send_email, send_sms)")

# ============================================================================
# MASTER ORCHESTRATOR (Coordinates all agents)
# ============================================================================

print("\n" + "=" * 80)
print("MASTER ORCHESTRATOR (Runs all agents + Aggregates results)")
print("=" * 80)

class MasterState(TypedDict):
    user_request: str
    amount: float
    from_account: str
    to_account: str
    validator_output: dict
    processor_output: dict
    notifier_output: dict
    final_response: str

def run_agents_parallel(state: MasterState):
    """Run agents in PARALLEL (fastest)"""
    
    log_event("ORCHESTRATOR_MODE", {
        "mode": "PARALLEL",
        "agents": ["VALIDATOR", "PROCESSOR", "NOTIFIER"]
    })
    
    print("\n[ORCHESTRATOR] Running agents in PARALLEL...")
    
    # Prepare inputs for each agent
    validator_input = {
        "amount": state["amount"],
        "from_account": state["from_account"],
        "to_account": state["to_account"],
        "validator_result": {},
        "tx_id": None
    }
    
    # Run validator first (others depend on it)
    log_event("ORCHESTRATOR_RUNNING", {"agent": "VALIDATOR"})
    validator_result = validator_app.invoke(validator_input)
    state["validator_output"] = validator_result["validator_result"]
    tx_id = validator_result.get("tx_id")
    
    # If validation passed, run processor and notifier in parallel
    if state["validator_output"].get("valid"):
        processor_input = {
            "amount": state["amount"],
            "from_account": state["from_account"],
            "to_account": state["to_account"],
            "tx_id": tx_id,
            "processor_result": {}
        }
        
        notifier_input = {
            "amount": state["amount"],
            "tx_id": tx_id,
            "notifier_result": {}
        }
        
        # Run in parallel using ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=2) as executor:
            log_event("ORCHESTRATOR_RUNNING", {"agents": ["PROCESSOR", "NOTIFIER"], "parallel": True})
            
            processor_future = executor.submit(processor_app.invoke, processor_input)
            notifier_future = executor.submit(notifier_app.invoke, notifier_input)
            
            processor_result = processor_future.result()
            notifier_result = notifier_future.result()
        
        state["processor_output"] = processor_result["processor_result"]
        state["notifier_output"] = notifier_result["notifier_result"]
    else:
        state["processor_output"] = {"status": "SKIPPED", "reason": "Validation failed"}
        state["notifier_output"] = {"status": "SKIPPED", "reason": "Validation failed"}
    
    return state

def run_agents_sequential(state: MasterState):
    """Run agents SEQUENTIALLY (safer)"""
    
    log_event("ORCHESTRATOR_MODE", {
        "mode": "SEQUENTIAL",
        "agents": ["VALIDATOR", "PROCESSOR", "NOTIFIER"]
    })
    
    print("\n[ORCHESTRATOR] Running agents SEQUENTIALLY...")
    
    # Step 1: VALIDATOR
    validator_input = {
        "amount": state["amount"],
        "from_account": state["from_account"],
        "to_account": state["to_account"],
        "validator_result": {},
        "tx_id": None
    }
    
    log_event("ORCHESTRATOR_RUNNING", {"agent": "VALIDATOR", "step": 1})
    validator_result = validator_app.invoke(validator_input)
    state["validator_output"] = validator_result["validator_result"]
    tx_id = validator_result.get("tx_id")
    
    # Step 2: PROCESSOR (only if validation passed)
    if state["validator_output"].get("valid"):
        processor_input = {
            "amount": state["amount"],
            "from_account": state["from_account"],
            "to_account": state["to_account"],
            "tx_id": tx_id,
            "processor_result": {}
        }
        
        log_event("ORCHESTRATOR_RUNNING", {"agent": "PROCESSOR", "step": 2})
        processor_result = processor_app.invoke(processor_input)
        state["processor_output"] = processor_result["processor_result"]
        
        # Step 3: NOTIFIER (only if processing succeeded)
        if state["processor_output"].get("status") == "SUCCESS":
            notifier_input = {
                "amount": state["amount"],
                "tx_id": tx_id,
                "notifier_result": {}
            }
            
            log_event("ORCHESTRATOR_RUNNING", {"agent": "NOTIFIER", "step": 3})
            notifier_result = notifier_app.invoke(notifier_input)
            state["notifier_output"] = notifier_result["notifier_result"]
        else:
            state["notifier_output"] = {"status": "SKIPPED", "reason": "Processing failed"}
    else:
        state["processor_output"] = {"status": "SKIPPED", "reason": "Validation failed"}
        state["notifier_output"] = {"status": "SKIPPED", "reason": "Validation failed"}
    
    return state

def aggregator_node(state: MasterState):
    """Aggregate all agent results"""
    
    log_event("ORCHESTRATOR_AGGREGATING", {"stage": "Combining results from all agents"})
    
    response = f"""
TRUE MULTI-AGENT SYSTEM RESULT:

Architecture:
  - VALIDATOR: Independent StateGraph + own LLM + own tools
  - PROCESSOR: Independent StateGraph + own LLM + own tools
  - NOTIFIER: Independent StateGraph + own LLM + own tools
  - Master Orchestrator: Coordinates all three

Execution Flow:
  VALIDATOR Result: {json.dumps(state['validator_output'], indent=2)}
  
  PROCESSOR Result: {json.dumps(state['processor_output'], indent=2)}
  
  NOTIFIER Result: {json.dumps(state['notifier_output'], indent=2)}

Final Status:
  Validation: {'PASSED' if state['validator_output'].get('valid') else 'FAILED'}
  Processing: {state['processor_output'].get('status', 'UNKNOWN')}
  Notification: {state['notifier_output'].get('status', 'UNKNOWN')}
    """
    
    state["final_response"] = response.strip()
    
    log_event("ORCHESTRATOR_COMPLETE", {
        "status": "All agents completed",
        "final_response": state["final_response"]
    })
    
    return state

# Build Master StateGraph
print("OK: Building Master Orchestrator StateGraph...")

master_workflow = StateGraph(MasterState)

# Use SEQUENTIAL mode by default (safer)
master_workflow.add_node("orchestrator", run_agents_sequential)
master_workflow.add_node("aggregator", aggregator_node)

master_workflow.add_edge(START, "orchestrator")
master_workflow.add_edge("orchestrator", "aggregator")
master_workflow.add_edge("aggregator", END)

master_app = master_workflow.compile()

print("OK: Master Orchestrator created")
print("   - Coordinates VALIDATOR, PROCESSOR, NOTIFIER")
print("   - Each agent runs independently")
print("   - Currently in SEQUENTIAL mode")
print("   - Can switch to PARALLEL mode")

# ============================================================================
# RUN THE SYSTEM
# ============================================================================

print("\n" + "=" * 80)
print("TEST: Payment Processing (TRUE Multi-Agent Architecture)")
print("=" * 80)

user_input = "Send 1000 AED from ACC001 to ACC002"
print(f"\nUser: {user_input}")

log_event("USER_REQUEST", {"request": user_input})

result = master_app.invoke({
    "user_request": user_input,
    "amount": 1000,
    "from_account": "ACC001",
    "to_account": "ACC002",
    "validator_output": {},
    "processor_output": {},
    "notifier_output": {},
    "final_response": ""
})

print(f"\nFinal Response:\n{result['final_response']}")

# ============================================================================
# SAVE AUDIT TRAIL
# ============================================================================

print("\n" + "=" * 80)
print("SAVING AUDIT TRAIL")
print("=" * 80)

with open("true_multi_agent_separate_graphs.json", "w") as f:
    json.dump(audit_trail, f, indent=2)

print("\nAudit trail saved to: true_multi_agent_separate_graphs.json")
print("Log saved to: true_multi_agent.log")

print("\n" + "=" * 80)
print("TRUE MULTI-AGENT SYSTEM COMPLETE!")
print("=" * 80)

print("\nArchitecture Summary:")
print("  1. VALIDATOR Agent")
print("     - StateGraph: validator_app")
print("     - LLM: validator_llm (temperature=0.5)")
print("     - Tools: validator_check_amount, validator_check_accounts")
print()
print("  2. PROCESSOR Agent")
print("     - StateGraph: processor_app")
print("     - LLM: processor_llm (temperature=0.3)")
print("     - Tools: processor_execute_payment, processor_record_transaction")
print()
print("  3. NOTIFIER Agent")
print("     - StateGraph: notifier_app")
print("     - LLM: notifier_llm (temperature=0.8)")
print("     - Tools: notifier_send_email, notifier_send_sms")
print()
print("  4. MASTER ORCHESTRATOR")
print("     - StateGraph: master_app")
print("     - Runs all agents independently")
print("     - Can run sequential or parallel")
print("     - Aggregates results")

print("\nKey Differences from Previous Version:")
print("  OLD: One StateGraph with sequential nodes (looks like single-agent)")
print("  NEW: Separate StateGraphs for each agent (true multi-agent)")
print("  OLD: Agents dependent on each other")
print("  NEW: Agents independent (can run in parallel)")
print("  OLD: One LLM controlling all steps")
print("  NEW: Each agent has own LLM + tools + state")

print("\nTo switch to PARALLEL execution:")
print("  Change: master_workflow.add_node('orchestrator', run_agents_sequential)")
print("  To:     master_workflow.add_node('orchestrator', run_agents_parallel)")
