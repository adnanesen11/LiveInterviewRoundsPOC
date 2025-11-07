# Technical Guide - How the Code Works

This guide explains the complete flow of the Live Interview POC system from A to Z.

---

## Table of Contents

1. [System Overview](#system-overview)
2. [Technology Stack](#technology-stack)
3. [Core Components](#core-components)
4. [Data Flow](#data-flow)
5. [Detailed Component Breakdown](#detailed-component-breakdown)
6. [LLM Integration](#llm-integration)
7. [Database Schema](#database-schema)

---

## System Overview

The Live Interview POC is an AI-powered interview automation system that allows recruiters to create customized interview sessions and candidates to participate in intelligent, adaptive interviews conducted entirely by AI.

**Key Innovation**: The system uses LLM-powered decision-making at each turn to decide whether to ask follow-up questions, move to new topics, or conclude the interview - making it truly adaptive rather than following a fixed script.

---

## Technology Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| **Backend** | FastAPI | REST API server, async request handling |
| **LLM** | AWS Bedrock (Claude Haiku 4.5) | Natural language processing & decision-making |
| **Agent Framework** | LangGraph | Stateful agentic workflows |
| **Database** | SQLite + aiosqlite | Session storage, conversation history |
| **PDF Generation** | ReportLab | Interview report creation |
| **Frontend** | Vanilla HTML/CSS/JS | Recruiter portal & interview interface |

---

## Core Components

### 1. FastAPI Server (`main.py`)

**Purpose**: Entry point for the application, defines all API endpoints

**Key Responsibilities**:
- Serve static HTML pages (recruiter portal, interview interface)
- Handle REST API requests from frontend
- Coordinate between agents and database
- Route interview session creation and chat messages

**Main Endpoints**:
```python
POST /api/recruiter/create-session  # Create new interview
GET  /api/interview/{id}/start      # Start candidate interview
POST /api/interview/chat            # Exchange messages during interview
GET  /api/interview/{id}/report     # Generate PDF report
```

---

### 2. RecruiterAgent (`agents/recruiter_agent.py`)

**Purpose**: Process job descriptions and generate interview plans

**How It Works**:

1. **Input**: Receives raw job description text from recruiter
2. **LLM Processing**: Sends job description to Claude Haiku with structured prompt
3. **Output**: Returns JSON with:
   - Main skill to assess (e.g., "Python", "Data Analysis")
   - List of interview questions mapped to skills
   - Suggested depth level

**Key Method**: `process_job_description()`

```python
async def process_job_description(self, job_description: str) -> Dict
```

**Example Output**:
```json
{
  "main_skill": "Data Analysis",
  "questions": [
    {
      "question": "Tell me about a time you used SQL to solve a business problem",
      "skill": "SQL",
      "type": "behavioral"
    }
  ]
}
```

**LangGraph State Machine**:
- Simple linear flow: extract_info → generate_questions → END
- Each node is a function that processes the state
- State is passed between nodes using `InterviewPlanState` TypedDict

---

### 3. InterviewerAgent (`agents/interviewer_agent.py`)

**Purpose**: Conduct live interviews with intelligent, adaptive conversation flow

**Architecture**:

This is the most complex component. It uses a **class-level cache** to maintain state across API calls:

```python
class InterviewerAgent:
    _instances = {}  # Cache instances by session_id

    def __new__(cls, session_id, ...):
        if session_id not in cls._instances:
            instance = super().__new__(cls)
            cls._instances[session_id] = instance
        return cls._instances[session_id]
```

**Why?** FastAPI creates new instances on each request. Caching ensures the same agent instance handles all messages for a session, preserving conversation state.

**State Management**:

The agent maintains state in `self.state` dict:
```python
{
    "session_id": "uuid",
    "key_skills": ["SQL", "Python", "Power BI"],
    "conversation_history": [...],
    "questions_asked": 0,
    "topics_covered": [],
    "should_continue": True,
    "waiting_for_candidate_questions": False
}
```

**Key Methods**:

#### `get_greeting()` - Start Interview
```python
async def get_greeting(self) -> str
```
- Returns fixed greeting message
- Adds to conversation history
- Called once when interview starts

#### `process_message()` - Core Interview Logic
```python
async def process_message(self, candidate_message: str) -> Dict
```

**Decision Flow**:

1. **Check if waiting for candidate questions**: If yes, conclude interview
2. **Check max_questions limit**: If reached, ask for candidate's questions
3. **Build conversation context**: Format last 6 messages for LLM
4. **LLM Decision-Making**: Ask Claude to decide next action:

```python
decision_prompt = f"""You are an expert technical interviewer...

IMPORTANT TONE GUIDELINES:
- Maintain professional tone
- Don't mirror candidate's informal language
- Don't repeat "Thank you for sharing that"

Interview Depth: {self.depth_level}
Topics Covered: {self.topics_covered}
Questions Asked: {self.questions_asked}/{self.max_questions}

Candidate's Last Response:
{candidate_message}

Decide:
ACTION: [FOLLOWUP / NEWTOPIC / CONCLUDE]
REASON: [Brief reason]
NEXT: [The specific question to ask]
"""
```

5. **Parse LLM Response**: Extract ACTION and NEXT from response
6. **Execute Decision**:
   - `FOLLOWUP`: Ask deeper question on same topic
   - `NEWTOPIC`: Move to different skill area, track in topics_covered
   - `CONCLUDE`: Trigger end-of-interview flow

7. **Return Response**: Send question back to candidate

**Interview Depth Levels**:

The agent adjusts question style based on `depth_level`:

```python
depth_guidance = {
    "screening": "Keep questions at concept level. Don't ask for code.",
    "standard": "Mix conceptual questions with examples.",
    "deep": "Request detailed examples and code.",
    "expert": "Dive deep into architecture, tradeoffs, edge cases."
}
```

This guidance is injected into the LLM prompt to influence questioning style.

---

### 4. ReportGenerator (`agents/report_generator.py`)

**Purpose**: Generate PDF interview reports with AI analysis

**How It Works**:

#### Step 1: AI Analysis
```python
async def generate_analysis(conversation_history, job_description)
```

- Formats entire conversation as text
- Sends to Claude Haiku with analysis prompt
- Requests structured output:
  - Overall Assessment
  - Key Strengths (3-4 bullets)
  - Areas of Concern (2-3 bullets)
  - Technical Competency Rating (X/10)
  - Communication Skills Rating (X/10)
  - Recommendation (Hire/Strong Hire/No Hire/More Info Needed)

**Max Tokens**: 8192 (maximum for Claude Haiku 4.5)

#### Step 2: PDF Generation
```python
def generate_pdf(session_id, conversation_history, job_description, analysis, output_path)
```

Uses ReportLab to create multi-page PDF:

**Page 1**: Session info + Job description
**Page 2**: AI-generated analysis
**Page 3+**: Full conversation transcript

**Custom Styling**:
- Purple gradient header
- Color-coded roles (interviewer vs candidate)
- Proper paragraph spacing with `<br/>` tags

**Output**: Saved to `reports/interview_report_{session_id}.pdf`

---

### 5. SessionManager (`database/session_manager.py`)

**Purpose**: Handle all database operations

**Database**: SQLite with async operations via `aiosqlite`

**Key Methods**:

#### `init_db()` - Database Setup
```python
async def init_db(self)
```
- Creates tables if they don't exist
- Handles schema migrations (adds new columns to existing DBs)

#### `create_session()` - Store Interview Session
```python
async def create_session(session_id, job_description, interview_plan,
                         depth_level, target_duration, max_questions)
```
- Inserts session with configuration
- Stores interview_plan as JSON string

#### `get_session()` - Retrieve Session
```python
async def get_session(session_id) -> Optional[Dict]
```
- Fetches session by ID
- Converts sqlite3.Row to dict (important for .get() compatibility)
- Parses interview_plan JSON back to dict

#### `add_message()` - Store Conversation
```python
async def add_message(session_id, role, content)
```
- Saves each message with timestamp
- `role`: "interviewer" or "candidate"

#### `get_messages()` - Retrieve Conversation
```python
async def get_messages(session_id) -> List[Dict]
```
- Returns all messages for a session, ordered by timestamp

---

## Data Flow

### Flow 1: Creating an Interview Session

```
1. Recruiter fills form on recruiter.html
   ↓
2. JavaScript sends POST to /api/recruiter/create-session
   {
     job_description: "...",
     depth_level: "standard",
     target_duration: 30,
     max_questions: 6
   }
   ↓
3. main.py receives request
   ↓
4. Creates new UUID session_id
   ↓
5. Calls recruiter_agent.process_job_description()
   ↓
6. RecruiterAgent sends to AWS Bedrock Claude Haiku
   ↓
7. LLM returns interview plan (skills, questions)
   ↓
8. session_manager.create_session() stores to SQLite
   ↓
9. Returns interview link: http://localhost:8000/interview/{session_id}
   ↓
10. Frontend displays link to recruiter
```

---

### Flow 2: Conducting an Interview

```
1. Candidate clicks interview link
   ↓
2. Browser loads interview.html
   ↓
3. JavaScript extracts session_id from URL
   ↓
4. Calls GET /api/interview/{session_id}/start
   ↓
5. main.py creates InterviewerAgent (or retrieves from cache)
   ↓
6. interviewer_agent.get_greeting() returns welcome message
   ↓
7. Message displayed in chat interface
   ↓
8. Candidate types response, clicks Send
   ↓
9. JavaScript sends POST to /api/interview/chat
   {
     session_id: "...",
     message: "I have 5 years of Python experience..."
   }
   ↓
10. main.py routes to interviewer_agent.process_message()
   ↓
11. InterviewerAgent:
    - Checks state (questions asked, topics covered)
    - Formats conversation history
    - Sends decision prompt to AWS Bedrock
    ↓
12. LLM analyzes candidate response and decides:
    ACTION: FOLLOWUP
    NEXT: "Can you describe a specific Python project?"
    ↓
13. InterviewerAgent:
    - Increments questions_asked
    - Updates conversation_history
    - Returns response
    ↓
14. main.py saves both messages to database
    ↓
15. Returns response to frontend
    {
      response: "Can you describe...",
      is_complete: false
    }
    ↓
16. Message displayed in chat
    ↓
17. Loop continues until max_questions reached
    ↓
18. InterviewerAgent asks for candidate's questions
    ↓
19. Candidate responds
    ↓
20. InterviewerAgent sends closing message
    ↓
21. Returns is_complete: true
    ↓
22. Frontend hides input area, shows "Interview completed!"
```

---

### Flow 3: Generating a Report

```
1. Recruiter clicks "Download Interview Report"
   ↓
2. Browser calls GET /api/interview/{session_id}/report
   ↓
3. main.py:
   - Fetches session from database
   - Fetches all messages from database
   ↓
4. Creates ReportGenerator instance
   ↓
5. report_generator.generate_analysis():
   - Formats conversation as text
   - Sends to AWS Bedrock with analysis prompt
   - LLM returns structured assessment
   ↓
6. report_generator.generate_pdf():
   - Creates PDF with ReportLab
   - Page 1: Session info + job description
   - Page 2: AI analysis
   - Page 3+: Full transcript
   ↓
7. Saves to reports/interview_report_{session_id}.pdf
   ↓
8. Returns PDF as FileResponse
   ↓
9. Browser downloads PDF file
```

---

## LLM Integration

### AWS Bedrock Setup

All agents use the same LLM configuration:

```python
from langchain_aws import ChatBedrock

self.llm = ChatBedrock(
    model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0",
    region_name=os.getenv("AWS_REGION"),
    aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
    aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
    model_kwargs={"max_tokens": 8192}  # Only for ReportGenerator
)
```

**Model**: Claude Haiku 4.5 via cross-region inference profile
**Region**: us-east-1
**Max Tokens**: 8192 (for report analysis), default for other agents

### Prompt Engineering

#### RecruiterAgent Prompt
```
You are an expert technical recruiter. Analyze this job description
and create a structured interview plan.

Extract:
1. Main skill
2. Key requirements
3. 5-7 interview questions

Format as JSON.
```

#### InterviewerAgent Decision Prompt
```
You are an expert technical interviewer conducting a {depth_level} interview.

TONE GUIDELINES:
- Professional tone always
- Don't mirror candidate's informal language
- Vary your transitions

Depth: {depth_level}
Topics Covered: {topics_covered}
Questions Asked: {questions_asked}/{max_questions}

Recent Conversation:
{conversation}

Candidate's Last Response:
{message}

Decide:
ACTION: [FOLLOWUP / NEWTOPIC / CONCLUDE]
REASON: [Why]
NEXT: [Question to ask]
```

#### ReportGenerator Prompt
```
You are an expert technical recruiter. Analyze this interview.

Job Description:
{job_description}

Interview Transcript:
{conversation}

Provide:
1. Overall Assessment (2-3 sentences)
2. Key Strengths (3-4 bullets)
3. Areas of Concern (2-3 bullets)
4. Technical Competency (rating + justification)
5. Communication Skills (rating + justification)
6. Recommendation (Hire/No Hire with reasoning)
```

---

## Database Schema

### `sessions` Table
```sql
CREATE TABLE sessions (
    session_id TEXT PRIMARY KEY,
    job_description TEXT NOT NULL,
    interview_plan TEXT,              -- JSON string
    depth_level TEXT DEFAULT 'standard',
    target_duration INTEGER DEFAULT 30,
    max_questions INTEGER DEFAULT 6,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'active'
)
```

### `messages` Table
```sql
CREATE TABLE messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id TEXT NOT NULL,
    role TEXT NOT NULL,               -- 'interviewer' or 'candidate'
    content TEXT NOT NULL,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES sessions(session_id)
)
```

---

## Key Design Patterns

### 1. Singleton Pattern (Agent Caching)
InterviewerAgent uses `__new__()` to maintain single instance per session_id, preserving state across API calls.

### 2. State Machine Pattern (LangGraph)
RecruiterAgent uses StateGraph to define processing pipeline with typed state transitions.

### 3. Strategy Pattern (Depth Levels)
Different interview depths inject different guidance into LLM prompts, changing behavior without code changes.

### 4. Template Method Pattern (Report Generation)
PDF generation follows fixed structure (analysis → transcript) while content varies.

---

## Environment Variables

Required in `.env`:
```bash
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_key_here
AWS_SECRET_ACCESS_KEY=your_secret_here
BASE_URL=http://localhost:8000
```

---

## Error Handling

### InterviewerAgent Fallback
If LLM call fails in `process_message()`:
```python
except Exception as e:
    if questions_asked >= 6:
        return closing_message
    else:
        return "Can you tell me more about your experience?"
```

### Database Migration
SessionManager checks for missing columns and adds them via ALTER TABLE, ensuring backward compatibility.

### PDF Generation
Wraps ReportLab in try/except to catch PDF build errors and re-raise with context.

---

## Performance Considerations

1. **SQLite** - Sufficient for POC, but for production consider PostgreSQL
2. **Async Operations** - All database and LLM calls use async/await for concurrency
3. **Agent Caching** - Prevents recreating agents on every API call
4. **Claude Haiku** - Fast, cost-effective model (~$0.25 per million input tokens)
5. **Max Tokens** - 8192 limit ensures complete report analysis

---

## Future Enhancements

1. **Redis Caching** - Replace in-memory agent cache with Redis for multi-server support
2. **Streaming Responses** - Stream LLM responses token-by-token for better UX
3. **Voice Interview** - Add speech-to-text and text-to-speech
4. **Multi-Language** - Support interviews in languages other than English
5. **Advanced Analytics** - Track recruiter metrics, candidate performance trends
6. **Email Integration** - Auto-send interview links and reports via email

---

## Debugging Tips

### Enable FastAPI Debug Logs
```python
uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True, log_level="debug")
```

### Check Agent State
Add print statements in `process_message()`:
```python
print(f"State: {self.state}")
print(f"LLM Response: {response.content}")
```

### Inspect Database
```bash
sqlite3 interview_sessions.db
.tables
SELECT * FROM sessions;
SELECT * FROM messages WHERE session_id = 'your-session-id';
```

### Test LLM Calls
Create standalone script:
```python
from langchain_aws import ChatBedrock
llm = ChatBedrock(model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0", ...)
response = llm.invoke("Test prompt")
print(response.content)
```

---

## Conclusion

This system demonstrates:
- **Agentic AI**: LLM-powered decision-making at each turn
- **Stateful Workflows**: LangGraph for complex conversation management
- **Production Patterns**: Caching, async operations, error handling
- **Full-Stack Integration**: FastAPI + SQLite + AWS Bedrock + Frontend

The key innovation is the **intelligent interview flow** - rather than following a fixed script, the system adapts in real-time based on candidate responses, making it feel more like a conversation with a human interviewer.
