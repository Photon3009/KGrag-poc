# Automated Editorial Backend - Code Architecture Guide

## 🏗️ System Overview

The Automated Editorial system is a FastAPI-based backend that combines RSS feed processing, knowledge graph management, and AI-powered content generation for automated news article creation.

## 📊 System Architecture Flowchart

```mermaid
graph TB
    %% External Data Sources
    RSS[RSS Feeds] --> RSS_SERVICE[RSS Feed Service]
    WEB[Web Search] --> WEB_SERVICE[Web Search Service]

    %% Data Processing Layer
    RSS_SERVICE --> VECTOR_DB[(Vector Database<br/>ChromaDB/Pinecone)]
    RSS_SERVICE --> NEO4J[(Knowledge Graph<br/>Neo4j)]

    %% Core Services
    NEO4J --> NEO4J_SERVICE[Neo4j Service]
    VECTOR_DB --> VECTOR_SERVICE[Vector Store Service]

    %% AI Services
    OPENAI[OpenAI API] --> LLM_SERVICE[LLM Service]

    %% Main Application
    MAIN[main.py<br/>FastAPI App] --> DATA_ORCHESTRATOR[Data Orchestrator]
    DATA_ORCHESTRATOR --> RSS_SERVICE
    DATA_ORCHESTRATOR --> NEO4J_SERVICE
    DATA_ORCHESTRATOR --> WEB_SERVICE

    %% Manual Editorial Flow
    MAIN --> MANUAL_FLOW[Manual Editorial Flow]
    MANUAL_FLOW --> NARRATIVE_GEN[Narrative Generation]
    MANUAL_FLOW --> FACT_CHECK[Fact Checking]
    MANUAL_FLOW --> FEEDBACK[Feedback Processing]

    %% Automated Pipeline
    MAIN --> AUTO_PIPELINE[Automated Pipeline]
    AUTO_PIPELINE --> TOPIC_DISCOVERY[Topic Discovery Service]
    AUTO_PIPELINE --> DRAFT_GENERATOR[Auto Draft Generator]
    AUTO_PIPELINE --> ORCHESTRATOR[Pipeline Orchestrator]
    AUTO_PIPELINE --> SCHEDULER[Scheduler Service]
    AUTO_PIPELINE --> SLACK_PUB[Slack Publisher]

    %% Data Flow
    TOPIC_DISCOVERY --> VECTOR_DB
    DRAFT_GENERATOR --> NEO4J_SERVICE
    DRAFT_GENERATOR --> LLM_SERVICE
    ORCHESTRATOR --> TOPIC_DISCOVERY
    ORCHESTRATOR --> DRAFT_GENERATOR

    %% API Endpoints
    MAIN --> API_ENDPOINTS[API Endpoints]
    API_ENDPOINTS --> MANUAL_FLOW
    API_ENDPOINTS --> AUTO_PIPELINE
```

## 📁 Directory Structure

```
backend/
├── main.py                          # 🚀 Main FastAPI application
├── requirements.txt                 # 📦 Dependencies
├── .env                            # 🔐 Environment variables
├── services/                       # 🔧 Core Services
│   ├── rss_feed_service.py         # 📰 RSS feed processing
│   ├── neo4j_service.py            # 🕸️ Knowledge graph management
│   ├── web_search_service.py       # 🔍 Web search integration
│   └── data_orchestrator.py        # 🎯 Data coordination
├── automated_pipeline/             # 🤖 Automated Pipeline Module
│   ├── __init__.py
│   ├── api_endpoints.py            # 🌐 Pipeline API endpoints
│   ├── auto_pipeline_orchestrator.py # 🎭 Main pipeline coordinator
│   ├── topic_discovery_service.py  # 🔍 Topic discovery from RSS
│   ├── auto_draft_generator.py     # ✍️ AI draft generation
│   ├── scheduler_service.py        # ⏰ Job scheduling
│   └── slack_publisher.py          # 📤 Slack integration
└── utils/                          # 🛠️ Utility functions
    └── (helper modules)
```

## 🔧 Core Components

### 1. Main Application (`main.py`)

**Purpose**: Central FastAPI application that orchestrates all functionality

**Key Functions**:

- `generate_narrative_with_llm()`: Creates editorial content using AI
- `perform_fact_check()`: Validates content against knowledge graph
- `submit_feedback()`: Processes editor feedback and updates drafts
- `calculate_confidence_score()`: Scores content reliability

**API Endpoints**:

```python
POST /api/generate-narrative     # Generate editorial content
POST /api/submit-feedback        # Submit editor feedback
POST /api/fact-check            # Fact-check content
GET  /api/health                # Health check
```

### 2. Data Orchestrator (`services/data_orchestrator.py`)

