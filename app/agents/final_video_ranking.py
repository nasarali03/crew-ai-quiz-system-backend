from typing import Any, Dict

from app.services import email_templates
from app.services.email_service import EmailService
from app.services.llm_service import LLMService


class FinalVideoRankingAgent:
    def __init__(self, db):
        self.db = db
        self.email_service = EmailService()
        self.llm_service = LLMService()

    async def rank_videos_and_notify(self) -> Dict[str, Any]:
        """Take the 2 best processed videos and email their students."""
        from app.services.database_service import DatabaseService
        database_service = DatabaseService(self.db)

        # Already sorted by topic coverage, best first.
        submissions = await database_service.get_processed_submissions_with_transcripts()
        if len(submissions) < 2:
            return {"success": False, "message": "Need at least 2 video submissions to determine winners"}

        winners = []
        notifications_sent = 0
        failed_notifications = []

        for rank, submission in enumerate(submissions[:2], 1):
            student = await database_service.get_student_by_id(submission["student_id"])
            if not student:
                continue
            transcript = submission.get("transcript") or {}
            coverage = transcript.get("topic_coverage", 0) or 0

            # A short written judgement for the professor. Optional: the ranking does not depend on it.
            try:
                evaluation = await self.llm_service.generate_text(
                    f"In 3 sentences, explain to a professor why this student video ranked #{rank}.\n"
                    f"Topic: {submission['topic']}\nTopic coverage: {coverage:.0%}\n"
                    f"Words: {transcript.get('word_count', 0)}\nTranscript start: {(transcript.get('transcript') or '')[:2000]}"
                )
            except Exception:
                evaluation = f"Ranked #{rank} with {coverage:.0%} topic coverage."

            winners.append({
                "rank": rank,
                "student_name": student["name"],
                "student_email": student["email"],
                "topic_coverage": coverage,
                "evaluation": evaluation,
                "video_url": submission["video_url"],
            })

            try:
                email = email_templates.final_winner(student["name"], rank, coverage)
                if await self.email_service.send_email(student["email"], email["subject"], email["body"]):
                    notifications_sent += 1
                else:
                    failed_notifications.append(student["email"])
            except Exception as e:
                failed_notifications.append(f"{student['email']}: {e}")

        return {
            "success": notifications_sent > 0,
            "message": f"Final ranking completed. Notified {notifications_sent} winners",
            "winners": winners,
            "notifications_sent": notifications_sent,
            "failed_notifications": failed_notifications,
        }
