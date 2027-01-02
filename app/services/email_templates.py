"""Fixed email texts. Each function returns {"subject": ..., "body": ...} with an HTML body."""

from html import escape
from typing import Dict


def _page(content: str) -> str:
    return (
        '<div style="font-family: Arial, sans-serif; line-height: 1.6; color: #1B2340; '
        'max-width: 600px; margin: 0 auto; padding: 20px;">'
        f"{content}"
        '<p style="color: #565E77; font-size: 13px;">Sent by the Quiz System. '
        "Questions? Reply to your instructor.</p></div>"
    )


def _button(link: str, label: str) -> str:
    return (
        f'<p><a href="{escape(link)}" style="background: #2F45C5; color: #fff; padding: 12px 24px; '
        f'text-decoration: none; border-radius: 6px; font-weight: bold; display: inline-block;">{label}</a></p>'
        f'<p style="font-size: 13px; color: #565E77;">Or paste this link into your browser: {escape(link)}</p>'
    )


def quiz_invitation(student_name: str, quiz: Dict, quiz_link: str) -> Dict[str, str]:
    minutes = -(-quiz["total_questions"] * quiz["time_per_question"] // 60)  # round up
    return {
        "subject": f"Your quiz is ready: {quiz['title']}",
        "body": _page(
            f"<p>Hi {escape(student_name)},</p>"
            f"<p>You're invited to take <strong>{escape(quiz['title'])}</strong> "
            f"on {escape(quiz['topic'])}.</p>"
            f"<ul><li>{quiz['total_questions']} questions, {quiz['time_per_question']} seconds each</li>"
            f"<li>At most {minutes} minutes in total</li>"
            "<li>This link is only for you and works once</li></ul>"
            + _button(quiz_link, "Start quiz")
        ),
    }


def qualified_for_video(student_name: str, quiz: Dict, score: str, rank: int, total: int, video_link: str) -> Dict[str, str]:
    return {
        "subject": f"You qualified for the video round: {quiz['title']}",
        "body": _page(
            f"<p>Hi {escape(student_name)},</p>"
            f"<p>You scored {escape(score)} in <strong>{escape(quiz['title'])}</strong> "
            f"and ranked {rank} of {total}.</p>"
            f"<p>Next, record a short video on <strong>{escape(quiz['topic'])}</strong> and submit its YouTube link. "
            "The two best videos win.</p>"
            + _button(video_link, "Submit your video")
        ),
    }


def final_winner(student_name: str, rank: int, coverage: float) -> Dict[str, str]:
    return {
        "subject": "Congratulations, you're a final winner",
        "body": _page(
            f"<p>Hi {escape(student_name)},</p>"
            f"<p>Your video placed <strong>{rank}</strong> in the final ranking, "
            f"covering {round(coverage * 100)}% of the topic.</p>"
            "<p>Well done.</p>"
        ),
    }
