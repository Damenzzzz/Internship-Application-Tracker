from dataclasses import dataclass
from datetime import date
from typing import Any

from backend.config import settings
from backend.services.applications import ALLOWED_TRANSITIONS

MAX_ADVICE_LENGTH = 800

SYSTEM_PROMPT = (
    "You are a concise career coach for students tracking internship applications. "
    "You receive only the application's current stage and how many days remain until its deadline. "
    "Reply with two or three short plain-text sentences of practical next steps for that stage. "
    "Do not ask questions, do not invent company details, and do not use markdown."
)


@dataclass(frozen=True)
class Advice:
    text: str
    source: str


def days_until(deadline: date, today: date) -> int:
    return (deadline - today).days


def describe_days(days: int) -> str:
    if days > 1:
        return f"The deadline is in {days} days."
    if days == 1:
        return "The deadline is tomorrow."
    if days == 0:
        return "The deadline is today."
    if days == -1:
        return "The deadline passed yesterday."
    return f"The deadline passed {-days} days ago."


def rule_based_advice(status: str, days: int) -> str:
    timing = describe_days(days)
    if status == "Planned":
        if days < 0:
            return (
                f"{timing} Check whether the posting is still open; if it is, submit today, "
                "otherwise note what you learned and look for a similar role."
            )
        if days <= 3:
            return f"{timing} Submit now: finish the CV and cover letter tonight, then mark the application as Applied."
        return (
            f"{timing} Tailor your CV to the role, draft a short cover letter, "
            "and plan to submit a few days before the deadline."
        )
    if status == "Applied":
        if days < -14:
            return (
                f"{timing} If you have not heard back, send one polite follow-up email "
                "and keep applying to other roles in parallel."
            )
        return (
            f"{timing} While you wait, prepare for a first interview: review the job description, "
            "practise a short self-introduction and prepare two project examples."
        )
    if status == "Interview":
        return (
            f"{timing} Prepare for the interview: research the team, rehearse answers in the STAR format, "
            "and send a short thank-you note within a day after each round."
        )
    if status == "Offer":
        return (
            f"{timing} Review the offer carefully: start date, duration, pay and mentoring. "
            "Ask any open questions, then accept or decline before the response deadline."
        )
    if status == "Accepted":
        return (
            "Congratulations on accepting the offer. Confirm the start date and paperwork, "
            "and politely withdraw from any other open applications."
        )
    if status == "Declined":
        return (
            "You declined this offer. Send a short, courteous note to keep the contact warm, "
            "and focus on your remaining applications."
        )
    if status == "Rejected":
        return (
            "This application was not successful. If possible, ask for brief feedback, "
            "note one thing to improve, and move on to the next opportunity."
        )
    return "Review this application and decide on the next step."


def build_prompt(status: str, days: int) -> str:
    next_statuses = sorted(ALLOWED_TRANSITIONS.get(status, frozenset()))
    next_text = ", ".join(next_statuses) if next_statuses else "none (final stage)"
    return (
        f"Current stage: {status}.\n"
        f"Days until deadline: {days} (negative means the deadline has passed).\n"
        f"Possible next stages: {next_text}.\n"
        "What should the student do next?"
    )


def create_chat_model() -> Any:
    from langchain_anthropic import ChatAnthropic

    return ChatAnthropic(
        model=settings.anthropic_model,
        api_key=settings.anthropic_api_key,
        timeout=settings.advice_timeout_seconds,
        max_retries=0,
        max_tokens=250,
    )


def extract_text(response: Any) -> str:
    text = getattr(response, "text", "")
    if not isinstance(text, str):
        return ""
    return " ".join(text.split())[:MAX_ADVICE_LENGTH]


def claude_advice(status: str, days: int) -> str | None:
    if not settings.anthropic_api_key or not settings.anthropic_model:
        return None
    try:
        model = create_chat_model()
        response = model.invoke([("system", SYSTEM_PROMPT), ("human", build_prompt(status, days))])
    except Exception:
        return None
    return extract_text(response) or None


def next_move(status: str, deadline: date, today: date | None = None) -> Advice:
    days = days_until(deadline, today or date.today())
    generated = claude_advice(status, days)
    if generated:
        return Advice(text=generated, source="claude")
    return Advice(text=rule_based_advice(status, days), source="rules")
