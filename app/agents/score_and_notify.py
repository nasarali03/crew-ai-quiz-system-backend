from typing import Any, Dict

from app.config.settings import FRONTEND_URL
from app.services import email_templates
from app.services.email_service import EmailService


class ScoreAndNotifyAgent:
    def __init__(self, db):
        self.db = db
        self.email_service = EmailService()

    async def score_and_notify(self, quiz_id: str) -> Dict[str, Any]:
        """Rank a quiz's results and invite the top 5 students to the video round."""
        from app.services.database_service import DatabaseService
        database_service = DatabaseService(self.db)

        results = await database_service.get_quiz_results_by_quiz(quiz_id)
        if not results:
            return {"success": False, "message": "No quiz results found"}

        for rank, result in enumerate(results, 1):
            await database_service.update_quiz_result(result["id"], {"rank": rank})

        top_5 = results[:5]
        quiz = await database_service.get_quiz_by_id(quiz_id)
        video_link = f"{FRONTEND_URL}/video-submit"

        notifications_sent = 0
        failed_notifications = []
        top_5_students = []

        for rank, result in enumerate(top_5, 1):
            student = await database_service.get_student_by_id(result["student_id"])
            if not student:
                continue
            top_5_students.append({
                "name": student["name"],
                "email": student["email"],
                "score": result["total_score"],
                "percentage": result["percentage"],
                "rank": rank,
            })
            try:
                score = f"{result['total_score']}/{result['total_questions']} ({result['percentage']:.0f}%)"
                email = email_templates.qualified_for_video(
                    student["name"], quiz, score, rank, len(results), video_link
                )
                if await self.email_service.send_email(student["email"], email["subject"], email["body"]):
                    notifications_sent += 1
                else:
                    failed_notifications.append(student["email"])
            except Exception as e:
                failed_notifications.append(f"{student['email']}: {e}")

        return {
            "success": notifications_sent > 0,
            "message": f"Sent {notifications_sent} notifications to top students",
            "notifications_sent": notifications_sent,
            "top_5_students": top_5_students,
            "failed_notifications": failed_notifications,
        }
