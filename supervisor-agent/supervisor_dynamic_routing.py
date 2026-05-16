"""
SUPERVISOR AGENT + SPECIALIST SUB-AGENTS
Dynamic routing based on query classification

Architecture:
  User Query
    ↓
  SUPERVISOR Agent (Classifies query)
    ├─ "This is Financial" → Route to Financial Agent
    ├─ "This is Entertainment" → Route to Entertainment Agent
    ├─ "This is Travel" → Route to Travel Agent
    └─ "This is Health" → Route to Health Agent
    
Each specialist agent has:
  - Own StateGraph
  - Own LLM
  - Own tools
  - Own state management
"""

import os
import json
import logging
from datetime import datetime
from typing import Annotated, TypedDict
from langchain_openai import ChatOpenAI
from langchain_core.tools import tool
from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, START, END

print("=" * 80)
print("SUPERVISOR + SPECIALIST AGENTS (Dynamic Routing System)")
print("=" * 80)

# STEP 1: Load API key
print("\nStep 1: Loading API key...")
api_key = os.getenv("OPENAI_API_KEY")

if not api_key:
    print("ERROR: OPENAI_API_KEY not set!")
    exit(1)

print("OK: API key loaded")

# STEP 2: Setup logging
print("\nStep 2: Setting up logging...")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('supervisor_agents.log'),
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

log_event("SYSTEM_STARTUP", {
    "system": "Supervisor + Specialist Agents",
    "supervisor": "Dynamic Router",
    "specialists": ["Financial", "Entertainment", "Travel", "Health"],
    "routing": "Query classification based routing"
})
print("OK: Logging configured")

# ============================================================================
# SUPERVISOR AGENT (Router/Classifier)
# ============================================================================

print("\n" + "=" * 80)
print("SUPERVISOR AGENT (Query Classifier & Router)")
print("=" * 80)

supervisor_llm = ChatOpenAI(model="gpt-3.5-turbo", api_key=api_key, temperature=0.7)

supervisor_system_prompt = """You are a SUPERVISOR Agent that routes user queries to specialist agents.

Your job:
1. Read the user query carefully
2. Classify it into ONE category:
   - "financial" (money transfer, balance, loans, investment, payment)
   - "entertainment" (movies, shows, music, games, ratings, recommendations)
   - "travel" (flights, hotels, trip planning, destinations, tourism)
   - "health" (fitness, nutrition, diet, exercise, health advice)
   - "unknown" (doesn't fit any category)
3. Return JSON with classification and confidence

Always return ONLY valid JSON like:
{"category": "financial", "confidence": 0.95, "reasoning": "Query about money transfer"}
"""

def supervise_and_classify(user_query: str) -> dict:
    """Supervisor classifies the query"""
    
    log_event("SUPERVISOR_START", {"query": user_query})
    
    messages = [
        SystemMessage(content=supervisor_system_prompt),
        HumanMessage(content=f"Classify this query: {user_query}")
    ]
    
    response = supervisor_llm.invoke(messages)
    
    try:
        # Parse LLM response as JSON
        response_text = response.content
        
        # Try to extract JSON
        import re
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if json_match:
            classification = json.loads(json_match.group())
        else:
            classification = {"category": "unknown", "confidence": 0.5, "reasoning": "Parse error"}
    except:
        classification = {"category": "unknown", "confidence": 0.5, "reasoning": "Parse error"}
    
    log_event("SUPERVISOR_CLASSIFICATION", {
        "query": user_query,
        "classification": classification
    })
    
    return classification

print("OK: Supervisor Agent configured")
print("   - Classifies queries into: financial, entertainment, travel, health")
print("   - Routes to appropriate specialist agent")

# ============================================================================
# AGENT 1: FINANCIAL AGENT (Money transfers, balance, payments)
# ============================================================================

print("\n" + "=" * 80)
print("AGENT 1: FINANCIAL AGENT (Money transfers, balance, payments)")
print("=" * 80)

