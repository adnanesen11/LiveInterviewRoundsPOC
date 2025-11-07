from typing import Dict, List
from langchain_aws import ChatBedrock
from langgraph.graph import StateGraph, END
from typing_extensions import TypedDict
import os
from dotenv import load_dotenv

load_dotenv()

class InterviewState(TypedDict):
    session_id: str
    job_description: str
    key_skills: list
    conversation_history: list
    questions_asked: int
    topics_covered: list
    should_continue: bool

class InterviewerAgent:
    # Class-level cache for agent instances
    _instances = {}

    def __new__(cls, session_id: str, interview_plan: Dict, depth_level: str = "standard", max_questions: int = 6):
        if session_id not in cls._instances:
            instance = super().__new__(cls)
            cls._instances[session_id] = instance
        return cls._instances[session_id]

    def __init__(self, session_id: str, interview_plan: Dict, depth_level: str = "standard", max_questions: int = 6):
        # Only initialize once
        if hasattr(self, '_initialized'):
            return

        self.session_id = session_id
        self.interview_plan = interview_plan
        self.depth_level = depth_level
        self.max_questions = max_questions
        self.llm = ChatBedrock(
            model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0",
            region_name=os.getenv("AWS_REGION"),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY")
        )

        # Extract key skills from interview plan
        key_skills = []
        if "questions" in interview_plan:
            key_skills = [q.get("skill", "General") for q in interview_plan["questions"]]

        self.state = {
            "session_id": session_id,
            "job_description": "",  # Will be set later
            "key_skills": list(set(key_skills)),  # Unique skills
            "conversation_history": [],
            "questions_asked": 0,
            "topics_covered": [],
            "should_continue": True,
            "waiting_for_candidate_questions": False
        }

        self._initialized = True

    async def get_greeting(self) -> str:
        """Generate initial greeting"""
        greeting = """Hello! Thank you for joining this interview today. I'll be conducting this interview and asking you a series of questions to learn more about your background and qualifications.

Feel free to take your time with your responses, and let me know if you need any clarification on the questions.

Let's get started. Tell me about yourself and your professional background."""

        self.state["conversation_history"].append({
            "role": "interviewer",
            "content": greeting
        })

        return greeting

    async def process_message(self, candidate_message: str) -> Dict:
        """Intelligently process candidate response and decide next action"""

        # Check if we're waiting for candidate's questions
        if self.state.get("waiting_for_candidate_questions"):
            # Candidate has asked their questions (or said no), now conclude
            self.state["conversation_history"].append({
                "role": "candidate",
                "content": candidate_message
            })

            closing = "Thank you for your thoughtful responses throughout this interview. We really appreciate the time you've taken to share your experience with us.\n\nThe recruiting team will review your interview and be in touch with next steps shortly. Have a great day!"

            self.state["conversation_history"].append({
                "role": "interviewer",
                "content": closing
            })

            return {
                "response": closing,
                "is_complete": True
            }

        self.state["conversation_history"].append({
            "role": "candidate",
            "content": candidate_message
        })

        # Check if we've reached max questions
        if self.state["questions_asked"] >= self.max_questions:
            # Ask if candidate has questions before concluding
            self.state["waiting_for_candidate_questions"] = True
            questions_prompt = "Thank you for your responses. Before we finish, do you have any questions for me about the role, team, or company?"

            self.state["conversation_history"].append({
                "role": "interviewer",
                "content": questions_prompt
            })

            return {
                "response": questions_prompt,
                "is_complete": False
            }

        # Build conversation context
        recent_conversation = self._format_conversation(self.state["conversation_history"][-6:])

        # Define depth-specific guidance
        depth_guidance = {
            "screening": "Keep questions at a concept level. Accept general answers. Don't ask for specific code or deep technical details.",
            "standard": "Mix conceptual questions with examples. Probe for understanding but don't require exact syntax.",
            "deep": "Request detailed examples and explanations. Ask for code or specific approaches when relevant.",
            "expert": "Dive deep into architecture, tradeoffs, edge cases, and advanced technical details. Request comprehensive answers."
        }

        # Ask LLM to decide what to do next
        decision_prompt = f"""You are an expert technical interviewer conducting a {self.depth_level} level interview. Based on the conversation so far, decide what to do next.

IMPORTANT TONE GUIDELINES:
- Maintain a professional, conversational tone at all times
- Use proper grammar and complete words (e.g., "you" not "u", "you're" not "ur")
- Do NOT mirror the candidate's informal language, slang, or abbreviations
- Keep questions clear, direct, and professional regardless of how the candidate responds
- Do NOT start every response with "Thank you for sharing that" - vary your transitions naturally

Interview Depth: {self.depth_level}
Depth Guidance: {depth_guidance.get(self.depth_level, depth_guidance["standard"])}

Key Skills to Assess: {', '.join(self.state['key_skills'])}
Topics Already Covered: {', '.join(self.state['topics_covered']) if self.state['topics_covered'] else 'None yet'}
Questions Asked So Far: {self.state['questions_asked']}
Max Questions Allowed: {self.max_questions}

Recent Conversation:
{recent_conversation}

Candidate's Last Response:
{candidate_message}

Based on this, decide:
1. Should we ask a follow-up question to probe deeper into what they just said?
2. Should we move to a new topic/skill area?
3. Have we covered enough topics for this {self.depth_level} interview?

Respond in this exact format:
ACTION: [FOLLOWUP / NEWTOPIC / CONCLUDE]
REASON: [Brief reason for your decision]
NEXT: [If FOLLOWUP or NEWTOPIC: write the specific question to ask. If CONCLUDE: this will be ignored]"""

        try:
            response = self.llm.invoke(decision_prompt)
            content = response.content

            # Parse the response
            action = "NEWTOPIC"  # default
            next_text = ""

            lines = content.split('\n')
            for line in lines:
                if line.startswith('ACTION:'):
                    action = line.split(':', 1)[1].strip()
                elif line.startswith('NEXT:'):
                    next_text = line.split(':', 1)[1].strip()
                    # Continue reading subsequent lines as part of NEXT
                    idx = lines.index(line)
                    remaining = '\n'.join(lines[idx+1:])
                    if remaining.strip():
                        next_text += '\n' + remaining.strip()
                    break

            # Clean up action
            action = action.upper()
            if 'CONCLUDE' in action:
                action = 'CONCLUDE'
            elif 'FOLLOWUP' in action or 'FOLLOW' in action:
                action = 'FOLLOWUP'
            else:
                action = 'NEWTOPIC'

            self.state["questions_asked"] += 1

            if action == 'CONCLUDE':
                # Don't conclude immediately - ask if candidate has questions first
                self.state["waiting_for_candidate_questions"] = True
                questions_prompt = "Thank you for your responses. Before we finish, do you have any questions for me about the role, team, or company?"

                self.state["conversation_history"].append({
                    "role": "interviewer",
                    "content": questions_prompt
                })

                return {
                    "response": questions_prompt,
                    "is_complete": False
                }
            else:
                # Ask the next question (either follow-up or new topic)
                if not next_text:
                    # Fallback if parsing failed
                    next_text = "Can you tell me more about that experience?"

                if action == 'NEWTOPIC':
                    # Track new topic
                    for skill in self.state['key_skills']:
                        if skill.lower() in next_text.lower() and skill not in self.state['topics_covered']:
                            self.state['topics_covered'].append(skill)
                            break

                self.state["conversation_history"].append({
                    "role": "interviewer",
                    "content": next_text
                })

                return {
                    "response": next_text,
                    "is_complete": False
                }

        except Exception as e:
            print(f"Error in intelligent interview flow: {e}")
            # Fallback to simple question
            if self.state["questions_asked"] >= 6:
                closing = "Thank you for your thoughtful responses throughout this interview. We really appreciate the time you've taken to share your experience with us.\n\nThe recruiting team will review your interview and be in touch with next steps shortly. Have a great day!"
                self.state["should_continue"] = False
                self.state["conversation_history"].append({
                    "role": "interviewer",
                    "content": closing
                })
                return {
                    "response": closing,
                    "is_complete": True
                }
            else:
                fallback = "Can you tell me more about your experience in this area?"
                self.state["questions_asked"] += 1
                self.state["conversation_history"].append({
                    "role": "interviewer",
                    "content": fallback
                })
                return {
                    "response": fallback,
                    "is_complete": False
                }

    def _format_conversation(self, messages: List[Dict]) -> str:
        """Format conversation history for LLM"""
        formatted = []
        for msg in messages:
            role = "Interviewer" if msg['role'] == 'interviewer' else "Candidate"
            formatted.append(f"{role}: {msg['content']}")
        return "\n\n".join(formatted)
