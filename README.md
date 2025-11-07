# Live Interview POC

AI-powered live interview system using LangGraph and AWS Bedrock.

## Features

- **Intelligent Interview Configuration**: Recruiters can customize interview depth (screening/standard/deep/expert), duration, and question count
- **AI-Driven Interview Flow**: Dynamic question generation based on candidate responses using LLM decision-making
- **Real-time Interview Sessions**: Unique session links for candidates with full-screen ChatGPT-style interface
- **Smart PDF Reports**: AI-generated analysis with comprehensive candidate assessment, ratings, and recommendations
- **LangGraph Agentic Workflows**: Stateful conversation management with intelligent follow-up questions
- **AWS Bedrock Integration**: Claude Haiku 4.5 for fast, cost-effective LLM processing

## Setup

1. Install dependencies:
```bash
pip install -r requirements.txt
```

2. Configure `.env` file with AWS credentials

3. Run the application:
```bash
python main.py
```

4. Access:
   - Recruiter portal: http://localhost:8000
   - Interview links will be auto-generated

## Architecture

- **Backend**: FastAPI + Python
- **LLM**: AWS Bedrock Claude Haiku
- **Agents**: LangGraph for stateful workflows
- **Database**: SQLite for session management
- **Frontend**: Vanilla HTML/JS

## Project Structure

```
LiveInterviewRoundsPOC/
├── main.py                     # FastAPI application with REST API endpoints
├── agents/
│   ├── recruiter_agent.py      # Job description processing & interview planning
│   ├── interviewer_agent.py    # AI interview conductor with LLM decision-making
│   └── report_generator.py     # PDF report generation with AI analysis
├── database/
│   └── session_manager.py      # SQLite session & conversation management
├── static/
│   ├── recruiter.html          # Recruiter portal with configuration UI
│   └── interview.html          # Full-screen candidate interview interface
├── reports/                    # Generated PDF interview reports
├── .env                        # AWS credentials configuration
└── requirements.txt
```

## Workflow

### Recruiter Side

1. **Configuration**: Recruiter visits portal and configures interview:
   - Enters job description
   - Selects interview depth: Screening / Standard / Deep / Expert
   - Sets target duration (15/30/45/60 minutes)
   - Defines max questions (3-15)

2. **AI Processing**: RecruiterAgent (LangGraph) analyzes job description:
   - Extracts key skills and requirements using Claude Haiku
   - Generates structured interview plan
   - Creates session in database with configuration

3. **Link Generation**: System returns unique interview URL to share with candidate

### Candidate Side

4. **Interview Start**: Candidate clicks link and receives AI greeting

5. **Intelligent Interview Flow**: InterviewerAgent conducts adaptive interview:
   - Uses LLM to decide: FOLLOWUP (probe deeper) / NEWTOPIC (move to new skill) / CONCLUDE
   - Maintains professional tone regardless of candidate's style
   - Tracks topics covered and questions asked
   - Respects max_questions limit

6. **Graceful Conclusion**:
   - Asks candidate if they have questions for the interviewer
   - Provides professional closing message
   - Marks interview as complete

### Post-Interview

7. **Report Generation**: Recruiter downloads PDF report containing:
   - Full interview transcript
   - AI-generated analysis (8192 tokens max)
   - Technical & communication ratings
   - Hire/No Hire recommendation with reasoning

## Interview Depth Levels

| Level | Description | Question Style |
|-------|-------------|----------------|
| **Screening** | Quick, concept-level questions | General answers accepted, 3-4 basic questions |
| **Standard** | Mixed conceptual + examples | Probes for understanding without exact syntax |
| **Deep** | Detailed technical questions | Requests code examples and specific approaches |
| **Expert** | Comprehensive deep-dive | Architecture, tradeoffs, edge cases, advanced details |

## API Endpoints

### Recruiter Endpoints
- `POST /api/recruiter/create-session` - Create interview session with configuration
  - Body: `{ job_description, depth_level, target_duration, max_questions }`
  - Returns: `{ session_id, interview_link }`

### Candidate Endpoints
- `GET /api/interview/{session_id}/start` - Initialize interview and get greeting
- `POST /api/interview/chat` - Send candidate response, receive next question
  - Body: `{ session_id, message }`
  - Returns: `{ response, is_complete }`

### Report Endpoint
- `GET /api/interview/{session_id}/report` - Download PDF interview report

---

## Documentation

For a comprehensive technical explanation of how the system works, see [TECHNICAL_GUIDE.md](TECHNICAL_GUIDE.md)

**What's Covered**:
- Complete data flow diagrams
- Detailed explanation of each component (FastAPI, agents, database)
- LLM integration and prompt engineering
- Design patterns used (singleton, state machine, strategy)
- Database schema
- Debugging tips and future enhancements