# Financial tools
@tool
def transfer_money(from_account: str, to_account: str, amount: float, currency: str) -> str:
    """Transfer money between accounts"""
    log_event("FINANCIAL_TOOL", {
        "tool": "transfer_money",
        "from": from_account,
        "to": to_account,
        "amount": amount,
        "currency": currency
    })
    
    result = {
        "status": "SUCCESS",
        "tx_id": f"TX{int(datetime.now().timestamp()*1000)}",
        "amount": amount,
        "currency": currency,
        "timestamp": datetime.now().isoformat()
    }
    
    return json.dumps(result)

@tool
def check_balance(account: str) -> str:
    """Check account balance"""
    log_event("FINANCIAL_TOOL", {"tool": "check_balance", "account": account})
    
    # Mock data
    balances = {
        "ACC001": 50000,
        "ACC002": 30000,
        "ACC003": 75000
    }
    
    balance = balances.get(account, 0)
    result = {"account": account, "balance": balance, "currency": "USD"}
    
    return json.dumps(result)

@tool
def get_transaction_history(account: str, days: int) -> str:
    """Get transaction history"""
    log_event("FINANCIAL_TOOL", {"tool": "get_transaction_history", "account": account})
    
    result = {
        "account": account,
        "days": days,
        "transactions": [
            {"date": "2026-05-10", "type": "transfer", "amount": 1000},
            {"date": "2026-05-09", "type": "deposit", "amount": 5000},
            {"date": "2026-05-08", "type": "withdrawal", "amount": 500}
        ]
    }
    
    return json.dumps(result)

# Financial Agent StateGraph
class FinancialState(TypedDict):
    user_query: str
    agent_type: str
    financial_result: dict
    final_response: str

financial_llm = ChatOpenAI(model="gpt-3.5-turbo", api_key=api_key, temperature=0.5)
financial_llm_with_tools = financial_llm.bind_tools([transfer_money, check_balance, get_transaction_history])

financial_system_prompt = """You are the FINANCIAL Agent.
Your job is to help with money transfers, balance checks, and transaction history.

Use available tools to:
1. Transfer money between accounts
2. Check account balance
3. Get transaction history

Be precise with financial operations."""

def financial_agent_node(state: FinancialState):
    """Financial Agent processes query"""
    
    log_event("FINANCIAL_AGENT_START", {"query": state["user_query"]})
    
    messages = [
        SystemMessage(content=financial_system_prompt),
        HumanMessage(content=state["user_query"])
    ]
    
    response = financial_llm_with_tools.invoke(messages)
    
    # Execute tools if LLM decided to
    if hasattr(response, "tool_calls") and response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] == "transfer_money":
                result = transfer_money.invoke(tool_call["args"])
                state["financial_result"] = json.loads(result)
            elif tool_call["name"] == "check_balance":
                result = check_balance.invoke(tool_call["args"])
                state["financial_result"] = json.loads(result)
            elif tool_call["name"] == "get_transaction_history":
                result = get_transaction_history.invoke(tool_call["args"])
                state["financial_result"] = json.loads(result)
    
    # Generate response
    state["final_response"] = f"Financial Agent processed: {json.dumps(state['financial_result'], indent=2)}"
    
    log_event("FINANCIAL_AGENT_RESULT", {
        "result": state["financial_result"]
    })
    
    return state

financial_workflow = StateGraph(FinancialState)
financial_workflow.add_node("financial", financial_agent_node)
financial_workflow.add_edge(START, "financial")
financial_workflow.add_edge("financial", END)
financial_app = financial_workflow.compile()

print("OK: Financial Agent created")
print("   - Tools: transfer_money, check_balance, get_transaction_history")

# ============================================================================
# AGENT 2: ENTERTAINMENT AGENT (Movies, shows, ratings, recommendations)
# ============================================================================

