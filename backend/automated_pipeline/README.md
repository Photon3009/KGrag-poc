# Automated Editorial Pipeline

This module provides an automated pipeline that discovers trending topics from your database, generates editorial drafts, and performs fact-checking on each draft.

## Features

### 🤖 Automated Topic Discovery

- Analyzes recent vector chunks in the database
- Uses LLM to identify the most trending and newsworthy topics
- Scores topics based on relevance, recency, and newsworthiness
- Returns the top 3 topics with detailed metadata

### 📝 Automated Draft Generation

- Generates comprehensive editorial drafts for discovered topics
- Uses RSS articles and Knowledge Graph data as sources
- Implements confidence scoring based on source quality and content
- Follows the same quality standards as manual draft generation

### 🔍 Automated Fact-Checking

- Performs fact-checking on each generated draft
- Uses Knowledge Graph data to verify claims
- Adjusts confidence scores based on fact-check results
- Provides detailed discrepancy reports

### 📊 Real-time Pipeline Monitoring

- Live progress tracking with status updates
- Detailed statistics and performance metrics
- Error handling and recovery
- Pipeline control (start/stop functionality)

## Architecture

### Backend Components

1. **TopicDiscoveryService** (`topic_discovery_service.py`)

   - Discovers trending topics from vector chunks
   - Analyzes content relevance and recency
   - Provides topic scoring and metadata

2. **AutoDraftGenerator** (`auto_draft_generator.py`)

   - Generates editorial drafts for discovered topics
   - Implements confidence scoring algorithms
   - Integrates with fact-checking system

3. **AutoPipelineOrchestrator** (`auto_pipeline_orchestrator.py`)

   - Coordinates the entire automated pipeline
   - Manages pipeline status and progress
   - Handles error recovery and statistics

4. **API Endpoints** (`api_endpoints.py`)
   - RESTful API for pipeline control
   - Real-time status monitoring
   - Draft retrieval and management

### Frontend Components

1. **AutomatedPipeline** (`AutomatedPipeline.tsx`)
   - Complete UI for pipeline control
   - Real-time progress monitoring
   - Draft visualization and management
   - Fact-check results display

## API Endpoints

### Pipeline Control

- `POST /api/automated/start-pipeline` - Start the automated pipeline
- `POST /api/automated/stop-pipeline` - Stop the running pipeline
- `GET /api/automated/pipeline-status` - Get current pipeline status

### Draft Management

- `GET /api/automated/drafts` - Get all generated drafts
- `GET /api/automated/drafts/{draft_id}` - Get specific draft by ID
- `GET /api/automated/summary` - Get pipeline summary

### Monitoring

- `GET /api/automated/health` - Health check
- `GET /api/automated/topics` - Get discovered topics
- `GET /api/automated/statistics` - Get detailed statistics

## Usage

### Starting the Pipeline

1. Navigate to the "🤖 Automated Pipeline" tab in the frontend
2. Click "🚀 Start Automated Pipeline"
3. Monitor progress in real-time
4. View generated drafts and fact-check results

### Pipeline Process

1. **Topic Discovery**: Analyzes recent vector chunks to find trending topics
2. **Draft Generation**: Creates editorial drafts for each discovered topic
3. **Fact-Checking**: Verifies claims against Knowledge Graph data
4. **Results**: Displays drafts with confidence scores and fact-check results

## Configuration

### Pipeline Settings

- `max_topics`: Maximum number of topics to discover (default: 3)
- Confidence scoring weights:
  - Relevance: 40%
  - Recency: 30%
  - Newsworthiness: 30%

### Quality Thresholds

- Minimum similarity score: 0.3
- Optimal draft length: 600-1200 words
- High confidence threshold: 80%

## Integration

The automated pipeline is fully integrated with existing systems:

- Uses the same RSS feed data
- Leverages Knowledge Graph for fact-checking
- Follows the same editorial standards
- Maintains compatibility with existing workflows

## Error Handling

- Graceful degradation if components fail
- Detailed error reporting
- Pipeline recovery mechanisms
- Fallback to manual processes if needed

## Performance

- Asynchronous processing for better performance
- Background task execution
- Real-time status updates
- Efficient resource utilization

## Future Enhancements

- Custom topic discovery criteria
- Advanced confidence scoring algorithms
- Multi-language support
- Integration with external news APIs
- Automated publishing workflows

