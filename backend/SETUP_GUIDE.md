# Knowledge Graph Pipeline Setup Guide

## 🚀 Complete AI Editorial Pipeline with Knowledge Graph

This guide will help you set up the complete Knowledge Graph pipeline for your AI Editorial system.

## 📋 Prerequisites

1. **Python 3.8+**
2. **Node.js 16+**
3. **Neo4j Database** (Docker or local installation)
4. **OpenAI API Key**

## 🛠️ Backend Setup

### 1. Install Dependencies

```bash
cd backend
pip install -r requirements.txt
```

### 2. Environment Configuration

Create a `.env` file in the backend directory:

```env
# OpenAI API Configuration
OPENAI_API_KEY=your_openai_api_key_here

# Neo4j Database Configuration
NEO4J_URI=bolt://localhost:7687
NEO4J_USERNAME=neo4j
NEO4J_PASSWORD=your_neo4j_password_here

# Optional: Trading Economics API (if you have a paid account)
TRADING_ECONOMICS_API_KEY=your_trading_economics_api_key_here
```

### 3. Start Neo4j Database

**Option A: Using Docker**

```bash
docker run \
    --name neo4j \
    -p7474:7474 -p7687:7687 \
    -d \
    -v $HOME/neo4j/data:/data \
    -v $HOME/neo4j/logs:/logs \
    -v $HOME/neo4j/import:/var/lib/neo4j/import \
    -v $HOME/neo4j/plugins:/plugins \
    --env NEO4J_AUTH=neo4j/your_password \
    neo4j:latest
```

**Option B: Local Installation**

- Download Neo4j Desktop or Community Edition
- Start the database
- Set username: `neo4j` and your chosen password

### 4. Start Backend Server

```bash
cd backend
python main.py
```

The API will be available at `http://localhost:8000`

## 🎨 Frontend Setup

### 1. Install Dependencies

```bash
cd frontend
npm install
```

### 2. Start Development Server

```bash
npm run dev
```

The UI will be available at `http://localhost:3000`

## 🔄 Knowledge Graph Pipeline

### Pipeline Steps

1. **Data Fetching** - Collect data from Yahoo Finance, GDELT, and Trading Economics
2. **Data Chunking** - Split data into manageable chunks using LangChain
3. **LLM Transformation** - Convert chunks to graph documents using OpenAI
4. **Neo4j Storage** - Store entities and relationships in the knowledge graph
5. **Index Setup** - Create indexes for better query performance

### API Endpoints

#### Pipeline Management

- `POST /kg/pipeline/run` - Run complete pipeline
- `GET /kg/pipeline/status` - Get pipeline status
- `GET /kg/statistics` - Get graph statistics
- `DELETE /kg/clear` - Clear entire graph

#### Graph Operations

- `GET /kg/search?query=...` - Search entities
- `GET /kg/topic-analysis/{topic}` - Analyze topic
- `GET /kg/entity/{id}/relationships` - Get entity relationships

#### Data Sources

- `GET /yahoo/markets` - Yahoo Finance data
- `GET /gdelt/topics` - GDELT news data
- `GET /trading-economics/overview` - Trading Economics data

## 🎯 Usage

### 1. Start the Pipeline

1. Open the UI at `http://localhost:3000`
2. Go to the "Pipeline" tab
3. Click "Run Pipeline" to start the complete process
4. Monitor progress in real-time

### 2. Explore the Knowledge Graph

1. **Search**: Use the search interface to find entities
2. **Statistics**: View graph statistics and metrics
3. **Topic Analysis**: Analyze specific topics and their relationships
4. **Data Sources**: Monitor data source status

### 3. Custom Topics

You can run the pipeline with custom topics:

```bash
curl -X POST "http://localhost:8000/kg/pipeline/run" \
  -H "Content-Type: application/json" \
  -d '{"topic": "Your custom topic", "days": 7}'
```

## 📊 Data Structure

### Entity Types

**Financial Entities:**

- Market, Company, Index, Country, Sector, Industry
- Price, Volume, MarketCap, PERatio, Change

**News Entities:**

- NewsArticle, Topic, Domain, Event
- Date, Title, URL, Language

**Economic Entities:**

- Commodity, Bond, Currency, EconomicIndicator
- Value, Unit, Category

### Relationship Types

- `located_in`, `trades_on`, `belongs_to`
- `has_price`, `has_volume`, `has_market_cap`
- `published_by`, `about_topic`, `from_country`
- `has_value`, `measured_in`, `categorized_as`
- `affects`, `influences`, `correlates_with`

## 🔧 Troubleshooting

### Common Issues

1. **Neo4j Connection Failed**

   - Check if Neo4j is running
   - Verify connection details in `.env`
   - Ensure firewall allows port 7687

2. **OpenAI API Errors**

   - Verify API key is correct
   - Check API quota and billing
   - Ensure internet connectivity

3. **Data Source Errors**
   - Check internet connectivity
   - Verify API endpoints are accessible
   - Some sources may have rate limits

### Logs

Check backend logs for detailed error information:

```bash
cd backend
python main.py
```

## 🚀 Next Steps

1. **Customize Entity Types**: Modify entity extraction in `llm_graph_transformer.py`
2. **Add More Data Sources**: Extend the data orchestrator
3. **Advanced Queries**: Use Neo4j Browser for complex graph queries
4. **Narrative Generation**: Use the KG data with LLM for content generation

## 📈 Performance Tips

1. **Batch Processing**: Process data in smaller batches for large datasets
2. **Indexing**: Ensure proper indexes are created for your query patterns
3. **Memory Management**: Monitor memory usage during large pipeline runs
4. **API Limits**: Respect rate limits for external APIs

## 🎉 You're Ready!

Your AI Editorial Knowledge Graph pipeline is now ready to:

- Collect data from multiple sources
- Build a comprehensive knowledge graph
- Provide insights for narrative generation
- Support human editors in the loop

Happy building! 🚀