print("\n" + "=" * 80)
print("AGENT 2: ENTERTAINMENT AGENT (Movies, shows, ratings, recommendations)")
print("=" * 80)

# Entertainment tools
@tool
def search_movies(query: str, genre: str = None) -> str:
    """Search for movies"""
    log_event("ENTERTAINMENT_TOOL", {"tool": "search_movies", "query": query, "genre": genre})
    
    # Mock movie database
    movies = {
        "inception": {"title": "Inception", "year": 2010, "rating": 8.8, "genre": "Sci-Fi"},
        "avatar": {"title": "Avatar", "year": 2009, "rating": 7.9, "genre": "Sci-Fi"},
        "titanic": {"title": "Titanic", "year": 1997, "rating": 7.8, "genre": "Drama"},
        "dunkirk": {"title": "Dunkirk", "year": 2017, "rating": 7.9, "genre": "War"},
    }
    
    results = []
    for key, movie in movies.items():
        if query.lower() in key or (genre and genre.lower() == movie["genre"].lower()):
            results.append(movie)
    
    return json.dumps({"movies": results[:5]})

@tool
def get_movie_details(movie_title: str) -> str:
    """Get detailed movie information"""
    log_event("ENTERTAINMENT_TOOL", {"tool": "get_movie_details", "movie": movie_title})
    
    details = {
        "title": movie_title,
        "year": 2020,
        "rating": 8.5,
        "genre": "Sci-Fi",
        "cast": ["Actor 1", "Actor 2"],
        "plot": "Engaging story about the movie",
        "reviews": "Highly rated by critics"
    }
    
    return json.dumps(details)

@tool
def get_recommendations(genre: str, rating_min: float = 7.0) -> str:
    """Get movie recommendations by genre"""
    log_event("ENTERTAINMENT_TOOL", {"tool": "get_recommendations", "genre": genre})
    
    recommendations = {
        "genre": genre,
        "movies": [
            {"title": "Movie 1", "rating": 8.5},
            {"title": "Movie 2", "rating": 8.2},
            {"title": "Movie 3", "rating": 7.9}
        ]
    }
    
    return json.dumps(recommendations)

# Entertainment Agent StateGraph
class EntertainmentState(TypedDict):
    user_query: str
    agent_type: str
    entertainment_result: dict
    final_response: str

entertainment_llm = ChatOpenAI(model="gpt-3.5-turbo", api_key=api_key, temperature=0.7)
entertainment_llm_with_tools = entertainment_llm.bind_tools([search_movies, get_movie_details, get_recommendations])

entertainment_system_prompt = """You are the ENTERTAINMENT Agent.
Your job is to help with movies, shows, ratings, and recommendations.

Use available tools to:
1. Search for movies
2. Get detailed movie information
3. Get recommendations based on genre

Be helpful and suggest great entertainment options."""

def entertainment_agent_node(state: EntertainmentState):
    """Entertainment Agent processes query"""
    
    log_event("ENTERTAINMENT_AGENT_START", {"query": state["user_query"]})
    
    messages = [
        SystemMessage(content=entertainment_system_prompt),
        HumanMessage(content=state["user_query"])
    ]
    
    response = entertainment_llm_with_tools.invoke(messages)
    
    # Execute tools if LLM decided to
    if hasattr(response, "tool_calls") and response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] == "search_movies":
                result = search_movies.invoke(tool_call["args"])
                state["entertainment_result"] = json.loads(result)
            elif tool_call["name"] == "get_movie_details":
                result = get_movie_details.invoke(tool_call["args"])
                state["entertainment_result"] = json.loads(result)
            elif tool_call["name"] == "get_recommendations":
                result = get_recommendations.invoke(tool_call["args"])
                state["entertainment_result"] = json.loads(result)
    
    state["final_response"] = f"Entertainment Agent processed: {json.dumps(state['entertainment_result'], indent=2)}"
    
    log_event("ENTERTAINMENT_AGENT_RESULT", {
        "result": state["entertainment_result"]
    })
    
    return state

