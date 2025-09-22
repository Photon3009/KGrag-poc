# AI Assisted Editorial Pipeline - Backend Service

This backend service provides data fetching capabilities for the AI-assisted editorial pipeline, specifically designed to gather data from various sources for building knowledge graphs and generating editorial content.

## Features

- **Multi-source Data Fetching**: Integrates with Yahoo Finance, Trading Economics, SGX, and BSE India
- **Knowledge Graph Ready**: Structures data for knowledge graph creation
- **RESTful API**: FastAPI-based API with comprehensive endpoints
- **Async Processing**: High-performance async data fetching
- **Error Handling**: Robust error handling and logging

## Data Sources

1. **Yahoo Finance API** - Stock indices & markets data
2. **Trading Economics** - Economic indicators and forecasts
3. **SGX Filings** - Singapore Exchange company announcements
4. **BSE India Filings** - Bombay Stock Exchange company announcements

## Installation

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Set up environment variables (optional):

```bash
export TRADING_ECONOMICS_API_KEY="your_api_key_here"
```

## Running the Service

```bash
python main.py
```

The service will start on `http://localhost:8000`

## API Documentation

Once running, visit `http://localhost:8000/docs` for interactive API documentation.

## Key Endpoints

### General

- `GET /` - Root endpoint
- `GET /health` - Health check
- `GET /sources` - Available data sources

### Topic Management

- `POST /topic` - Set current topic
- `POST /fetch/all` - Fetch data from all sources
- `POST /fetch/kg` - Fetch structured data for knowledge graph

### Individual Sources

- `GET /yahoo/markets` - Asian markets data
- `GET /yahoo/company/{symbol}` - Company data
- `GET /trading-economics/overview` - Economic overview
- `GET /sgx/announcements` - SGX announcements
- `GET /bse/announcements` - BSE announcements

## Usage Example

### Fetch All Data for a Topic

```python
import requests

# Set topic and fetch data
response = requests.post("http://localhost:8000/fetch/all", json={
    "topic": "Market, business and industry developments in Asian countries",
    "days": 7
})

data = response.json()
print(f"Fetched data for: {data['topic']}")
```

### Get Knowledge Graph Data

```python
# Get structured data for KG creation
response = requests.post("http://localhost:8000/fetch/kg", json={
    "topic": "Market, business and industry developments in Asian countries",
    "days": 7,
    "include_entities": True,
    "include_relationships": True,
    "include_facts": True
})

kg_data = response.json()
print(f"Entities: {len(kg_data['kg_data']['entities'])}")
print(f"Relationships: {len(kg_data['kg_data']['relationships'])}")
print(f"Facts: {len(kg_data['kg_data']['facts'])}")
```

### Get Individual Source Data

```python
# Get Yahoo Finance data
yahoo_response = requests.get("http://localhost:8000/yahoo/markets")
yahoo_data = yahoo_response.json()

# Get SGX announcements
sgx_response = requests.get("http://localhost:8000/sgx/announcements?days=7&limit=20")
sgx_data = sgx_response.json()
```

## Data Structure

The service returns structured data suitable for knowledge graph creation:

### Entities

- Companies with metadata (sector, industry, market cap)
- Countries with regional information
- Markets and indices

### Relationships

- Company-Country relationships
- Market-Company associations
- Economic indicator relationships

### Facts

- Market prices and changes
- Economic indicators
- Company announcements
- Financial metrics

## Configuration

### Trading Economics API

To use Trading Economics data, you need an API key:

```python
# Set API key via endpoint
requests.post("http://localhost:8000/trading-economics/api-key", data="your_api_key")
```

### Rate Limiting

The service includes built-in rate limiting and error handling for external APIs.

## Error Handling

All endpoints return structured error responses:

```json
{
  "error": "Error message",
  "timestamp": "2024-01-01T00:00:00"
}
```

## Logging

The service logs all operations and errors. Check the console output for detailed logs.

## Development

### Adding New Data Sources

1. Create a new service class in `services/`
2. Implement the required methods
3. Add to `DataOrchestrator`
4. Add API endpoints in `main.py`

### Testing

```bash
# Test individual endpoints
curl http://localhost:8000/health
curl http://localhost:8000/sources
```

## Production Considerations

1. **API Keys**: Store securely in environment variables
2. **Rate Limiting**: Implement proper rate limiting for external APIs
3. **Caching**: Add Redis or similar for caching frequently accessed data
4. **Database**: Store fetched data in a database for persistence
5. **Monitoring**: Add monitoring and alerting
6. **Security**: Configure CORS properly for production

## License

This project is part of the AI Assisted Editorial Pipeline.
