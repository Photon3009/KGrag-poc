# Automated Pipeline V2 - RSS Article Picker

## Overview

Automated Pipeline V2 is a streamlined system that automatically picks one article from RSS feeds and posts it to Slack three times daily, ensuring no article repetition.

## Features

- **OPML Feed Parsing**: Parses RSS feeds from OPML files
- **Article Selection**: Picks one random article from available feeds
- **Repetition Prevention**: Tracks used articles to avoid duplicates
- **Slack Integration**: Posts articles to Slack with rich formatting
- **Scheduling**: Runs 3 times daily (9 AM, 2 PM, 6 PM UTC)
- **Category Filtering**: Option to pick articles from specific categories

## Architecture

```
OPML File → RSS Feeds → Article Picker → Slack Publisher
     ↓           ↓            ↓              ↓
  Feed URLs → Articles → Random Selection → Slack Post
```

## Components

### 1. OPML Parser (`opml_parser.py`)

- Parses OPML files to extract RSS feed URLs
- Supports nested categories
- Validates feed accessibility

### 2. Article Picker (`article_picker.py`)

- Fetches articles from RSS feeds
- Prevents article repetition using JSON tracking
- Supports category-based filtering
- Cleans up old usage data

### 3. Slack Publisher V2 (`slack_publisher_v2.py`)

- Posts articles to Slack with rich formatting
- Uses Slack Block Kit for better presentation
- Handles channel creation and management

### 4. Pipeline Orchestrator V2 (`pipeline_orchestrator_v2.py`)

- Coordinates the entire pipeline
- Manages pipeline status and results
- Provides statistics and debugging info

### 5. Scheduler Service V2 (`scheduler_service_v2.py`)

- Manages scheduled runs (3 times daily)
- Supports one-time and recurring schedules
- Tracks job status and execution

### 6. API Endpoints V2 (`api_endpoints_v2.py`)

- REST API for pipeline control
- Manual run triggers
- Schedule management
- Status monitoring

## API Endpoints

### Pipeline Control

- `GET /api/automated-v2/status` - Get pipeline status
- `POST /api/automated-v2/run` - Run pipeline manually
- `POST /api/automated-v2/test` - Test pipeline without posting

### Scheduling

- `POST /api/automated-v2/schedule/daily` - Schedule daily runs
- `POST /api/automated-v2/schedule/one-time` - Schedule one-time run
- `GET /api/automated-v2/schedule/jobs` - List scheduled jobs
- `DELETE /api/automated-v2/schedule/jobs/{job_id}` - Cancel job

### Feed Management

- `GET /api/automated-v2/feeds` - Get RSS feeds info
- `GET /api/automated-v2/feeds/validate` - Validate all feeds
- `GET /api/automated-v2/usage-stats` - Get usage statistics

### Publishing

- `POST /api/automated-v2/publish` - Publish to Slack

## Configuration

### Environment Variables

```bash
SLACK_BOT_TOKEN=xoxb-your-slack-bot-token
```

### OPML File

The system uses the OPML file at: `c:\Users\acer\Downloads\tech_news_starter_feeds.opml`

This file contains 20+ RSS feeds from:

- General Tech (TechCrunch, The Verge, Ars Technica, etc.)
- Developer/Programming (Hacker News, GitHub, Microsoft DevBlogs, etc.)
- AI/Company Blogs (Google, NVIDIA)
- Cloud/Infrastructure (AWS, Google Cloud, Azure)
- Security (Krebs on Security, BleepingComputer, etc.)

## Usage

### 1. Start Daily Schedule

```bash
curl -X POST http://localhost:8000/api/automated-v2/schedule/start-daily
```

### 2. Run Manually

```bash
curl -X POST http://localhost:8000/api/automated-v2/run \
  -H "Content-Type: application/json" \
  -d '{"category": "General Tech", "auto_publish": true}'
```

### 3. Check Status

