from typing import Dict
from langchain_aws import ChatBedrock
from langgraph.graph import StateGraph, END
from typing_extensions import TypedDict
import os
import json
from dotenv import load_dotenv

load_dotenv()

class RecruiterState(TypedDict):
    job_description: str
    extracted_skills: list
    interview_plan: dict

class RecruiterAgent:
    def __init__(self):
        self.llm = ChatBedrock(
            model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0",
            region_name=os.getenv("AWS_REGION"),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY")
        )
        self.graph = self._build_graph()

    def _build_graph(self):
        """Build LangGraph workflow for processing job descriptions"""
        workflow = StateGraph(RecruiterState)

        workflow.add_node("extract_requirements", self._extract_requirements)
        workflow.add_node("create_interview_plan", self._create_interview_plan)

        workflow.set_entry_point("extract_requirements")
        workflow.add_edge("extract_requirements", "create_interview_plan")
        workflow.add_edge("create_interview_plan", END)

        return workflow.compile()

    def _extract_requirements(self, state: RecruiterState) -> RecruiterState:
        """Extract key requirements from job description"""
        prompt = f"""Analyze this job description and extract key skills and requirements.

Job Description:
{state['job_description']}

List 5-7 key skills/requirements to assess in an interview. Return ONLY a simple list, one per line."""

        try:
            response = self.llm.invoke(prompt)
            content = response.content

            # Parse skills from response - just split by newlines
            skills = [line.strip() for line in content.split('\n') if line.strip() and not line.strip().startswith('#')]
            skills = [s.lstrip('123456789.-* ') for s in skills if s][:7]

            if not skills:
                skills = ["Communication", "Technical Skills", "Problem Solving"]
        except Exception as e:
            print(f"Error extracting requirements: {e}")
            skills = ["Communication", "Technical Skills", "Problem Solving"]

        state["extracted_skills"] = skills
        return state

    def _create_interview_plan(self, state: RecruiterState) -> RecruiterState:
        """Create structured interview plan"""
        prompt = f"""Create 5 interview questions for this job.

Job Description:
{state['job_description']}

Key Skills to Assess:
{', '.join(state['extracted_skills'])}

Return questions in this exact format:
Q1: [question about first skill]
Q2: [question about second skill]
Q3: [question]
Q4: [question]
Q5: [question]"""

        try:
            response = self.llm.invoke(prompt)
            content = response.content

            # Parse questions
            questions = []
            lines = content.split('\n')
            for line in lines:
                line = line.strip()
                if line and ('Q' in line[:3] or line[0].isdigit()):
                    # Remove question numbering
                    clean_q = line
                    for prefix in ['Q1:', 'Q2:', 'Q3:', 'Q4:', 'Q5:', 'Q6:', 'Q7:', '1.', '2.', '3.', '4.', '5.', '6.', '7.']:
                        if clean_q.startswith(prefix):
                            clean_q = clean_q[len(prefix):].strip()
                            break
                    if clean_q:
                        questions.append({
                            "question": clean_q,
                            "skill": state['extracted_skills'][len(questions)] if len(questions) < len(state['extracted_skills']) else "General"
                        })

            if not questions:
                questions = [
                    {"question": "Tell me about yourself and your relevant experience.", "skill": "Communication"},
                    {"question": "What interests you about this position?", "skill": "Motivation"},
                    {"question": "Describe a challenging project you've worked on.", "skill": "Problem Solving"}
                ]

            plan = {
                "questions": questions[:7],
                "total_questions": len(questions[:7])
            }
        except Exception as e:
            print(f"Error creating interview plan: {e}")
            plan = {
                "questions": [
                    {"question": "Tell me about yourself and your relevant experience.", "skill": "Communication"},
                    {"question": "What interests you about this position?", "skill": "Motivation"},
                    {"question": "Describe a challenging project you've worked on.", "skill": "Problem Solving"}
                ],
                "total_questions": 3
            }

        state["interview_plan"] = plan
        return state

    async def process_job_description(self, job_description: str) -> Dict:
        """Process job description and return interview plan"""
        initial_state = {
            "job_description": job_description,
            "extracted_skills": [],
            "interview_plan": {}
        }

        # Use synchronous invoke since the node functions are sync
        final_state = self.graph.invoke(initial_state)
        return final_state["interview_plan"]
