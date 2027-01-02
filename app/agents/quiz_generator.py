from typing import Any, Dict

from app.services.database_service import DatabaseService
from app.services.llm_service import LLMService


class QuizGeneratorAgent:
    """Writes a quiz's questions with the AI and saves them."""

    def __init__(self, db):
        self.db = db
        self.llm_service = LLMService()

    async def generate_questions(self, quiz) -> Dict[str, Any]:
        try:
            questions = await self.llm_service.generate_quiz_questions(
                topic=quiz["topic"],
                difficulty=quiz["difficulty"],
                num_questions=quiz["total_questions"],
            )
        except Exception as e:
            print(f"Question generation failed for quiz {quiz['id']}: {e}")
            return {"success": False, "message": f"Question generation failed: {e}", "error": str(e)}

        database_service = DatabaseService(self.db)
        saved = []
        try:
            for order, question in enumerate(questions, 1):
                saved.append(await database_service.create_question({
                    "quiz_id": quiz["id"],
                    "question_text": question["question_text"],
                    "options": question["options"],
                    "correct_answer": question["correct_answer"],
                    "explanation": question.get("explanation"),
                    "time_limit": quiz["time_per_question"],
                    "order": order,
                }))
        except Exception as e:
            # Do not leave half a quiz behind.
            for question in saved:
                await database_service.delete_question(question["id"])
            return {"success": False, "message": f"Failed to save questions: {e}", "error": str(e)}

        return {
            "success": True,
            "message": f"Generated {len(saved)} questions",
            "questions_count": len(saved),
            "quiz_id": quiz["id"],
        }
