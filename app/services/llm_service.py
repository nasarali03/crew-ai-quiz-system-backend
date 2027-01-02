"""The one place the backend talks to the AI (Groq)."""

import json
from typing import Any, Dict, List

from groq import AsyncGroq

from app.config.settings import GROQ_API_KEY, GROQ_MODEL, GROQ_TEMPERATURE


class LLMService:
    def __init__(self):
        self.groq_api_key = GROQ_API_KEY
        self.client = AsyncGroq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

    async def _ask(self, system: str, user: str, json_reply: bool) -> str:
        if self.client is None:
            raise ValueError("GROQ_API_KEY is not set")
        extra = {"response_format": {"type": "json_object"}} if json_reply else {}
        response = await self.client.chat.completions.create(
            model=GROQ_MODEL,
            temperature=GROQ_TEMPERATURE,
            max_tokens=4096,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
            **extra,
        )
        content = (response.choices[0].message.content or "").strip()
        if not content:
            raise ValueError("The AI returned an empty reply")
        return content

    async def generate_text(self, prompt: str) -> str:
        """Free-form text reply."""
        return await self._ask("You are a helpful assistant for a university quiz system.", prompt, json_reply=False)

    async def generate_json(self, system: str, prompt: str) -> Dict[str, Any]:
        """Reply parsed as a JSON object. Groq's JSON mode guarantees valid JSON."""
        return json.loads(await self._ask(system, prompt, json_reply=True))

    async def generate_quiz_questions(self, topic: str, difficulty: str, num_questions: int) -> List[Dict[str, Any]]:
        """Return a list of checked questions, or raise ValueError."""
        data = await self.generate_json(
            system=(
                "You write multiple-choice quiz questions for university students. "
                "Reply only with a JSON object."
            ),
            prompt=f"""Write {num_questions} multiple-choice questions about "{topic}" at {difficulty} difficulty.

Rules:
- Each question has exactly 4 options and exactly one correct answer.
- "correct_answer" must be copied exactly from "options".
- Questions are clear and test understanding, not trick wording.
- Each has a one-sentence explanation of the correct answer.

Reply in this shape:
{{"questions": [{{"question_text": "...", "options": ["...", "...", "...", "..."], "correct_answer": "...", "explanation": "..."}}]}}""",
        )
        questions = data.get("questions")
        if not isinstance(questions, list) or not questions:
            raise ValueError("The AI returned no questions")
        for number, question in enumerate(questions, 1):
            options = question.get("options")
            if not question.get("question_text") or not isinstance(options, list) or len(options) != 4:
                raise ValueError(f"Question {number} is missing its text or does not have 4 options")
            if question.get("correct_answer") not in options:
                raise ValueError(f"Question {number}'s correct answer is not one of its options")
        return questions[:num_questions]

    async def analyze_video_transcript(self, transcript: str, required_topic: str) -> Dict[str, Any]:
        """Score how well a transcript covers a topic. topic_coverage is 0.0 to 1.0."""
        analysis = await self.generate_json(
            system="You assess student video transcripts. Reply only with a JSON object.",
            prompt=f"""Required topic: {required_topic}

Transcript (may be cut short):
{transcript[:6000]}

Judge how well the transcript covers the required topic.

Reply in this shape:
{{"topic_coverage": 0.0 to 1.0, "key_concepts": ["..."], "content_quality": "high" or "medium" or "low",
"feedback": "...", "off_topic_content": ["..."], "overall_assessment": "..."}}""",
        )
        try:
            coverage = float(analysis.get("topic_coverage", 0))
        except (TypeError, ValueError):
            raise ValueError("The AI did not return a topic coverage number")
        analysis["topic_coverage"] = min(max(coverage, 0.0), 1.0)
        return analysis
