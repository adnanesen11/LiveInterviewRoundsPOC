## How to Use

### 1. Start the Server
```bash
python main.py
```

The server will start on `http://localhost:8000`

### 2. Recruiter Flow
1. Open browser and go to: **http://localhost:8000**
2. Paste a job description in the text area
3. Click "Generate Interview Link"
4. System will:
   - Use LangGraph RecruiterAgent to analyze the job description
   - Extract key skills and requirements
   - Generate interview questions
   - Create a unique interview session
5. Copy the generated link

### 3. Candidate Flow
1. Share the generated link with a candidate
2. When they open the link, they'll see a chat interface
3. LangGraph InterviewerAgent will:
   - Greet the candidate
   - Ask prepared questions based on job description
   - Process their responses
   - Move through the interview systematically
4. Interview completes automatically after all questions

### 4. Test the System Yourself
1. Open **http://localhost:8000** in one browser tab
2. Enter this sample job description:

```
We are seeking a Senior Full Stack Developer with 5+ years of experience.
Requirements:
- Expert in React and Node.js
- Experience with AWS cloud services
- Strong problem-solving skills
- Excellent communication abilities
```

3. Generate the interview link
4. Open the link in a new tab and experience the candidate interview

## Architecture Highlights

### LangGraph Agents

**RecruiterAgent** (agents/recruiter_agent.py):
- State-based workflow with LangGraph
- Extracts skills from job description
- Generates tailored interview questions
- Uses AWS Bedrock Claude Haiku

**InterviewerAgent** (agents/interviewer_agent.py):
- Maintains conversation state per session
- Asks questions sequentially
- Tracks interview progress
- Provides completion notification

### Data Persistence

- SQLite database stores all sessions
- Interview transcripts saved automatically
- Session-based state management

## API Endpoints

- `POST /api/recruiter/create-session` - Create interview session
- `GET /api/interview/{session_id}/start` - Start interview
- `POST /api/interview/chat` - Send candidate message

## Next Steps

You can enhance the POC with:
- More sophisticated question generation
- Follow-up questions based on responses
- Interview scoring/evaluation
- Email notifications
- Video integration
- Resume parsing

## Troubleshooting

**Server won't start:**
- Check if port 8000 is available
- Verify AWS credentials in `.env`

**Interview link doesn't work:**
- Ensure server is running
- Check session exists in database

**No AI responses:**
- Verify AWS Bedrock access
- Check AWS credentials and region
- Ensure Claude Haiku model is available in your region
