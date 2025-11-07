from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, FileResponse
from pydantic import BaseModel
import uvicorn
import uuid
import os
from datetime import datetime
from typing import Optional, List, Dict
import json

from agents.recruiter_agent import RecruiterAgent
from agents.interviewer_agent import InterviewerAgent
from agents.report_generator import ReportGenerator
from database.session_manager import SessionManager

app = FastAPI(title="Live Interview POC")

# Initialize components
session_manager = SessionManager()
recruiter_agent = RecruiterAgent()

# Pydantic models
class JobDescriptionInput(BaseModel):
    job_description: str
    depth_level: str = "standard"  # screening, standard, deep, expert
    target_duration: int = 30  # minutes
    max_questions: int = 6

class InterviewMessage(BaseModel):
    session_id: str
    message: str

class SessionResponse(BaseModel):
    session_id: str
    interview_link: str

class ChatResponse(BaseModel):
    response: str
    is_complete: bool = False

# Recruiter endpoints
@app.post("/api/recruiter/create-session", response_model=SessionResponse)
async def create_interview_session(job_input: JobDescriptionInput):
    """Recruiter submits job description and gets interview link"""
    try:
        # Generate unique session ID
        session_id = str(uuid.uuid4())

        # Process job description with recruiter agent
        interview_plan = await recruiter_agent.process_job_description(
            job_input.job_description
        )

        # Store session with config
        await session_manager.create_session(
            session_id=session_id,
            job_description=job_input.job_description,
            interview_plan=interview_plan,
            depth_level=job_input.depth_level,
            target_duration=job_input.target_duration,
            max_questions=job_input.max_questions
        )

        # Generate interview link
        base_url = os.getenv("BASE_URL", "http://localhost:8000")
        interview_link = f"{base_url}/interview/{session_id}"

        return SessionResponse(
            session_id=session_id,
            interview_link=interview_link
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Candidate endpoints
@app.get("/api/interview/{session_id}/start")
async def start_interview(session_id: str):
    """Get initial greeting for candidate"""
    try:
        session = await session_manager.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Interview session not found")

        # Initialize interviewer agent with config
        interviewer = InterviewerAgent(
            session_id=session_id,
            interview_plan=session.get("interview_plan", {}),
            depth_level=session.get("depth_level", "standard"),
            max_questions=session.get("max_questions", 6)
        )

        greeting = await interviewer.get_greeting()
        return ChatResponse(response=greeting)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/interview/chat", response_model=ChatResponse)
async def chat_interview(message: InterviewMessage):
    """Handle candidate responses during interview"""
    try:
        session = await session_manager.get_session(message.session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Interview session not found")

        # Get or create interviewer agent with config
        interviewer = InterviewerAgent(
            session_id=message.session_id,
            interview_plan=session.get("interview_plan", {}),
            depth_level=session.get("depth_level", "standard"),
            max_questions=session.get("max_questions", 6)
        )

        # Process message and get response
        response = await interviewer.process_message(message.message)

        # Save conversation
        await session_manager.add_message(
            session_id=message.session_id,
            role="candidate",
            content=message.message
        )
        await session_manager.add_message(
            session_id=message.session_id,
            role="interviewer",
            content=response["response"]
        )

        return ChatResponse(
            response=response["response"],
            is_complete=response.get("is_complete", False)
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/interview/{session_id}/report")
async def generate_report(session_id: str):
    """Generate PDF report for completed interview"""
    try:
        session = await session_manager.get_session(session_id)
        if not session:
            raise HTTPException(status_code=404, detail="Interview session not found")

        # Get conversation history
        messages = await session_manager.get_messages(session_id)

        if not messages:
            raise HTTPException(status_code=400, detail="No interview data found")

        # Convert messages to conversation history format
        conversation_history = [
            {"role": msg["role"], "content": msg["content"]}
            for msg in messages
        ]

        # Generate analysis using LLM
        report_gen = ReportGenerator()
        analysis = await report_gen.generate_analysis(
            conversation_history,
            session["job_description"]
        )

        # Generate PDF
        os.makedirs("reports", exist_ok=True)
        pdf_path = os.path.abspath(f"reports/interview_report_{session_id}.pdf")

        report_gen.generate_pdf(
            session_id=session_id,
            conversation_history=conversation_history,
            job_description=session["job_description"],
            analysis=analysis,
            output_path=pdf_path
        )

        # Verify file exists and get size
        if not os.path.exists(pdf_path):
            raise HTTPException(status_code=500, detail="PDF generation failed")

        # Return PDF file
        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            filename=f"interview_report_{session_id}.pdf",
            headers={
                "Content-Disposition": f"attachment; filename=interview_report_{session_id}.pdf"
            }
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# Frontend routes
@app.get("/", response_class=HTMLResponse)
async def home():
    """Recruiter home page"""
    return FileResponse("static/recruiter.html")

@app.get("/interview/{session_id}", response_class=HTMLResponse)
async def interview_page(session_id: str):
    """Candidate interview page"""
    return FileResponse("static/interview.html")

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
