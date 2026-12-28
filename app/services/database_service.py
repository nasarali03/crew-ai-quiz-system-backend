"""PostgreSQL data-access service built on SQLAlchemy 2.1 async ORM."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.entities import (
    Admin,
    Question,
    Quiz,
    QuizAnswer,
    QuizInvitation,
    QuizResult,
    Student,
    VideoSubmission,
    VideoTranscript,
)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _commit_value(value: Any) -> Any:
    """Translate legacy Firestore-style 'now()' values into timestamps."""
    return _now() if value == "now()" else value


def admin_to_dict(admin: Admin) -> Dict[str, Any]:
    return {
        "id": admin.id,
        "email": admin.email,
        "password": admin.password,
        "name": admin.name,
        "status": admin.status,
        "email_verified_at": admin.email_verified_at,
        "created_at": admin.created_at,
        "updated_at": admin.updated_at,
    }


def student_to_dict(student: Student) -> Dict[str, Any]:
    return {
        "id": student.id,
        "name": student.name,
        "email": student.email,
        "student_id": student.student_id,
        "data": student.data,
        "extra_info": student.extra_info,
        "created_at": student.created_at,
        "updated_at": student.updated_at,
    }


def quiz_to_dict(quiz: Quiz) -> Dict[str, Any]:
    return {
        "id": quiz.id,
        "title": quiz.title,
        "description": quiz.description,
        "topic": quiz.topic,
        "difficulty": quiz.difficulty,
        "time_per_question": quiz.time_per_question,
        "question_type": quiz.question_type,
        "total_questions": quiz.total_questions,
        "is_active": quiz.is_active,
        "admin_id": quiz.admin_id,
        "created_at": quiz.created_at,
        "updated_at": quiz.updated_at,
    }


def question_to_dict(question: Question) -> Dict[str, Any]:
    return {
        "id": question.id,
        "quiz_id": question.quiz_id,
        "question_text": question.question_text,
        "options": question.options or [],
        "correct_answer": question.correct_answer,
        "explanation": question.explanation or "",
        "time_limit": question.time_limit,
        "order": question.order,
        "created_at": question.created_at,
        "updated_at": question.updated_at,
    }


def invitation_to_dict(invitation: QuizInvitation) -> Dict[str, Any]:
    data: Dict[str, Any] = {
        "id": invitation.id,
        "quiz_id": invitation.quiz_id,
        "student_id": invitation.student_id,
        "token": invitation.token,
        "is_used": invitation.is_used,
        "sent_at": invitation.sent_at,
        "used_at": invitation.used_at,
        "questions_count": invitation.questions_count,
        "created_at": invitation.created_at,
        "updated_at": invitation.updated_at,
    }
    # The quiz service checks for key presence to decide snapshot vs live data.
    if invitation.quiz_snapshot is not None:
        data["quiz_snapshot"] = invitation.quiz_snapshot
    if invitation.questions_snapshot is not None:
        data["questions_snapshot"] = invitation.questions_snapshot
    return data


def answer_to_dict(answer: QuizAnswer) -> Dict[str, Any]:
    return {
        "id": answer.id,
        "question_id": answer.question_id,
        "student_id": answer.student_id,
        "invitation_id": answer.invitation_id,
        "quiz_id": answer.quiz_id,
        "answer": answer.answer,
        "is_correct": answer.is_correct,
        "time_spent": answer.time_spent,
        "submitted_at": answer.submitted_at,
    }


def result_to_dict(result: QuizResult) -> Dict[str, Any]:
    return {
        "id": result.id,
        "quiz_id": result.quiz_id,
        "student_id": result.student_id,
        "total_score": result.total_score,
        "total_questions": result.total_questions,
        "percentage": result.percentage,
        "rank": result.rank,
        "completed_at": result.completed_at,
        "created_at": result.completed_at,
    }


def video_submission_to_dict(submission: VideoSubmission) -> Dict[str, Any]:
    return {
        "id": submission.id,
        "student_id": submission.student_id,
        "video_url": submission.video_url,
        "topic": submission.topic,
        "is_processed": submission.is_processed,
        "submitted_at": submission.submitted_at,
        "processed_at": submission.processed_at,
    }


def transcript_to_dict(transcript: VideoTranscript) -> Dict[str, Any]:
    return {
        "id": transcript.id,
        "video_submission_id": transcript.video_submission_id,
        "transcript": transcript.transcript,
        "word_count": transcript.word_count,
        "duration": transcript.duration,
        "topic_coverage": transcript.topic_coverage,
        "evaluation": transcript.evaluation,
        "created_at": transcript.created_at,
    }


class DatabaseService:
    """Async PostgreSQL equivalent of the former Firestore service layer."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def _commit(self) -> None:
        try:
            await self.db.commit()
        except SQLAlchemyError:
            await self.db.rollback()
            raise

    async def _refresh(self, instance: Any) -> None:
        await self.db.refresh(instance)

    # Admin operations
    async def create_admin(self, admin_data: Dict[str, Any]) -> Dict[str, Any]:
        admin = Admin(
            email=admin_data["email"],
            password=admin_data.get("password", "!unset"),
            name=admin_data["name"],
        )
        self.db.add(admin)
        await self._commit()
        await self._refresh(admin)
        return admin_to_dict(admin)

    async def get_admin_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        admin = (
            await self.db.execute(
                select(Admin)
                .where(func.lower(Admin.email) == email.lower())
                .order_by(Admin.created_at)
            )
        ).scalars().first()
        return admin_to_dict(admin) if admin else None

    async def get_admin_by_id(self, admin_id: str) -> Optional[Dict[str, Any]]:
        admin = await self.db.get(Admin, admin_id)
        return admin_to_dict(admin) if admin else None

    async def get_all_admins(self) -> List[Dict[str, Any]]:
        admins = (
            await self.db.execute(select(Admin).order_by(Admin.created_at.desc()))
        ).scalars().all()
        return [admin_to_dict(admin) for admin in admins]

    async def update_admin(self, admin_id: str, values: Dict[str, Any]) -> Dict[str, Any]:
        admin = await self.db.get(Admin, admin_id)
        for key, value in values.items():
            setattr(admin, key, value)
        await self._commit()
        await self._refresh(admin)
        return admin_to_dict(admin)

    # Student operations
    async def create_student(self, student_data: Dict[str, Any]) -> Dict[str, Any]:
        student = Student(
            name=student_data["name"],
            email=student_data["email"],
            student_id=student_data.get("student_id") or None,
            data=student_data.get("data") or None,
            extra_info=student_data.get("extra_info") or None,
        )
        self.db.add(student)
        await self._commit()
        await self._refresh(student)
        return student_to_dict(student)

    async def get_all_students(self) -> List[Dict[str, Any]]:
        students = (
            await self.db.execute(select(Student).order_by(Student.created_at.asc()))
        ).scalars().all()
        return [student_to_dict(student) for student in students]

    async def get_student_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        student = (
            await self.db.execute(select(Student).where(Student.email == email))
        ).scalar_one_or_none()
        return student_to_dict(student) if student else None

    async def get_student_by_id(self, student_id: str) -> Optional[Dict[str, Any]]:
        student = await self.db.get(Student, student_id)
        return student_to_dict(student) if student else None

    # Quiz operations
    async def create_quiz(self, quiz_data: Dict[str, Any]) -> Dict[str, Any]:
        quiz = Quiz(
            title=quiz_data["title"],
            description=quiz_data.get("description"),
            topic=quiz_data["topic"],
            difficulty=quiz_data["difficulty"],
            time_per_question=quiz_data["time_per_question"],
            question_type=quiz_data["question_type"],
            total_questions=quiz_data["total_questions"],
            admin_id=quiz_data["admin_id"],
            is_active=quiz_data.get("is_active", True),
        )
        self.db.add(quiz)
        await self._commit()
        await self._refresh(quiz)
        return quiz_to_dict(quiz)

    async def get_quiz_by_id(self, quiz_id: str) -> Optional[Dict[str, Any]]:
        quiz = await self.db.get(Quiz, quiz_id)
        return quiz_to_dict(quiz) if quiz else None

    async def get_quizzes_by_admin(self, admin_id: str) -> List[Dict[str, Any]]:
        quizzes = (
            await self.db.execute(
                select(Quiz)
                .where(Quiz.admin_id == admin_id)
                .order_by(Quiz.created_at.desc())
            )
        ).scalars().all()
        return [quiz_to_dict(quiz) for quiz in quizzes]

    async def get_all_quizzes(self) -> List[Dict[str, Any]]:
        quizzes = (
            await self.db.execute(select(Quiz).order_by(Quiz.created_at.desc()))
        ).scalars().all()
        return [quiz_to_dict(quiz) for quiz in quizzes]

    async def clear_all_quizzes(self) -> bool:
        try:
            await self.db.execute(delete(Quiz))
            await self.db.commit()
            return True
        except SQLAlchemyError:
            await self.db.rollback()
            return False

    async def update_quiz(self, quiz_id: str, update_data: Dict[str, Any]) -> bool:
        quiz = await self.db.get(Quiz, quiz_id)
        if not quiz:
            return False

        allowed = {
            "title",
            "description",
            "topic",
            "difficulty",
            "time_per_question",
            "question_type",
            "total_questions",
            "is_active",
            "admin_id",
        }
        try:
            for key, value in update_data.items():
                if key in allowed:
                    setattr(quiz, key, value)
            quiz.updated_at = _now()
            await self.db.commit()
            return True
        except SQLAlchemyError:
            await self.db.rollback()
            return False

    # Question operations
    async def create_question(self, question_data: Dict[str, Any]) -> Dict[str, Any]:
        options = question_data.get("options") or []
        if options and isinstance(options[0], dict):
            options = [option.get("text", str(option)) for option in options]

        question = Question(
            quiz_id=question_data["quiz_id"],
            question_text=question_data["question_text"],
            options=options,
            correct_answer=question_data["correct_answer"],
            explanation=question_data.get("explanation"),
            time_limit=int(question_data["time_limit"]),
            order=int(question_data["order"]),
        )
        self.db.add(question)
        await self._commit()
        await self._refresh(question)
        return question_to_dict(question)

    async def delete_question(self, question_id: str) -> bool:
        question = await self.db.get(Question, question_id)
        if not question:
            return False
        try:
            await self.db.delete(question)
            await self.db.commit()
            return True
        except SQLAlchemyError:
            await self.db.rollback()
            return False

    async def get_questions_by_quiz(self, quiz_id: str) -> List[Dict[str, Any]]:
        questions = (
            await self.db.execute(
                select(Question)
                .where(Question.quiz_id == quiz_id)
                .order_by(Question.order.asc())
            )
        ).scalars().all()
        return [question_to_dict(question) for question in questions]

    # Quiz invitation operations
    async def create_quiz_invitation(self, invitation_data: Dict[str, Any]) -> Dict[str, Any]:
        questions_snapshot = invitation_data.get("questions_snapshot")
        invitation = QuizInvitation(
            quiz_id=invitation_data["quiz_id"],
            student_id=invitation_data["student_id"],
            token=invitation_data["token"],
            is_used=invitation_data.get("is_used", False),
            sent_at=_commit_value(invitation_data.get("sent_at")),
            quiz_snapshot=invitation_data.get("quiz_snapshot"),
            questions_snapshot=questions_snapshot,
            questions_count=invitation_data.get(
                "questions_count",
                len(questions_snapshot) if questions_snapshot is not None else None,
            ),
        )
        self.db.add(invitation)
        await self._commit()
        await self._refresh(invitation)
        return invitation_to_dict(invitation)

    async def get_invitation_by_token(self, token: str) -> Optional[Dict[str, Any]]:
        invitation = (
            await self.db.execute(select(QuizInvitation).where(QuizInvitation.token == token))
        ).scalar_one_or_none()
        return invitation_to_dict(invitation) if invitation else None

    async def get_invitation_by_id(self, invitation_id: str) -> Optional[Dict[str, Any]]:
        invitation = await self.db.get(QuizInvitation, invitation_id)
        return invitation_to_dict(invitation) if invitation else None

    async def update_invitation(self, invitation_id: str, update_data: Dict[str, Any]) -> bool:
        invitation = await self.db.get(QuizInvitation, invitation_id)
        if not invitation:
            return False

        allowed = {"is_used", "sent_at", "used_at", "token", "quiz_snapshot", "questions_snapshot"}
        try:
            for key, value in update_data.items():
                if key in allowed:
                    setattr(invitation, key, _commit_value(value))
            invitation.updated_at = _now()
            await self.db.commit()
            return True
        except SQLAlchemyError:
            await self.db.rollback()
            return False

    async def get_all_invitations(self) -> List[Dict[str, Any]]:
        invitations = (
            await self.db.execute(
                select(QuizInvitation).order_by(QuizInvitation.created_at.desc())
            )
        ).scalars().all()
        return [invitation_to_dict(invitation) for invitation in invitations]

    async def get_invitations_by_quiz(self, quiz_id: str) -> List[Dict[str, Any]]:
        invitations = (
            await self.db.execute(
                select(QuizInvitation)
                .where(QuizInvitation.quiz_id == quiz_id)
                .order_by(QuizInvitation.created_at.desc())
            )
        ).scalars().all()
        return [invitation_to_dict(invitation) for invitation in invitations]

    async def get_invitations_by_student(self, student_id: str) -> List[Dict[str, Any]]:
        invitations = (
            await self.db.execute(
                select(QuizInvitation).where(QuizInvitation.student_id == student_id)
            )
        ).scalars().all()
        return [invitation_to_dict(invitation) for invitation in invitations]

    async def mark_invitation_as_used(self, invitation_id: str) -> bool:
        invitation = await self.db.get(QuizInvitation, invitation_id)
        if not invitation:
            return False
        try:
            now = _now()
            invitation.is_used = True
            invitation.used_at = now
            invitation.updated_at = now
            await self.db.commit()
            return True
        except SQLAlchemyError:
            await self.db.rollback()
            return False

    async def resend_invitation(self, invitation_id: str) -> bool:
        invitation = await self.db.get(QuizInvitation, invitation_id)
        if not invitation:
            return False
        try:
            now = _now()
            invitation.sent_at = now
            invitation.updated_at = now
            await self.db.commit()
            return True
        except SQLAlchemyError:
            await self.db.rollback()
            return False

    # Quiz answer operations
    async def create_quiz_answer(self, answer_data: Dict[str, Any]) -> Dict[str, Any]:
        answer = QuizAnswer(
            question_id=answer_data["question_id"],
            student_id=answer_data["student_id"],
            invitation_id=answer_data["invitation_id"],
            quiz_id=answer_data["quiz_id"],
            answer=answer_data["answer"],
            is_correct=answer_data.get("is_correct"),
            time_spent=int(answer_data.get("time_spent", 0)),
        )
        self.db.add(answer)
        await self._commit()
        await self._refresh(answer)
        return answer_to_dict(answer)

    async def get_answers_by_invitation(self, invitation_id: str) -> List[Dict[str, Any]]:
        answers = (
            await self.db.execute(
                select(QuizAnswer)
                .where(QuizAnswer.invitation_id == invitation_id)
                .order_by(QuizAnswer.submitted_at.asc())
            )
        ).scalars().all()
        return [answer_to_dict(answer) for answer in answers]

    # Quiz result operations
    async def create_quiz_result(self, result_data: Dict[str, Any]) -> Dict[str, Any]:
        result = QuizResult(
            quiz_id=result_data["quiz_id"],
            student_id=result_data["student_id"],
            total_score=int(result_data["total_score"]),
            total_questions=int(result_data["total_questions"]),
            percentage=float(result_data["percentage"]),
            rank=result_data.get("rank"),
        )
        self.db.add(result)
        await self._commit()
        await self._refresh(result)
        return result_to_dict(result)

    async def get_quiz_results_by_quiz(self, quiz_id: str) -> List[Dict[str, Any]]:
        results = (
            await self.db.execute(
                select(QuizResult)
                .where(QuizResult.quiz_id == quiz_id)
                .order_by(QuizResult.percentage.desc(), QuizResult.completed_at.asc())
            )
        ).scalars().all()
        return [result_to_dict(result) for result in results]

    async def update_quiz_result(self, result_id: str, update_data: Dict[str, Any]) -> bool:
        result = await self.db.get(QuizResult, result_id)
        if not result:
            return False
        try:
            for key in ("rank", "total_score", "total_questions", "percentage"):
                if key in update_data:
                    setattr(result, key, update_data[key])
            await self.db.commit()
            return True
        except SQLAlchemyError:
            await self.db.rollback()
            return False

    async def get_all_quiz_results(self) -> List[Dict[str, Any]]:
        results = (
            await self.db.execute(
                select(QuizResult).order_by(QuizResult.completed_at.desc())
            )
        ).scalars().all()
        return [result_to_dict(result) for result in results]

    # Video submission operations
    async def create_video_submission(self, submission_data: Dict[str, Any]) -> Dict[str, Any]:
        submission = VideoSubmission(
            student_id=submission_data["student_id"],
            video_url=submission_data["video_url"],
            topic=submission_data["topic"],
            is_processed=submission_data.get("is_processed", False),
        )
        self.db.add(submission)
        await self._commit()
        await self._refresh(submission)
        return video_submission_to_dict(submission)

    async def get_video_submission_by_id(self, submission_id: str) -> Optional[Dict[str, Any]]:
        submission = await self.db.get(VideoSubmission, submission_id)
        return video_submission_to_dict(submission) if submission else None

    async def get_all_video_submissions(self) -> List[Dict[str, Any]]:
        submissions = (
            await self.db.execute(
                select(VideoSubmission).order_by(VideoSubmission.submitted_at.desc())
            )
        ).scalars().all()
        return [video_submission_to_dict(submission) for submission in submissions]

    async def get_pending_video_submissions(self) -> List[Dict[str, Any]]:
        submissions = (
            await self.db.execute(
                select(VideoSubmission)
                .where(VideoSubmission.is_processed.is_(False))
                .order_by(VideoSubmission.submitted_at.asc())
            )
        ).scalars().all()
        return [video_submission_to_dict(submission) for submission in submissions]

    async def update_video_submission(
        self, submission_id: str, update_data: Dict[str, Any]
    ) -> bool:
        submission = await self.db.get(VideoSubmission, submission_id)
        if not submission:
            return False
        try:
            for key in ("video_url", "topic", "is_processed", "processed_at"):
                if key in update_data:
                    setattr(submission, key, _commit_value(update_data[key]))
            await self.db.commit()
            return True
        except SQLAlchemyError:
            await self.db.rollback()
            return False

    # Video transcript operations
    async def create_video_transcript(self, transcript_data: Dict[str, Any]) -> Dict[str, Any]:
        transcript = VideoTranscript(
            video_submission_id=transcript_data["video_submission_id"],
            transcript=transcript_data["transcript"],
            word_count=int(transcript_data["word_count"]),
            duration=int(transcript_data.get("duration") or 0),
            topic_coverage=float(transcript_data.get("topic_coverage") or 0),
            evaluation=transcript_data.get("evaluation"),
        )
        self.db.add(transcript)
        await self._commit()
        await self._refresh(transcript)
        return transcript_to_dict(transcript)

    async def get_transcript_by_submission(
        self, submission_id: str
    ) -> Optional[Dict[str, Any]]:
        transcript = (
            await self.db.execute(
                select(VideoTranscript).where(
                    VideoTranscript.video_submission_id == submission_id
                )
            )
        ).scalar_one_or_none()
        return transcript_to_dict(transcript) if transcript else None

    async def get_processed_submissions_with_transcripts(self) -> List[Dict[str, Any]]:
        submissions = (
            await self.db.execute(
                select(VideoSubmission).where(VideoSubmission.is_processed.is_(True))
            )
        ).scalars().all()

        results: List[Dict[str, Any]] = []
        for submission in submissions:
            data = video_submission_to_dict(submission)
            transcript = await self.get_transcript_by_submission(submission.id)
            if transcript is not None:
                data["transcript"] = transcript
            results.append(data)

        results.sort(
            key=lambda item: item.get("transcript", {}).get("topic_coverage", 0),
            reverse=True,
        )
        return results