entertainment_workflow = StateGraph(EntertainmentState)
entertainment_workflow.add_node("entertainment", entertainment_agent_node)
entertainment_workflow.add_edge(START, "entertainment")
entertainment_workflow.add_edge("entertainment", END)
entertainment_app = entertainment_workflow.compile()

print("OK: Entertainment Agent created")
print("   - Tools: search_movies, get_movie_details, get_recommendations")

# ============================================================================
# AGENT 3: TRAVEL AGENT (Flights, hotels, trip planning)
# ============================================================================

print("\n" + "=" * 80)
print("AGENT 3: TRAVEL AGENT (Flights, hotels, trip planning)")
print("=" * 80)

# Travel tools
@tool
def search_flights(departure: str, destination: str, date: str) -> str:
    """Search for flights"""
    log_event("TRAVEL_TOOL", {"tool": "search_flights", "from": departure, "to": destination})
    
    flights = {
        "flights": [
            {"airline": "Airlines A", "departure": "10:00", "arrival": "14:00", "price": 250},
            {"airline": "Airlines B", "departure": "11:30", "arrival": "15:30", "price": 280},
            {"airline": "Airlines C", "departure": "13:00", "arrival": "17:00", "price": 200}
        ]
    }
    
    return json.dumps(flights)

@tool
def search_hotels(destination: str, checkin: str, checkout: str, guests: int) -> str:
    """Search for hotels"""
    log_event("TRAVEL_TOOL", {"tool": "search_hotels", "destination": destination})
    
    hotels = {
        "hotels": [
            {"name": "Luxury Hotel", "rating": 4.8, "price_per_night": 200, "rooms": "available"},
            {"name": "Budget Hotel", "rating": 4.2, "price_per_night": 80, "rooms": "available"},
            {"name": "Mid-Range Hotel", "rating": 4.5, "price_per_night": 120, "rooms": "available"}
        ]
    }
    
    return json.dumps(hotels)

@tool
def plan_itinerary(destination: str, duration_days: int) -> str:
    """Plan travel itinerary"""
    log_event("TRAVEL_TOOL", {"tool": "plan_itinerary", "destination": destination})
    
    itinerary = {
        "destination": destination,
        "days": duration_days,
        "activities": [
            "Day 1: Arrive and settle in",
            "Day 2: Visit main attractions",
            "Day 3: Local experiences",
            f"Day {duration_days}: Depart"
        ]
    }
    
    return json.dumps(itinerary)

# Travel Agent StateGraph
class TravelState(TypedDict):
    user_query: str
    agent_type: str
    travel_result: dict
    final_response: str

travel_llm = ChatOpenAI(model="gpt-3.5-turbo", api_key=api_key, temperature=0.6)
travel_llm_with_tools = travel_llm.bind_tools([search_flights, search_hotels, plan_itinerary])

travel_system_prompt = """You are the TRAVEL Agent.
Your job is to help with flights, hotels, and trip planning.

Use available tools to:
1. Search for flights
2. Search for hotels
3. Plan travel itineraries

Be helpful in planning the perfect trip."""

def travel_agent_node(state: TravelState):
    """Travel Agent processes query"""
    
    log_event("TRAVEL_AGENT_START", {"query": state["user_query"]})
    
    messages = [
        SystemMessage(content=travel_system_prompt),
        HumanMessage(content=state["user_query"])
    ]
    
    response = travel_llm_with_tools.invoke(messages)
    
    # Execute tools if LLM decided to
    if hasattr(response, "tool_calls") and response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] == "search_flights":
                result = search_flights.invoke(tool_call["args"])
                state["travel_result"] = json.loads(result)
            elif tool_call["name"] == "search_hotels":
                result = search_hotels.invoke(tool_call["args"])
                state["travel_result"] = json.loads(result)
            elif tool_call["name"] == "plan_itinerary":
                result = plan_itinerary.invoke(tool_call["args"])
                state["travel_result"] = json.loads(result)
    
    state["final_response"] = f"Travel Agent processed: {json.dumps(state['travel_result'], indent=2)}"
    
    log_event("TRAVEL_AGENT_RESULT", {
        "result": state["travel_result"]
    })
    
    return state

