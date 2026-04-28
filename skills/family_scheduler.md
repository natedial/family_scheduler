---
name: family_scheduler
description: >
  Use this skill when you have received a forwarded email or message that contains
  family scheduling information — school notices, concert/event details, sports practice,
  RSM/fencing schedules, birthday invitations, or doctor's appointments. Invoke it to
  parse, categorize, and store the item for later calendar use. Do NOT invoke for
  general questions, reminders you compose yourself, or items with no schedulable event.
triggers:
  - Forwarded email content is present in the conversation
  - User asks to "log", "save", "process", or "add" an event from a message
  - Message contains a date, time, or event that belongs on a family calendar
skip_when:
  - The message is a reply or draft composed by the user (not an inbound forward)
  - No date or schedulable event is mentioned
  - Item has already been confirmed stored (duplicate)
---

# Family Scheduler Skill

## Purpose

Parse a forwarded family message, deterministically categorize it (school, RSM, fencing,
birthday, doctor, other), run it through an LLM for structured detail extraction, and
persist it to SQLite for calendar integration.

## Input Format

The processor expects a JSON object with two top-level keys:

```json
{
  "metadata": {
    "sender": "Name <email@domain.com>",
    "subject": "Subject line",
    "date": "ISO 8601 date string"
  },
  "body": "Full plain-text body of the message"
}
```

If the forwarded message includes a `---FORWARDED-METADATA---` block (e.g. from the Gmail
forwarding agent), parse it like this:

| Metadata block field    | Maps to JSON field        |
|-------------------------|---------------------------|
| `original_from_raw`     | `metadata.sender`         |
| `original_subject`      | `metadata.subject`        |
| `original_date`         | `metadata.date`           |
| everything after block  | `body`                    |

## Invocation

Run from the project root using the venv Python:

```bash
venv/bin/python src/processor.py '<json_string>'
```

Or call `process()` directly when embedded in another Python script:

```python
import sys
sys.path.insert(0, "src")
from dotenv import load_dotenv
load_dotenv(".env")

from processor import process

result = process({
    "metadata": {"sender": "...", "subject": "...", "date": "..."},
    "body": "...",
})
# result: {"id": "<sha256>", "success": true}
#      or {"id": null, "success": false, "error": "..."}
```

## Output

| Field       | Type    | Description                                      |
|-------------|---------|--------------------------------------------------|
| `id`        | string  | SHA-256 hash of the body; stable dedup key       |
| `success`   | bool    | `true` if stored, `false` on error               |
| `duplicate` | bool    | Present and `true` if item was already stored    |
| `error`     | string  | Only present on failure; human-readable message  |

## Categories

Categorization is deterministic (domain map first, keyword fallback second):

| Category  | Determined by                          |
|-----------|----------------------------------------|
| `school`  | Known school domains or body keywords  |
| `rsm`     | RSM domains or "russian school" etc    |
| `fencing` | Fencing club domain or bout/tournament |
| `birthday`| "birthday", "party invite", etc        |
| `doctor`  | "appointment", "pediatric", "clinic"   |
| `other`   | Fallback when nothing matches          |

To add a new domain, edit `config/config.yaml` under `domain_categories`.

## Stored Fields

After a successful run you can query the result:

```python
from database import Database
db = Database()
row = db.get_by_id(result["id"])
# row["scheduling"] is a JSON string with: title, start, end, location, recurrence
# row["analysis_result"] is a JSON string with the full LLM output
```

## Error Handling

- **Duplicate input**: returns `success: true, duplicate: true` — no re-processing.
- **Missing API key**: returns `success: false, error: "<KEY_NAME> not set"`.
- **LLM parse failure**: item is still stored with `confidence: 0` and `title: "Parse Error"`.
- **DB failure**: returns `success: false, error: "..."` — nothing is written.

## Configuration

Key settings in `config/config.yaml`:

- `llm.profile` — switch model profile (`anthropic_default`, `openrouter_default`, etc.)
- `domain_categories` — add domains as arrays under each category name
- `keyword_categories` — keyword lists for fallback categorization

Override provider or model at runtime without editing config:

```bash
LLM_PROVIDER=anthropic LLM_MODEL=claude-sonnet-4-6 venv/bin/python src/processor.py '...'
```
