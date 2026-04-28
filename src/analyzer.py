"""LLM-based detail extraction and prioritization."""

import json
import logging
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import List, Optional

from llm import LLMSettings

logger = logging.getLogger(__name__)

ANALYSIS_PROMPT = """You are a family scheduling assistant. Analyze the following message and extract structured information.

Today's date: {today}
Category (pre-determined): {category}
Sender: {sender}
Subject: {subject}
Date received: {date}

MESSAGE BODY:
{body}

Respond with ONLY a valid JSON object:
{{
    "urgency": "<one of: immediate, this_week, upcoming, fyi>",
    "title": "<short descriptive title, max 60 chars>",
    "summary": "<1-2 sentence summary>",
    "dates": [
        {{
            "date": "<YYYY-MM-DD if determinable, otherwise the date string as found>",
            "time": "<HH:MM 24h format if applicable, otherwise null>",
            "description": "<what happens at this date/time>"
        }}
    ],
    "action_required": <true or false>,
    "action_description": "<what needs to be done, or null>",
    "confidence": <integer 0-100>,
    "notes": "<additional caveats or null>",
    "scheduling": {{
        "title": "<calendar event title>",
        "start": "<ISO 8601 datetime or null>",
        "end": "<ISO 8601 datetime or null>",
        "location": "<location string or null>",
        "recurrence": "<RRULE string or null>"
    }}
}}

Guidelines:
- urgency: "immediate" = today/tomorrow, "this_week" = within 7 days, "upcoming" = within 30 days, "fyi" = informational only
- scheduling: populate only when a concrete schedulable event exists; set all fields to null otherwise
- confidence: lower if the message is ambiguous or contains multiple unrelated items
"""


@dataclass
class AnalysisResult:
    urgency: str
    title: str
    summary: str
    dates: List[dict]
    action_required: bool
    action_description: Optional[str]
    confidence: int
    notes: Optional[str]
    scheduling: Optional[dict]
    raw_response: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> "AnalysisResult":
        return cls(
            urgency=data.get("urgency", "fyi"),
            title=data.get("title", "Unknown"),
            summary=data.get("summary", ""),
            dates=data.get("dates", []),
            action_required=data.get("action_required", False),
            action_description=data.get("action_description"),
            confidence=data.get("confidence", 0),
            notes=data.get("notes"),
            scheduling=data.get("scheduling"),
            raw_response=data.get("raw_response"),
        )


def _strip_markdown(text: str) -> str:
    if text.startswith("```"):
        text = text.split("```")[1]
        if text.startswith("json"):
            text = text[4:]
    return text.strip()


class Analyzer:
    def __init__(self, settings: LLMSettings):
        self.settings = settings
        self.provider = settings.provider
        self.client = self._build_client()

    def _build_client(self):
        if self.settings.provider_type == "anthropic":
            try:
                import anthropic
            except ImportError as exc:
                raise ImportError("anthropic package is not installed. Run `pip install anthropic`.") from exc

            return anthropic.Anthropic(api_key=self.settings.api_key)

        if self.settings.provider_type == "openai_compatible":
            try:
                from openai import OpenAI
            except ImportError as exc:
                raise ImportError("openai package is not installed. Run `pip install openai`.") from exc

            client_kwargs = {
                "api_key": self.settings.api_key,
                "timeout": self.settings.timeout_seconds,
            }
            if self.settings.base_url:
                client_kwargs["base_url"] = self.settings.base_url
            if self.settings.headers:
                client_kwargs["default_headers"] = self.settings.headers
            return OpenAI(**client_kwargs)

        raise ValueError(f"Unsupported provider type: {self.settings.provider_type!r}")

    def _call_anthropic(self, prompt: str) -> str:
        response = self.client.messages.create(
            model=self.settings.model,
            max_tokens=self.settings.max_tokens,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()

    def _call_openai_compatible(self, prompt: str) -> str:
        request_kwargs = {
            "model": self.settings.model,
            "messages": [{"role": "user", "content": prompt}],
            self.settings.token_parameter: self.settings.max_tokens,
        }
        response = self.client.chat.completions.create(**request_kwargs)

        content = response.choices[0].message.content
        if isinstance(content, str):
            return content.strip()
        if content is None:
            return ""

        text_parts = []
        for part in content:
            if isinstance(part, dict) and part.get("type") == "text":
                text_parts.append(part.get("text", ""))
            elif hasattr(part, "text"):
                text_parts.append(part.text)
        return "".join(text_parts).strip()

    def analyze(
        self,
        body: str,
        category: str,
        sender: str,
        subject: str,
        date: str,
    ) -> AnalysisResult:
        today = datetime.now().strftime("%Y-%m-%d (%A)")
        prompt = ANALYSIS_PROMPT.format(
            today=today,
            category=category,
            sender=sender,
            subject=subject,
            date=date,
            body=body[:6000],
        )

        response_text = ""
        try:
            if self.settings.provider_type == "anthropic":
                response_text = self._call_anthropic(prompt)
            else:
                response_text = self._call_openai_compatible(prompt)

            response_text = _strip_markdown(response_text)
            data = json.loads(response_text)
            data["raw_response"] = response_text
            return AnalysisResult.from_dict(data)

        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse LLM response as JSON: {e}")
            return AnalysisResult(
                urgency="fyi",
                title="Parse Error",
                summary="Failed to analyze message — could not parse LLM response",
                dates=[],
                action_required=False,
                action_description=None,
                confidence=0,
                notes=f"JSON parse error: {e}",
                scheduling=None,
                raw_response=response_text or None,
            )
        except Exception as e:
            logger.error(f"{self.provider} API error: {e}")
            raise
