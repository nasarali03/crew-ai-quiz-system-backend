from typing import Dict, Any
import secrets
import asyncio
from datetime import datetime
from app.config.settings import FRONTEND_URL
from app.services import email_templates
from app.services.email_service import EmailService


class SendInvitationsAgent:
    def __init__(self, db):
        self.db = db
        self.email_service = EmailService()

    async def send_invitations(self, quiz) -> Dict[str, Any]:
        """Send personalized quiz invitations to all students"""
        
        # Get all students
        from app.services.database_service import DatabaseService
        database_service = DatabaseService(self.db)
        students = await database_service.get_all_students()
        
        if not students:
            return {
                "success": False,
                "message": "No students found to send invitations to"
            }
        
        # Create invitation tokens and send emails one at a time
        invitations_sent = 0
        failed_invitations = []

        for i, student in enumerate(students):
            try:
                # Add delay between emails to avoid rate limiting
                if i > 0:
                    print(f"⏳ Waiting 10 seconds before sending next email...")
                    await asyncio.sleep(10)  # Wait 10 seconds between emails
                
                # Generate unique token for this student
                token = secrets.token_urlsafe(32)
                print(f"🎲 Generated token for {student['name']}: {token}")

                # Get quiz questions at the time of invitation
                print(f"📋 Getting questions for quiz {quiz['id']} at invitation time...")
                quiz_questions = await database_service.get_questions_by_quiz(quiz['id'])
                
                if not quiz_questions:
                    print(f"⚠️ No questions found for quiz {quiz['id']}. Skipping invitation for {student['name']}")
                    failed_invitations.append(f"{student['email']}: No questions available for quiz")
                    continue

                print(f"✅ Found {len(quiz_questions)} questions for invitation")

                # Create enhanced quiz invitation with quiz snapshot
                invitation_dict = {
                    "quiz_id": quiz['id'],
                    "student_id": student['id'],
                    "token": token,
                    "is_used": False,
                    # Quiz snapshot at invitation time
                    "quiz_snapshot": {
                        "title": quiz['title'],
                        "description": quiz['description'],
                        "topic": quiz['topic'],
                        "difficulty": quiz['difficulty'],
                        "time_per_question": quiz['time_per_question'],
                        "total_questions": quiz['total_questions'],
                        "question_type": quiz.get('question_type', 'multiple_choice'),
                        "is_active": quiz['is_active'],
                        "admin_id": quiz['admin_id']
                    },
                    # Questions snapshot at invitation time
                    "questions_snapshot": [
                        {
                            "id": q['id'],
                            "question_text": q['question_text'],
                            "options": q['options'],
                            "correct_answer": q['correct_answer'],
                            "time_limit": q['time_limit'],
                            "order": q['order']
                        } for q in quiz_questions
                    ],
                    "questions_count": len(quiz_questions),
                    "invitation_created_at": datetime.utcnow().isoformat()
                }
                
                invitation = await database_service.create_quiz_invitation(invitation_dict)
                print(f"✅ Created enhanced invitation in PostgreSQL with ID: {invitation['id']}")
                print(f"📊 Invitation includes {len(quiz_questions)} questions snapshot")

                quiz_link = f"{FRONTEND_URL}/quiz/{token}"
                email = email_templates.quiz_invitation(student['name'], quiz, quiz_link)

                print(f"📧 Sending email to {student['name']} ({student['email']})")
                email_sent = await self.email_service.send_email(
                    to_email=student['email'],
                    subject=email['subject'],
                    body=email['body']
                )

                if email_sent:
                    # Mark invitation as sent
                    await database_service.update_invitation(
                        invitation['id'],
                        {"sent_at": "now()"}
                    )
                    invitations_sent += 1
                    print(f"✅ Email sent successfully to {student['name']}")
                else:
                    failed_invitations.append(student['email'])
                    print(f"❌ Failed to send email to {student['name']}")

            except Exception as e:
                failed_invitations.append(f"{student['email']}: {str(e)}")
                print(f"❌ Error sending email to {student['name']}: {str(e)}")
                continue
        
        return {
            "success": invitations_sent > 0,
            "message": f"Sent {invitations_sent} invitations successfully",
            "invitations_sent": invitations_sent,
            "total_students": len(students),
            "failed_invitations": failed_invitations
        }
