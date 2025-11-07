from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from datetime import datetime
from langchain_aws import ChatBedrock
import os
from dotenv import load_dotenv

load_dotenv()

class ReportGenerator:
    def __init__(self):
        self.llm = ChatBedrock(
            model_id="us.anthropic.claude-haiku-4-5-20251001-v1:0",
            region_name=os.getenv("AWS_REGION"),
            aws_access_key_id=os.getenv("AWS_ACCESS_KEY_ID"),
            aws_secret_access_key=os.getenv("AWS_SECRET_ACCESS_KEY"),
            model_kwargs={"max_tokens": 8192}
        )

    async def generate_analysis(self, conversation_history, job_description):
        """Use LLM to analyze the interview"""
        # Build conversation text
        conversation_text = "\n\n".join([
            f"{'Interviewer' if msg['role'] == 'interviewer' else 'Candidate'}: {msg['content']}"
            for msg in conversation_history
        ])

        prompt = f"""You are an expert technical recruiter. Analyze this interview transcript and provide a comprehensive assessment.

Job Description:
{job_description}

Interview Transcript:
{conversation_text}

Provide a structured analysis with:
1. **Overall Assessment** (2-3 sentences summary)
2. **Key Strengths** (3-4 bullet points)
3. **Areas of Concern** (2-3 bullet points, if any)
4. **Technical Competency** (rating and justification)
5. **Communication Skills** (rating and justification)
6. **Recommendation** (Hire/Strong Hire/No Hire/More Info Needed with reasoning)

Keep it professional and concise."""

        try:
            response = self.llm.invoke(prompt)
            return response.content
        except Exception as e:
            print(f"Error generating analysis: {e}")
            return "Analysis could not be generated at this time."

    def generate_pdf(self, session_id, conversation_history, job_description, analysis, output_path):
        """Generate PDF report with transcript and analysis"""
        doc = SimpleDocTemplate(output_path, pagesize=letter)
        story = []
        styles = getSampleStyleSheet()

        # Custom styles
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor='#667eea',
            spaceAfter=30,
            alignment=TA_CENTER
        )

        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=16,
            textColor='#764ba2',
            spaceAfter=12,
            spaceBefore=12
        )

        # Title
        story.append(Paragraph("Interview Report", title_style))
        story.append(Spacer(1, 0.2*inch))

        # Metadata
        story.append(Paragraph(f"<b>Session ID:</b> {session_id}", styles['Normal']))
        story.append(Paragraph(f"<b>Date:</b> {datetime.now().strftime('%B %d, %Y at %I:%M %p')}", styles['Normal']))
        story.append(Spacer(1, 0.3*inch))

        # Job Description
        story.append(Paragraph("Job Description", heading_style))
        story.append(Paragraph(job_description.replace('\n', '<br/>'), styles['Normal']))
        story.append(Spacer(1, 0.3*inch))

        # Analysis Section
        story.append(PageBreak())
        story.append(Paragraph("Interview Analysis", heading_style))
        story.append(Spacer(1, 0.1*inch))

        # Format analysis with proper line breaks
        analysis_formatted = analysis.replace('\n', '<br/>')
        story.append(Paragraph(analysis_formatted, styles['Normal']))
        story.append(Spacer(1, 0.3*inch))

        # Transcript Section
        story.append(PageBreak())
        story.append(Paragraph("Full Interview Transcript", heading_style))
        story.append(Spacer(1, 0.2*inch))

        for msg in conversation_history:
            role = "Interviewer" if msg['role'] == 'interviewer' else "Candidate"
            role_style = ParagraphStyle(
                f'{role}Style',
                parent=styles['Normal'],
                textColor='#667eea' if role == 'Interviewer' else '#333333',
                fontName='Helvetica-Bold',
                fontSize=11
            )

            story.append(Paragraph(f"<b>{role}:</b>", role_style))
            content_formatted = msg['content'].replace('\n', '<br/>')
            story.append(Paragraph(content_formatted, styles['Normal']))
            story.append(Spacer(1, 0.15*inch))

        # Build PDF and ensure it's properly closed
        try:
            doc.build(story)
        except Exception as e:
            print(f"Error building PDF: {e}")
            raise

        return output_path
