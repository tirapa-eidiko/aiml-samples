===============================================================================
EXECUTION INSTRUCTIONS - SIMPLE OPENAI AGENT WITH LOGGING & AUDITING
===============================================================================

⚠️  PREREQUISITE: Revoke exposed API key FIRST!
===============================================================================

If you exposed your API key earlier, you MUST revoke it first:

1. Go to: https://platform.openai.com/api-keys
2. Find the exposed key
3. Click "Delete" or "Revoke"
4. Create a NEW API key
5. ONLY THEN proceed with these instructions

Do NOT use exposed key with any code!

===============================================================================
STEP 1: INSTALL REQUIRED PACKAGES
===============================================================================

Run this in your terminal:

```bash
pip install langchain langchain-openai langgraph python-dotenv
```

Packages needed:
  • langchain - LLM framework
  • langchain-openai - OpenAI integration
  • langgraph - Graph-based workflows
  • python-dotenv - Load environment variables

===============================================================================
STEP 2: CREATE .env FILE (SECURE API KEY STORAGE)
===============================================================================

Create a file named `.env` in your project directory:

File: .env
─────────
OPENAI_API_KEY=sk-proj-YOUR-ACTUAL-NEW-KEY-HERE

Replace "YOUR-ACTUAL-NEW-KEY-HERE" with your new OpenAI API key.

⚠️  IMPORTANT: Add .env to .gitignore
─────────────────────────────────────

Create/edit .gitignore:

File: .gitignore
────────────────
.env
*.env
.env.*
__pycache__/
*.pyc

This prevents accidentally committing your API key to Git!

===============================================================================
STEP 3: DOWNLOAD THE AGENT CODE
===============================================================================

Save this code as: simple_agent_openai_logging.py

(You already have this file in outputs folder)

Copy it to your project directory:

```bash
cp /mnt/user-data/outputs/simple_agent_openai_logging.py ./
```

===============================================================================
STEP 4: RUN THE AGENT
===============================================================================

Method A: With environment variable (Quick test)
──────────────────────────────────────────────

```bash
export OPENAI_API_KEY="sk-proj-your-key-here"
python simple_agent_openai_logging.py
```

Method B: With .env file (Recommended for development)
───────────────────────────────────────────────────

Create .env file (see STEP 2), then run:

```bash
python simple_agent_openai_logging.py
```

The code automatically reads from .env using python-dotenv

Method C: In Python script (if needed)
──────────────────────────────────────

```python
from dotenv import load_dotenv
load_dotenv()  # Load .env file

# Then run code
exec(open('simple_agent_openai_logging.py').read())
```

===============================================================================
STEP 5: EXPECTED OUTPUT
===============================================================================

When you run the code, you should see:

```
════════════════════════════════════════════════════════════════════════════
SIMPLE AGENT WITH OPENAI - LOGGING & AUDITING ENABLED
════════════════════════════════════════════════════════════════════════════

[1] Building agent graph...
✓ Agent graph built successfully

════════════════════════════════════════════════════════════════════════════
TEST 1: Calculator
════════════════════════════════════════════════════════════════════════════

User: What is 25 * 4?
  [EXECUTING_TOOL] Calling calculator...
    ✓ Tool result: 25 multiply 4 = 100

Agent: 25 multiplied by 4 equals 100.

════════════════════════════════════════════════════════════════════════════
TEST 2: Weather
════════════════════════════════════════════════════════════════════════════

User: What's the weather in Hyderabad and Delhi?
  [EXECUTING_TOOL] Calling get_weather for Hyderabad...
    ✓ Tool result: Hot & humid, 32°C
  [EXECUTING_TOOL] Calling get_weather for Delhi...
    ✓ Tool result: Sunny, 28°C

Agent: In Hyderabad it's hot and humid at 32°C, and in Delhi it's sunny at 28°C.

════════════════════════════════════════════════════════════════════════════
✓ Agent executed successfully
✓ Logging enabled (see agent_audit.log)
✓ Auditing enabled (see audit_trail.json)
════════════════════════════════════════════════════════════════════════════
```

===============================================================================
STEP 6: CHECK LOGS & AUDIT TRAIL
===============================================================================

Two files are created:

1. agent_audit.log (Human-readable log)
──────────────────────────────────────

View with:
```bash
cat agent_audit.log
```

Contains:
  • All agent actions
  • Tool calls and results
  • User requests and responses
  • Timestamps
  • Log levels (INFO, DEBUG, ERROR)

2. audit_trail.json (Structured audit trail)
──────────────────────────────────────────

View with:
```bash
cat audit_trail.json
```

Or pretty-print with:
```bash
cat audit_trail.json | python -m json.tool
```

Contains:
  • Timestamped events
  • Event types (TOOL_CALL, AGENT_RESPONSE, etc.)
  • Complete details of each operation
  • Useful for compliance/security audits

===============================================================================
STEP 7: TROUBLESHOOTING
===============================================================================

Problem 1: "OPENAI_API_KEY environment variable not set"
─────────────────────────────────────────────────────────

