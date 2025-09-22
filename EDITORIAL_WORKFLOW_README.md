# AI Editorial Assistant - Editorial Workflow

This is a simplified AI Editorial Assistant that focuses on the core editorial workflow: topic input, LLM narrative generation, and editor feedback loop.

## Features

- **Topic Input**: Enter any topic for editorial content generation
- **LLM Narrative Generation**: AI generates comprehensive narratives based on the topic and relevant data
- **Editor Feedback Loop**: Editors can provide feedback and iterate on drafts until approval
- **Version Control**: Track multiple versions of drafts with feedback history

## Architecture

### Frontend (Next.js)

- **EditorialWorkflow Component**: Main UI for the editorial workflow
- Simple, clean interface with topic input, draft display, and feedback system
- Real-time updates and error handling

### Backend (FastAPI)

- **Narrative Generation API**: `/api/generate-narrative` - Creates initial drafts
- **Feedback API**: `/api/submit-feedback` - Processes editor feedback and updates drafts
- **Draft Management**: `/api/draft/{id}` and `/api/drafts` - Retrieve and list drafts
- **Approval API**: `/api/draft/{id}/approve` - Approve final drafts

## Workflow

1. **Topic Input**: Editor enters a topic in the UI
2. **Data Collection**: System fetches relevant data from various sources (Yahoo Finance, GDELT, Trading Economics)
3. **Narrative Generation**: LLM generates a comprehensive narrative based on the topic and data
4. **Review**: Editor reviews the generated narrative
5. **Feedback**: Editor provides feedback for improvements
6. **Iteration**: System generates updated narrative based on feedback
7. **Approval**: Editor approves the final version

## Setup

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

## API Endpoints

### Generate Narrative

```
POST /api/generate-narrative
{
  "topic": "string"
}
```

### Submit Feedback

```
POST /api/submit-feedback
{
  "draft_id": "string",
  "feedback": "string",
  "version": number
}
```

### Get Draft

```
GET /api/draft/{draft_id}
```

### List Drafts

```
GET /api/drafts
```

### Approve Draft

```
POST /api/draft/{draft_id}/approve
```

## Data Sources

The system integrates with multiple data sources to provide context for narrative generation:

- **Yahoo Finance**: Market data, company information, indices
- **GDELT**: News articles and global events
- **Trading Economics**: Economic indicators and market overview

## LLM Integration

The system uses OpenAI's GPT models through LangChain for:

- Initial narrative generation
- Feedback-based content updates
- Professional editorial writing style

## Storage

Currently uses in-memory storage for drafts. In production, this should be replaced with a proper database (PostgreSQL, MongoDB, etc.).

## Future Enhancements

- Database integration for persistent storage
- User authentication and role management
- Advanced LLM models and fine-tuning
- Real-time collaboration features
- Export capabilities (PDF, Word, etc.)
- Analytics and performance metrics