```bash
curl http://localhost:8000/api/automated-v2/status
```

### 4. View Scheduled Jobs

```bash
curl http://localhost:8000/api/automated-v2/schedule/jobs
```

## Default Schedule

The pipeline runs automatically 3 times daily:

- **9:00 AM UTC** - Morning tech news
- **2:00 PM UTC** - Afternoon updates
- **6:00 PM UTC** - Evening roundup

## Article Selection Process

1. **Fetch Articles**: Retrieves latest articles from all RSS feeds
2. **Filter Used**: Removes articles that have been posted before
3. **Random Selection**: Picks one article randomly from available articles
4. **Mark as Used**: Records the selected article to prevent repetition
5. **Post to Slack**: Publishes the article with rich formatting

## Repetition Prevention

- Tracks used articles in `used_articles.json`
- Organizes by date for easy cleanup
- Automatically removes articles older than 7 days
- Resets if all articles have been used

## Slack Formatting

Articles are posted with:

- **Header**: "📰 Daily Tech News"
- **Title**: Clickable link to the article
- **Source**: RSS feed name
- **Summary**: Article excerpt (if available)
- **Footer**: Timestamp and bot identifier

## Monitoring

### Pipeline Status

```json
{
  "status": "completed",
  "current_step": null,
  "progress": 100,
  "results": {
    "selected_article": {...},
    "slack_post_result": {...},
    "feeds_processed": 20
  }
}
```

### Usage Statistics

```json
{
  "total_articles_used": 45,
  "days_with_articles": 15,
  "average_articles_per_day": 3.0
}
```

## Testing

Run the test script to verify functionality:

```bash
cd backend
python test_pipeline_v2.py
```

## Error Handling

- **Feed Parsing Errors**: Logged and skipped
- **Slack API Errors**: Retried with fallback formatting
- **Scheduling Errors**: Jobs marked as failed with error details
- **Article Selection**: Falls back to all articles if none unused

## Performance

- **Concurrent Feed Fetching**: All RSS feeds processed in parallel
- **Efficient Storage**: JSON-based article tracking
- **Minimal API Calls**: Only posts when articles are selected
- **Fast Execution**: Typically completes in 10-30 seconds

## Differences from Pipeline V1

| Feature          | Pipeline V1               | Pipeline V2             |
| ---------------- | ------------------------- | ----------------------- |
| **Purpose**      | Generate editorial drafts | Pick and post articles  |
| **Data Source**  | RSS + Knowledge Graph     | RSS feeds only          |
| **Output**       | 3 generated articles      | 1 selected article      |
| **Frequency**    | Manual/Scheduled          | 3 times daily           |
| **Complexity**   | High (AI generation)      | Low (article selection) |
| **Dependencies** | Neo4j, Vector DB          | RSS feeds only          |

## Troubleshooting

### Common Issues

1. **No Articles Found**

   - Check RSS feed URLs in OPML file
   - Verify internet connectivity
   - Check feed validation endpoint

2. **Slack Posting Failed**

   - Verify `SLACK_BOT_TOKEN` environment variable
   - Check bot permissions in Slack workspace
   - Ensure channel exists or can be created

3. **Scheduling Issues**
   - Check scheduler status endpoint
   - Verify timezone settings
   - Review job execution logs

### Debug Commands

```bash
# Test pipeline without posting
curl -X POST http://localhost:8000/api/automated-v2/test

# Validate all RSS feeds
curl http://localhost:8000/api/automated-v2/feeds/validate

# Get detailed debug info
curl http://localhost:8000/api/automated-v2/debug
```

## Future Enhancements

- **Article Quality Scoring**: Rate articles by engagement metrics
- **Category Preferences**: Weight certain categories higher
- **Multi-Channel Support**: Post to different Slack channels
- **Content Filtering**: Filter articles by keywords or topics
- **Analytics Dashboard**: Track posting performance and engagement