travel_workflow = StateGraph(TravelState)
travel_workflow.add_node("travel", travel_agent_node)
travel_workflow.add_edge(START, "travel")
travel_workflow.add_edge("travel", END)
travel_app = travel_workflow.compile()

print("OK: Travel Agent created")
print("   - Tools: search_flights, search_hotels, plan_itinerary")

# ============================================================================
# AGENT 4: HEALTH AGENT (Fitness, nutrition, health advice)
# ============================================================================

print("\n" + "=" * 80)
print("AGENT 4: HEALTH AGENT (Fitness, nutrition, health advice)")
print("=" * 80)

# Health tools
@tool
def get_fitness_plan(goal: str, level: str) -> str:
    """Get fitness plan based on goal"""
    log_event("HEALTH_TOOL", {"tool": "get_fitness_plan", "goal": goal, "level": level})
    
    plan = {
        "goal": goal,
        "level": level,
        "weeks": 12,
        "exercises": ["Cardio", "Strength", "Flexibility"],
        "frequency": "5 days per week"
    }
    
    return json.dumps(plan)

@tool
def get_nutrition_advice(goal: str, dietary_restriction: str = None) -> str:
    """Get nutrition advice"""
    log_event("HEALTH_TOOL", {"tool": "get_nutrition_advice", "goal": goal})
    
    advice = {
        "goal": goal,
        "protein_grams": 150,
        "carbs_grams": 200,
        "fats_grams": 50,
        "meals_per_day": 3,
        "tips": ["Drink water", "Plan meals", "Track calories"]
    }
    
    return json.dumps(advice)

@tool
def get_health_tips(topic: str) -> str:
    """Get general health tips"""
    log_event("HEALTH_TOOL", {"tool": "get_health_tips", "topic": topic})
    
    tips = {
        "topic": topic,
        "tips": [
            "Maintain regular schedule",
            "Stay hydrated",
            "Get adequate sleep",
            "Exercise regularly",
            "Manage stress"
        ]
    }
    
    return json.dumps(tips)

# Health Agent StateGraph
class HealthState(TypedDict):
    user_query: str
    agent_type: str
    health_result: dict
    final_response: str

health_llm = ChatOpenAI(model="gpt-3.5-turbo", api_key=api_key, temperature=0.6)
health_llm_with_tools = health_llm.bind_tools([get_fitness_plan, get_nutrition_advice, get_health_tips])

health_system_prompt = """You are the HEALTH Agent.
Your job is to help with fitness, nutrition, and health advice.

Use available tools to:
1. Create fitness plans
2. Provide nutrition advice
3. Give health tips

Be helpful and provide science-based health guidance."""

def health_agent_node(state: HealthState):
    """Health Agent processes query"""
    
    log_event("HEALTH_AGENT_START", {"query": state["user_query"]})
    
    messages = [
        SystemMessage(content=health_system_prompt),
        HumanMessage(content=state["user_query"])
    ]
    
    response = health_llm_with_tools.invoke(messages)
    
    # Execute tools if LLM decided to
    if hasattr(response, "tool_calls") and response.tool_calls:
        for tool_call in response.tool_calls:
            if tool_call["name"] == "get_fitness_plan":
                result = get_fitness_plan.invoke(tool_call["args"])
                state["health_result"] = json.loads(result)
            elif tool_call["name"] == "get_nutrition_advice":
                result = get_nutrition_advice.invoke(tool_call["args"])
                state["health_result"] = json.loads(result)
            elif tool_call["name"] == "get_health_tips":
                result = get_health_tips.invoke(tool_call["args"])
                state["health_result"] = json.loads(result)
    
    state["final_response"] = f"Health Agent processed: {json.dumps(state['health_result'], indent=2)}"
    
    log_event("HEALTH_AGENT_RESULT", {
        "result": state["health_result"]
    })
    
    return state

