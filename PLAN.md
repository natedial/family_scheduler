# School Email Parser - Implementation Plan

## Project Status: Phase 1 Complete (Untested)

**Last Updated:** 2024-12-22

---

## What's Built

### Core Pipeline (Phase 1)
- [x] Project structure and configuration
- [x] Gmail IMAP email fetching with attachment extraction
- [x] HTML content extraction (BeautifulSoup)
- [x] PDF parsing via LlamaParse
- [x] LLM analysis and classification
- [x] Telegram notifications (one-way)
- [x] SQLite database for tracking
- [x] Main orchestrator with APScheduler

### Files Created
```
family_scheduler/
├── config/
│   ├── config.yaml           # Main configuration
│   └── credentials/          # API keys (gitignored)
├── src/
│   ├── __init__.py
│   ├── main.py               # Entry point & scheduler
│   ├── email_fetcher.py      # Gmail IMAP + attachments
│   ├── content_extractor.py  # HTML + PDF parsing
│   ├── analyzer.py           # LLM integration
│   ├── telegram_bot.py       # Notifications
│   └── database.py           # SQLite tracking
├── data/                     # SQLite database (created)
├── logs/                     # Log files (created)
├── venv/                     # Python virtual environment (created)
├── requirements.txt
├── .env.example
├── .env                      # Needs credentials filled in
├── .gitignore
└── run.sh
```

---

## Resume Checklist

### Before Testing
1. Fill in `.env` with credentials:
   - `EMAIL_ADDRESS` - Gmail address
   - `EMAIL_APP_PASSWORD` - Gmail App Password (Google Account > Security > App passwords)
   - `ANTHROPIC_API_KEY` - Anthropic API key
   - `OPENAI_API_KEY` - OpenAI API key (optional, if using OpenAI)
   - `OPENROUTER_API_KEY` - OpenRouter API key (optional, if using OpenRouter)
   - `TELEGRAM_BOT_TOKEN` - Create via @BotFather
   - `TELEGRAM_CHAT_ID` - Get via @userinfobot
   - `LLAMA_CLOUD_API_KEY` - From cloud.llamaindex.ai (optional)

2. Update `config/config.yaml` with your school domains and preferred LLM profile:
   ```yaml
   domain_categories:
     school:
       - "yourschool.org"
       - "notifications.yourschool.org"

   llm:
     profile: "openrouter_fast"
   ```

3. Test run:
   ```bash
   cd /Users/ndial/dev/family_scheduler
   source venv/bin/activate
   python src/main.py --once
   ```

---

## Remaining Phases

### Phase 2: Google Calendar Integration
- [ ] Google Calendar OAuth setup
- [ ] Event creation from analyzed emails
- [ ] Duplicate detection
- [ ] Conflict checking

### Phase 3: Interactive Features
- [ ] Telegram bot commands (/status, /upcoming, /settings)
- [ ] Uncertainty queries with inline buttons
- [ ] Daily digest at configurable time
- [ ] Feedback loop for improving classification

### Phase 4: SignUpGenius Auto-booking
- [ ] Parse SignUpGenius pages for available slots
- [ ] Check calendar availability
- [ ] Propose slots via Telegram or auto-book

### Phase 5: Raspberry Pi Deployment
- [ ] Systemd service for auto-start
- [ ] Logging to /var/log/school_email_parser/
- [ ] SQLite database in /var/lib/school_email_parser/

---

## Architecture

```
┌─────────────┐    ┌──────────────┐    ┌─────────────┐
│   Gmail     │───▶│  Processor   │───▶│   Google    │
│   (IMAP)    │    │    (LLM)     │    │   Calendar  │
└─────────────┘    └──────┬───────┘    └─────────────┘
                         │
                   ┌─────┴─────┐
                   │ LlamaParse │
                   │   (PDFs)   │
                   └─────┬─────┘
                         │
                         ▼
                  ┌──────────────┐
                  │   Telegram   │
                  │     Bot      │
                  └──────────────┘
```

---

## Dependencies
- anthropic - Anthropic API
- openai - OpenAI and OpenRouter-compatible client
- python-telegram-bot - Telegram integration
- beautifulsoup4 + lxml - HTML parsing
- llama-parse - PDF parsing
- httpx - HTTP client
- pyyaml - Configuration
- apscheduler - Task scheduling
- python-dotenv - Environment variables
