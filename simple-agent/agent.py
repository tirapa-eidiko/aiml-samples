"""
ULTRA SIMPLE OPENAI AGENT
- NO unicode characters
- NO fancy emojis
- Pure Python that works on Windows
- Logging and auditing enabled
"""

import os
import json
import logging
from datetime import datetime
from typing import Annotated, TypedDict
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.graph import StateGraph, START, END

print("=" * 80)
print("STARTING SIMPLE AGENT")
print("=" * 80)


print("\nStep 1: Loading API key...")
api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    print("ERROR: OPENAI_API_KEY not set!")
    print("Set it with: export OPENAI_API_KEY=sk-proj-your-key")
    print("Or create .env file with: OPENAI_API_KEY=sk-proj-your-key")
    exit(1)

print("OK: API key loaded")


print("\nStep 2: Setting up logging...")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('agent_audit.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)


audit_trail = []

def log_event(event_type, details):
    """Log an event"""
    entry = {
        "timestamp": datetime.now().isoformat(),
        "event_type": event_type,
        "details": details
    }
    audit_trail.append(entry)
    logger.info(f"[{event_type}] {json.dumps(details)}")

log_event("STARTUP", {"model": "gpt-3.5-turbo", "tools": ["calculator", "get_weather"]})
print("OK: Logging configured")


print("\nStep 3: Defining tools...")

@tool
def calculator(operation: str, a: float, b: float) -> str:
    """Math calculator: add, subtract, multiply, divide"""
    
    log_event("TOOL_CALL", {"tool": "calculator", "operation": operation, "a": a, "b": b})
    
    if operation == "add":
        result = a + b
    elif operation == "subtract":
        result = a - b
    elif operation == "multiply":
        result = a * b
    elif operation == "divide":
        if b == 0:
            result = "Error: division by zero"
        else:
            result = a / b
    else:
        result = "Error: invalid operation"
    
    log_event("TOOL_RESULT", {"tool": "calculator", "result": result})
    return f"{a} {operation} {b} = {result}"

@tool
def get_weather(city: str) -> str:
    """Get weather for a city"""
    
    log_event("TOOL_CALL", {"tool": "get_weather", "city": city})
    
    weather = {
        "hyderabad": "Hot and humid, 32C",
        "delhi": "Sunny, 28C",
        "bangalore": "Mild, 24C",
        "london": "Cloudy, 15C",
        "new york": "Sunny, 22C"
    }
    
    result = weather.get(city.lower(), f"Weather data not found for {city}")
    
    log_event("TOOL_RESULT", {"tool": "get_weather", "city": city, "weather": result})
    return result

print("OK: Tools defined")


print("\nStep 4: Creating agent...")

class AgentState(TypedDict):
    messages: Annotated[list, "Messages"]

llm = ChatOpenAI(
    #model="gpt-3.5-turbo",
    model="gpt-5.4-mini",
    api_key=api_key,
    temperature=0.7
)


tools = [calculator, get_weather]
llm_with_tools = llm.bind_tools(tools)


def agent(state):
    messages = state["messages"]
    response = llm_with_tools.invoke(messages)
    return {"messages": messages + [response]}


def tool_executor(state):
    messages = state["messages"]
    last_message = messages[-1]
    
    tool_results = []
    
    if not hasattr(last_message, "tool_calls"):
        return state
    
    for tool_call in last_message.tool_calls:
        tool_name = tool_call["name"]
        tool_input = tool_call["args"]
        
        log_event("EXECUTING_TOOL", {"tool": tool_name, "input": tool_input})
        
        if tool_name == "calculator":
            result = calculator.invoke(tool_input)
        elif tool_name == "get_weather":
            result = get_weather.invoke(tool_input)
        else:
            result = f"Unknown tool: {tool_name}"
        
        tool_results.append(
            ToolMessage(
                content=str(result),
                tool_call_id=tool_call["id"],
                name=tool_name
            )
        )
    
    return {"messages": messages + tool_results}


def should_continue(state):
    messages = state["messages"]
    last_message = messages[-1]
    
    if hasattr(last_message, "tool_calls") and last_message.tool_calls:
        return "tools"
    return "end"


workflow = StateGraph(AgentState)
workflow.add_node("agent", agent)
workflow.add_node("tools", tool_executor)
workflow.add_edge(START, "agent")
workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", "end": END})
workflow.add_edge("tools", "agent")

app = workflow.compile()

print("OK: Agent created")

# STEP 5: Run tests
print("\n" + "=" * 80)
print("TEST 1: Calculator")
print("=" * 80)

user_input_1 = "What is 25 times 4? & weather of Hyderabad"
print(f"\nUser: {user_input_1}")

log_event("USER_REQUEST", {"request": user_input_1})

result_1 = app.invoke({"messages": [HumanMessage(content=user_input_1)]})
response_1 = result_1["messages"][-1].content

print(f"Agent: {response_1}")
log_event("AGENT_RESPONSE", {"response": response_1})

# Test 2
print("\n" + "=" * 80)
print("TEST 2: Weather")
print("=" * 80)

user_input_2 = "What is the weather in Hyderabad, Delhi & london?"
print(f"\nUser: {user_input_2}")

log_event("USER_REQUEST", {"request": user_input_2})

result_2 = app.invoke({"messages": [HumanMessage(content=user_input_2)]})
response_2 = result_2["messages"][-1].content

print(f"Agent: {response_2}")
log_event("AGENT_RESPONSE", {"response": response_2})

# STEP 6: Save audit trail
print("\n" + "=" * 80)
print("SAVING AUDIT TRAIL")
print("=" * 80)

with open("audit_trail.json", "w") as f:
    json.dump(audit_trail, f, indent=2)

print("\nAudit trail saved to: audit_trail.json")
print("Agent log saved to: agent_audit.log")

print("\n" + "=" * 80)
print("DONE!")
print("=" * 80)
print("\nFiles created:")
print("  1. agent_audit.log - Detailed log file")
print("  2. audit_trail.json - Structured audit trail")
print("\nYou can view them with:")
print("  Windows: type agent_audit.log")
print("  Mac/Linux: cat agent_audit.log")