health_workflow = StateGraph(HealthState)
health_workflow.add_node("health", health_agent_node)
health_workflow.add_edge(START, "health")
health_workflow.add_edge("health", END)
health_app = health_workflow.compile()

print("OK: Health Agent created")
print("   - Tools: get_fitness_plan, get_nutrition_advice, get_health_tips")

# ============================================================================
# MASTER ORCHESTRATOR (Routes to appropriate agent)
# ============================================================================

print("\n" + "=" * 80)
print("MASTER ORCHESTRATOR (Routes queries to specialists)")
print("=" * 80)

class MasterOrchestratorState(TypedDict):
    user_query: str
    supervisor_classification: dict
    selected_agent: str
    agent_result: dict
    final_response: str

def master_orchestrator(state: MasterOrchestratorState):
    """Master orchestrator - routes to specialist agents"""
    
    log_event("ORCHESTRATOR_START", {"query": state["user_query"]})
    
    # Step 1: Classify query
    classification = supervise_and_classify(state["user_query"])
    state["supervisor_classification"] = classification
    
    category = classification.get("category", "unknown").lower()
    confidence = classification.get("confidence", 0)
    
    print(f"\n[SUPERVISOR] Classification: {category} (confidence: {confidence:.2f})")
    log_event("SUPERVISOR_ROUTING", {
        "category": category,
        "confidence": confidence
    })
    
    # Step 2: Route to appropriate agent
    if category == "financial":
        print("[ORCHESTRATOR] Routing to FINANCIAL Agent...")
        log_event("ORCHESTRATOR_ROUTING", {"agent": "FINANCIAL"})
        
        result = financial_app.invoke({
            "user_query": state["user_query"],
            "agent_type": "financial",
            "financial_result": {},
            "final_response": ""
        })
        
        state["selected_agent"] = "FINANCIAL"
        state["agent_result"] = result
        state["final_response"] = result["final_response"]
    
    elif category == "entertainment":
        print("[ORCHESTRATOR] Routing to ENTERTAINMENT Agent...")
        log_event("ORCHESTRATOR_ROUTING", {"agent": "ENTERTAINMENT"})
        
        result = entertainment_app.invoke({
            "user_query": state["user_query"],
            "agent_type": "entertainment",
            "entertainment_result": {},
            "final_response": ""
        })
        
        state["selected_agent"] = "ENTERTAINMENT"
        state["agent_result"] = result
        state["final_response"] = result["final_response"]
    
    elif category == "travel":
        print("[ORCHESTRATOR] Routing to TRAVEL Agent...")
        log_event("ORCHESTRATOR_ROUTING", {"agent": "TRAVEL"})
        
        result = travel_app.invoke({
            "user_query": state["user_query"],
            "agent_type": "travel",
            "travel_result": {},
            "final_response": ""
        })
        
        state["selected_agent"] = "TRAVEL"
        state["agent_result"] = result
        state["final_response"] = result["final_response"]
    
    elif category == "health":
        print("[ORCHESTRATOR] Routing to HEALTH Agent...")
        log_event("ORCHESTRATOR_ROUTING", {"agent": "HEALTH"})
        
        result = health_app.invoke({
            "user_query": state["user_query"],
            "agent_type": "health",
            "health_result": {},
            "final_response": ""
        })
        
        state["selected_agent"] = "HEALTH"
        state["agent_result"] = result
        state["final_response"] = result["final_response"]
    
    else:
        print("[ORCHESTRATOR] Query doesn't match any category - Unknown")
        log_event("ORCHESTRATOR_UNKNOWN", {"query": state["user_query"]})
        
        state["selected_agent"] = "UNKNOWN"
        state["agent_result"] = {}
        state["final_response"] = "Sorry, I couldn't classify your query. Please try again with a more specific question."
    
    log_event("ORCHESTRATOR_ROUTED", {
        "agent": state["selected_agent"]
    })
    
    return state