**Purpose**: Coordinates data fetching from multiple sources

**Key Functions**:

- `fetch_all_data_for_topic()`: Aggregates RSS, KG, and web data
- `fetch_rss_data()`: Gets recent RSS articles
- `fetch_kg_data()`: Retrieves knowledge graph entities
- `fetch_web_data()`: Performs web searches

**Data Flow**:

```
Topic → RSS Articles + KG Entities + Web Results → Combined Context
```

### 3. RSS Feed Service (`services/rss_feed_service.py`)

**Purpose**: Processes RSS feeds and creates searchable content

**Key Functions**:

- `fetch_rss_feeds()`: Downloads RSS content
- `process_articles()`: Extracts and cleans article data
- `store_in_vector_db()`: Stores articles in vector database
- `search_articles()`: Semantic search through articles

**Data Processing**:

```
RSS XML → Article Extraction → Text Chunking → Vector Embeddings → Vector DB
```

### 4. Neo4j Service (`services/neo4j_service.py`)

**Purpose**: Manages knowledge graph storage and retrieval

**Key Functions**:

- `add_graph_documents()`: Stores graph data in Neo4j
- `search_entities()`: Finds relevant entities
- `graph_retrieve()`: Retrieves entity relationships
- `get_graph_statistics()`: Provides KG metrics

**Graph Structure**:

```
Entities: {id, type, properties}
Relationships: {source, target, type, properties}
```

### 5. Automated Pipeline Module

#### A. Pipeline Orchestrator (`auto_pipeline_orchestrator.py`)

**Purpose**: Coordinates the entire automated pipeline

**Pipeline Steps**:

1. **Topic Discovery**: Find trending topics from RSS data
2. **Draft Generation**: Create editorial content for each topic
3. **Fact Checking**: Validate content against knowledge graph
4. **Result Compilation**: Aggregate and score results

**Key Functions**:

- `run_automated_pipeline()`: Executes full pipeline
- `prepare_new_run()`: Initializes new pipeline run
- `get_pipeline_status()`: Returns current status

#### B. Topic Discovery Service (`topic_discovery_service.py`)

**Purpose**: Identifies trending topics from RSS articles

**Process**:

```
RSS Articles → Vector Search → Topic Clustering → LLM Analysis → Ranked Topics
```

**Key Functions**:

- `discover_trending_topics()`: Main topic discovery
- `_get_recent_vector_chunks()`: Fetches recent articles
- `_analyze_chunks_for_topics()`: AI-powered topic extraction

#### C. Auto Draft Generator (`auto_draft_generator.py`)

**Purpose**: Generates editorial drafts using AI

**Process**:

```
Topic + RSS Context + KG Context → LLM Prompt → Draft Content → Confidence Scoring
```

**Key Functions**:

- `generate_drafts_for_topics()`: Creates drafts for multiple topics
- `_generate_draft_content()`: AI content generation
- `enhance_draft_with_fact_checking()`: Adds fact-check results
- `_calculate_confidence_score()`: Scores draft reliability

#### D. Scheduler Service (`scheduler_service.py`)

**Purpose**: Manages scheduled pipeline executions

**Features**:

- One-time scheduled runs
- Daily recurring jobs
- Job status tracking
- Automatic cleanup

**Key Functions**:

- `schedule_one_time()`: Schedule single execution
- `schedule_daily()`: Schedule recurring job
- `cancel_job()`: Cancel scheduled job
- `get_scheduled_jobs()`: List all jobs

#### E. Slack Publisher (`slack_publisher.py`)

**Purpose**: Publishes generated content to Slack

**Features**:

- Channel creation
- Message formatting
- Error handling
- OAuth integration

### 6. API Endpoints (`automated_pipeline/api_endpoints.py`)

**Purpose**: Exposes automated pipeline functionality via REST API

**Endpoints**:

```python
POST /api/automated/start              # Start pipeline
GET  /api/automated/pipeline-status    # Get status
GET  /api/automated/drafts             # Get generated drafts
POST /api/automated/publish            # Publish to Slack
POST /api/automated/schedule/one-time  # Schedule one-time run
POST /api/automated/schedule/daily     # Schedule daily run
GET  /api/automated/schedule/jobs      # List scheduled jobs
DELETE /api/automated/schedule/jobs/{id} # Cancel job
```

## 🔄 Data Flow Patterns

### Manual Editorial Flow

```mermaid
sequenceDiagram
    participant User
    participant API
    participant DataOrchestrator
    participant LLM
    participant Neo4j

    User->>API: Submit topic + context
    API->>DataOrchestrator: Fetch relevant data
    DataOrchestrator->>Neo4j: Get KG entities
    DataOrchestrator->>API: Return combined context
    API->>LLM: Generate narrative
    LLM->>API: Return draft content
    API->>User: Return generated draft

    User->>API: Submit feedback
    API->>LLM: Update narrative with feedback
    LLM->>API: Return updated draft
    API->>User: Return revised content
```