Solution:
  a) Make sure .env file exists in same directory as script
  b) .env contains: OPENAI_API_KEY=sk-proj-your-key-here
  c) Run: python simple_agent_openai_logging.py
  
OR set environment variable:
  export OPENAI_API_KEY="sk-proj-your-key-here"
  python simple_agent_openai_logging.py

Problem 2: "ModuleNotFoundError: No module named 'langchain'"
────────────────────────────────────────────────────────────

Solution:
  Install packages again:
  pip install langchain langchain-openai langgraph python-dotenv

Problem 3: "Invalid API key provided"
──────────────────────────────────────

Solution:
  • Make sure you revoked the exposed key
  • Make sure you created a NEW key
  • Make sure the key starts with "sk-proj-"
  • Check for extra spaces or line breaks in .env file

Problem 4: "Error 401: Unauthorized"
───────────────────────────────────

Solution:
  • API key is wrong or expired
  • Go to https://platform.openai.com/api-keys
  • Create a new key
  • Update .env file
  • Run again

Problem 5: "No module named 'dotenv'"
──────────────────────────────────────

Solution:
  pip install python-dotenv

===============================================================================
STEP 8: CUSTOMIZE THE AGENT
===============================================================================

To add your own tools, modify the code:

1. Create a new @tool function:
   
   @tool
   def your_custom_tool(param1: str, param2: int) -> str:
       """Description of what tool does"""
       # Your implementation
       audit_logger.log_event("TOOL_CALL", {
           "tool_name": "your_custom_tool",
           "params": {"param1": param1, "param2": param2}
       })
       result = param1 * param2
       return str(result)

2. Add to tools list:
   
   tools = [calculator, get_weather, your_custom_tool]

3. Bind to LLM:
   
   llm_with_tools = llm.bind_tools(tools)

4. Run again - agent will automatically use your new tool!

===============================================================================
STEP 9: RUN IN WINDOWS (If you're on Windows)
===============================================================================

Instead of export, use:

```bash
set OPENAI_API_KEY=sk-proj-your-key-here
python simple_agent_openai_logging.py
```

Or use .env file (works on all platforms).

===============================================================================
STEP 10: USE DIFFERENT OPENAI MODELS
===============================================================================

Current: gpt-4-turbo (Most capable, more expensive)

Change in code:

```python
llm = ChatOpenAI(
    model="gpt-4-turbo",        # Current
    # model="gpt-4",            # Cheaper GPT-4
    # model="gpt-3.5-turbo",    # Cheapest, still good
    api_key=api_key
)
```

Cost comparison (as of May 2024):
  • gpt-4-turbo: ~$0.01 per 1K input tokens
  • gpt-4: ~$0.03 per 1K input tokens
  • gpt-3.5-turbo: ~$0.0005 per 1K input tokens

For development/testing: Use gpt-3.5-turbo
For production: Use gpt-4 or gpt-4-turbo

===============================================================================
STEP 11: PRODUCTION DEPLOYMENT
===============================================================================

For production servers:

1. Use environment variable injection:
   
   # In your deployment (AWS, Heroku, etc.)
   Set environment variable: OPENAI_API_KEY=sk-proj-...

2. Never store in .env on production server

3. Use secrets management:
   - AWS Secrets Manager
   - Google Cloud Secret Manager
   - Azure Key Vault
   - HashiCorp Vault

4. Add monitoring:
   ```python
   import logging
   logging.basicConfig(level=logging.INFO)
   ```

5. Add error handling:
   ```python
   try:
       # Agent code
   except Exception as e:
       logging.error(f"Agent error: {str(e)}")
       # Handle gracefully
   ```

===============================================================================
STEP 12: SECURITY CHECKLIST
===============================================================================

Before deployment, verify:

☐ API key is NOT in code
☐ API key is NOT in .env (except local development)
☐ .env is in .gitignore
☐ Using environment variables for secrets
☐ Using latest OpenAI library (pip install --upgrade openai)
☐ API key has appropriate rate limits
☐ Logging is enabled
☐ Audit trail is saved
☐ Error handling is in place
☐ No sensitive data in logs

===============================================================================
QUICK CHEAT SHEET
===============================================================================

Setup (first time):
  pip install langchain langchain-openai langgraph python-dotenv
  echo "OPENAI_API_KEY=sk-proj-your-key" > .env
  echo ".env" >> .gitignore

Run:
  python simple_agent_openai_logging.py

View logs:
  tail -f agent_audit.log    # Real-time log
  cat audit_trail.json       # Audit trail

Troubleshoot:
  export OPENAI_API_KEY="sk-proj-..."
  python simple_agent_openai_logging.py

Customize:
  Add @tool functions
  Add to tools list
  Rebind llm.bind_tools()

===============================================================================
SUPPORT & NEXT STEPS
===============================================================================

✓ Agent working? Congratulations!

Next steps:
1. Try different queries
2. Add custom tools
3. Build multi-agent system
4. Deploy to production
5. Monitor and optimize

Questions?
Check: agent_audit.log and audit_trail.json for what went wrong

===============================================================================