print("OK: Master Orchestrator configured")
print("   - Receives user query")
print("   - Supervisor classifies query")
print("   - Routes to appropriate specialist agent")

# ============================================================================
# BUILD MASTER WORKFLOW
# ============================================================================

print("\n" + "=" * 80)
print("Building Master Workflow...")
print("=" * 80)

master_workflow = StateGraph(MasterOrchestratorState)
master_workflow.add_node("orchestrator", master_orchestrator)
master_workflow.add_edge(START, "orchestrator")
master_workflow.add_edge("orchestrator", END)

master_app = master_workflow.compile()

print("OK: Master Workflow compiled")

# ============================================================================
# TEST THE SYSTEM
# ============================================================================

print("\n" + "=" * 80)
print("TESTING SUPERVISOR + SPECIALIST AGENTS SYSTEM")
print("=" * 80)

test_queries = [
    "Transfer 1000 USD from ACC001 to ACC002",
    "What are the best sci-fi movies released this year?",
    "I want to plan a trip to Paris for 5 days",
    "Give me a fitness plan to lose weight",
    "What's 2+2?"  # Unknown category
]

for i, query in enumerate(test_queries, 1):
    print("\n" + "=" * 80)
    print(f"TEST {i}: {query}")
    print("=" * 80)
    
    log_event("TEST_START", {"test_number": i, "query": query})
    
    result = master_app.invoke({
        "user_query": query,
        "supervisor_classification": {},
        "selected_agent": "",
        "agent_result": {},
        "final_response": ""
    })
    
    print(f"\nClassification: {result['supervisor_classification']}")
    print(f"Routed to: {result['selected_agent']} Agent")
    print(f"\nResponse:\n{result['final_response']}")
    
    log_event("TEST_COMPLETE", {
        "test_number": i,
        "agent": result["selected_agent"],
        "classification": result["supervisor_classification"]
    })

# ============================================================================
# SAVE AUDIT TRAIL
# ============================================================================

print("\n" + "=" * 80)
print("SAVING AUDIT TRAIL")
print("=" * 80)

with open("supervisor_agents_audit.json", "w") as f:
    json.dump(audit_trail, f, indent=2)

print("\nAudit trail saved to: supervisor_agents_audit.json")
print("Log saved to: supervisor_agents.log")

print("\n" + "=" * 80)
print("SUPERVISOR + SPECIALIST AGENTS SYSTEM COMPLETE!")
print("=" * 80)

print("\nArchitecture Summary:")
print("\n1. SUPERVISOR Agent")
print("   - Classifies user queries")
print("   - Routes to appropriate specialist")
print()
print("2. FINANCIAL Agent")
print("   - Tools: transfer_money, check_balance, get_transaction_history")
print()
print("3. ENTERTAINMENT Agent")
print("   - Tools: search_movies, get_movie_details, get_recommendations")
print()
print("4. TRAVEL Agent")
print("   - Tools: search_flights, search_hotels, plan_itinerary")
print()
print("5. HEALTH Agent")
print("   - Tools: get_fitness_plan, get_nutrition_advice, get_health_tips")
print()
print("Master Orchestrator:")
print("   - Receives query")
print("   - Calls Supervisor to classify")
print("   - Routes to appropriate specialist agent")
print("   - Returns specialist agent response")

print("\nKey Features:")
print("  - Dynamic routing based on query classification")
print("  - Each specialist has own StateGraph, LLM, tools")
print("  - Supervisor makes routing decision")
print("  - Easy to add new specialist agents")
print("  - Scalable and maintainable architecture")