### Automated Pipeline Flow

```mermaid
sequenceDiagram
    participant Scheduler
    participant Orchestrator
    participant TopicDiscovery
    participant DraftGenerator
    participant SlackPublisher

    Scheduler->>Orchestrator: Trigger pipeline
    Orchestrator->>TopicDiscovery: Discover topics
    TopicDiscovery->>Orchestrator: Return trending topics
    Orchestrator->>DraftGenerator: Generate drafts
    DraftGenerator->>Orchestrator: Return generated content
    Orchestrator->>SlackPublisher: Publish to Slack
    SlackPublisher->>Orchestrator: Confirm publication
    Orchestrator->>Scheduler: Pipeline complete
```

## 🗄️ Data Models

### Draft Structure

```python
{
    "id": "uuid",
    "topic": "string",
    "content": "string",
    "confidence_score": "float",
    "source_articles": [{"title", "source", "created_at"}],
    "context_summary": {
        "rss_articles": "int",
        "kg_nodes": "int",
        "unique_sources": "int"
    },
    "fact_check_result": {
        "has_kg_data": "bool",
        "discrepancies": [{"claim", "kg_value", "kg_source", "confidence"}],
        "kg_context": "string"
    },
    "created_at": "datetime",
    "status": "string"
}
```

### Pipeline Status

```python
{
    "status": "idle|running|completed|failed",
    "current_step": "string",
    "progress": "int",
    "start_time": "datetime",
    "end_time": "datetime",
    "errors": ["string"],
    "results": {
        "discovered_topics": [Topic],
        "generated_drafts": [Draft],
        "fact_checked_drafts": [Draft],
        "statistics": {...}
    }
}
```

## 🔧 Configuration

### Environment Variables

```bash
# Database
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=password

# Vector Database
PINECONE_API_KEY=your_key
PINECONE_ENVIRONMENT=your_env
CHROMA_PERSIST_DIRECTORY=./chroma_db

# AI Services
OPENAI_API_KEY=your_key

# Slack
SLACK_BOT_TOKEN=xoxb-your-token

# RSS Feeds
RSS_FEEDS_URLS=url1,url2,url3
```

## 🚀 Key Features

### 1. **Dual Mode Operation**

- **Manual Mode**: Editor-driven content creation with feedback loops
- **Automated Mode**: Fully automated pipeline with scheduling

### 2. **Multi-Source Data Integration**

- RSS feeds for current events
- Knowledge graph for structured data
- Web search for additional context

### 3. **AI-Powered Content Generation**

- GPT-3.5 for narrative generation
- Semantic search for relevant content
- Confidence scoring for quality assessment

### 4. **Fact-Checking Integration**

- Knowledge graph validation
- Discrepancy detection
- Confidence adjustment based on verification

### 5. **Scheduling & Automation**

- One-time and recurring job scheduling
- Real-time status monitoring
- Automatic Slack publishing

### 6. **Robust Error Handling**

- Graceful degradation
- Comprehensive logging
- Fallback mechanisms

## 🔍 Debugging & Monitoring

### Logging Levels

- **INFO**: Normal operations
- **WARNING**: Non-critical issues
- **ERROR**: Critical failures
- **DEBUG**: Detailed debugging info

### Key Debug Endpoints

```python
GET /api/automated/debug              # Pipeline state inspection
GET /api/health                      # System health check
```

### Common Debug Patterns

1. **Check pipeline status**: Monitor `pipeline_status` object
2. **Verify data sources**: Check RSS, KG, and vector DB connectivity
3. **Review LLM responses**: Examine generated content quality
4. **Monitor scheduled jobs**: Track job execution and status

## 🛠️ Development Guidelines

### Adding New Features

1. **Identify the appropriate service layer**
2. **Follow existing patterns for API endpoints**
3. **Add comprehensive error handling**
4. **Include logging and monitoring**
5. **Update this documentation**

### Code Organization Principles

- **Single Responsibility**: Each service has one clear purpose
- **Dependency Injection**: Services are loosely coupled
- **Error Handling**: Graceful failure with meaningful messages
- **Logging**: Comprehensive operation tracking
- **Testing**: Unit tests for critical functions

### Performance Considerations

- **Async Operations**: Use async/await for I/O operations
- **Caching**: Cache frequently accessed data
- **Batch Processing**: Process multiple items together
- **Resource Management**: Proper cleanup of connections

This architecture provides a scalable, maintainable foundation for automated editorial content generation with robust error handling and monitoring capabilities.
