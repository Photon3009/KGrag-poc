"""
LLM Graph Transformer Service for converting text chunks to graph documents
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
import logging
import json
import os
from langchain_tavily import TavilySearch
from dotenv import load_dotenv
from langchain.agents import initialize_agent, AgentType, Tool
from langchain.schema import Document
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.schema.output_parser import StrOutputParser
from langchain_community.graphs.graph_document import GraphDocument, Node, Relationship

load_dotenv()

logger = logging.getLogger(__name__)


class LLMGraphTransformer:
    """Service for transforming text chunks into graph documents using LLM"""

    def __init__(self, model_name: str = "gpt-3.5-turbo", temperature: float = 0.0):
        self.model_name = model_name
        self.temperature = temperature

        # Initialize LLM
        self.llm = ChatOpenAI(
            model=model_name,
            temperature=temperature,
            api_key=os.getenv("OPENAI_API_KEY"),
        )

        # 🔹 Initialize Tavily search
        self.tavily_tool = TavilySearch(
            max_results=5,
            topic="general",
            include_answer=True,
            include_raw_content=False,
            tavily_api_key=os.getenv("TAVILY_API_KEY"),
        )

        # 🔹 Register tools
        tools = [
            Tool(
                name="web_search",
                func=self.tavily_tool.run,
                description="Useful for answering questions about current events or anything requiring web search.",
            )
        ]

        # 🔹 Wrap LLM in an agent that can use tools
        self.agent = initialize_agent(
            tools=tools,
            llm=self.llm,
            agent=AgentType.OPENAI_FUNCTIONS,
            verbose=True,
        )

        # Define entity types for different data sources
        self.entity_types = {
            "yahoo_finance": {
                "primary_entities": [
                    "Market",
                    "Company",
                    "Index",
                    "Country",
                    "Sector",
                    "Industry",
                ],
                "secondary_entities": [
                    "Price",
                    "Volume",
                    "MarketCap",
                    "PERatio",
                    "Change",
                ],
            },
            "gdelt": {
                "primary_entities": [
                    "NewsArticle",
                    "Topic",
                    "Domain",
                    "Country",
                    "Event",
                ],
                "secondary_entities": ["Date", "Title", "URL", "Language"],
            },
            "trading_economics": {
                "primary_entities": [
                    "Commodity",
                    "Bond",
                    "Currency",
                    "Country",
                    "EconomicIndicator",
                ],
                "secondary_entities": ["Price", "Change", "Value", "Unit", "Category"],
            },
        }

        # Define relationship types
        self.relationship_types = [
            "located_in",
            "trades_on",
            "belongs_to",
            "has_price",
            "has_volume",
            "has_market_cap",
            "has_pe_ratio",
            "has_change",
            "published_by",
            "about_topic",
            "from_country",
            "has_value",
            "measured_in",
            "categorized_as",
            "affects",
            "influences",
            "correlates_with",
        ]

    def transform_to_graph_documents(
        self, documents: List[Document]
    ) -> List[GraphDocument]:
        """Transform a list of documents into graph documents"""
        graph_documents = []

        for doc in documents:
            try:
                graph_doc = self._transform_single_document(doc)
                if graph_doc:
                    graph_documents.append(graph_doc)
            except Exception as e:
                logger.error(f"Error transforming document: {str(e)}")
                continue

        return graph_documents

    def _transform_single_document(self, document: Document) -> Optional[GraphDocument]:
        """Transform a single document into a graph document"""
        try:
            # Get source type from metadata
            source = document.metadata.get("source", "unknown")
            chunk_type = document.metadata.get("chunk_type", "unknown")

            # Create specific prompt based on data type
            prompt = self._create_prompt_for_data_type(source, chunk_type)

            # Create the chain
            chain = prompt | self.llm | StrOutputParser()

            # Get the response
            response = chain.invoke(
                {
                    "text": document.page_content,
                    "metadata": json.dumps(document.metadata, indent=2),
                }
            )

            # Parse the response into graph document
            graph_doc = self._parse_response_to_graph_document(
                response, document.metadata, document
            )

            return graph_doc

        except Exception as e:
            logger.error(f"Error transforming single document: {str(e)}")
            return None

    def _create_prompt_for_data_type(
        self, source: str, chunk_type: str
    ) -> ChatPromptTemplate:
        """Create a specific prompt based on the data type"""

        if source == "yahoo_finance":
            return self._create_yahoo_finance_prompt()
        elif source == "gdelt":
            return self._create_gdelt_prompt()
        elif source == "trading_economics":
            return self._create_trading_economics_prompt()
        else:
            return self._create_generic_prompt()

    def _create_yahoo_finance_prompt(self) -> ChatPromptTemplate:
        """Create prompt for Yahoo Finance data"""
        template = """
You are an expert at extracting structured information from financial market data to build a knowledge graph.

Extract entities and relationships from the following Yahoo Finance market data:

Text: {text}

Metadata: {metadata}

Focus on extracting:
1. Market entities (Market, Index, Company)
2. Geographic entities (Country, Region)
3. Financial entities (Price, Volume, MarketCap, PERatio)
4. Sector/Industry classifications
5. Relationships between markets and countries
6. Financial relationships (has_price, has_volume, etc.)

Return your response in the following JSON format:
{{
    "entities": [
        {{
            "id": "unique_id",
            "type": "EntityType",
            "properties": {{
                "name": "entity_name",
                "symbol": "symbol_if_applicable",
                "value": "numeric_value_if_applicable",
                "unit": "unit_if_applicable"
            }}
        }}
    ],
    "relationships": [
        {{
            "source": "source_entity_id",
            "target": "target_entity_id",
            "type": "relationship_type",
            "properties": {{
                "confidence": 0.9,
                "source_type": "source_entity_type",
                "target_type": "target_entity_type"
            }}
        }}
    ]
}}

Be precise and only extract information that is explicitly mentioned in the text.
"""
        return ChatPromptTemplate.from_template(template)

    def _create_gdelt_prompt(self) -> ChatPromptTemplate:
        """Create prompt for GDELT news data"""
        template = """
You are an expert at extracting structured information from news articles to build a knowledge graph.

Extract entities and relationships from the following GDELT news data:

Text: {text}

Metadata: {metadata}

Focus on extracting:
1. News entities (NewsArticle, Topic, Domain)
2. Geographic entities (Country, Region)
3. Event entities (Event, Policy, Regulation)
4. Temporal entities (Date, Time)
5. Relationships between articles and topics
6. Geographic relationships (from_country, about_topic)
7. Temporal relationships (published_on, occurred_on)

Return your response in the following JSON format:
{{
    "entities": [
        {{
            "id": "unique_id",
            "type": "EntityType",
            "properties": {{
                "name": "entity_name",
                "title": "title_if_applicable",
                "url": "url_if_applicable",
                "date": "date_if_applicable"
            }}
        }}
    ],
    "relationships": [
        {{
            "source": "source_entity_id",
            "target": "target_entity_id",
            "type": "relationship_type",
            "properties": {{
                "confidence": 0.9,
                "source_type": "source_entity_type",
                "target_type": "target_entity_type"
            }}
        }}
    ]
}}

Be precise and only extract information that is explicitly mentioned in the text.
"""
        return ChatPromptTemplate.from_template(template)

    def _create_trading_economics_prompt(self) -> ChatPromptTemplate:
        """Create prompt for Trading Economics data"""
        template = """
You are an expert at extracting structured information from economic and financial data to build a knowledge graph.

Extract entities and relationships from the following Trading Economics data:

Text: {text}

Metadata: {metadata}

Focus on extracting:
1. Economic entities (Commodity, Bond, Currency, EconomicIndicator)
2. Geographic entities (Country, Region)
3. Financial entities (Price, Value, Change, Unit)
4. Category entities (Category, Type)
5. Relationships between countries and economic indicators
6. Financial relationships (has_price, has_value, measured_in)
7. Categorization relationships (categorized_as, belongs_to)

Return your response in the following JSON format:
{{
    "entities": [
        {{
            "id": "unique_id",
            "type": "EntityType",
            "properties": {{
                "name": "entity_name",
                "symbol": "symbol_if_applicable",
                "value": "numeric_value_if_applicable",
                "unit": "unit_if_applicable",
                "country": "country_if_applicable"
            }}
        }}
    ],
    "relationships": [
        {{
            "source": "source_entity_id",
            "target": "target_entity_id",
            "type": "relationship_type",
            "properties": {{
                "confidence": 0.9,
                "source_type": "source_entity_type",
                "target_type": "target_entity_type"
            }}
        }}
    ]
}}

Be precise and only extract information that is explicitly mentioned in the text.
"""
        return ChatPromptTemplate.from_template(template)

    def _create_generic_prompt(self) -> ChatPromptTemplate:
        """Create generic prompt for unknown data types"""
        template = """
You are an expert at extracting structured information from text to build a knowledge graph.

Extract entities and relationships from the following text:

Text: {text}

Metadata: {metadata}

Focus on extracting:
1. Named entities (Person, Organization, Location, Event)
2. Concepts and topics
3. Relationships between entities
4. Properties and attributes

Return your response in the following JSON format:
{{
    "entities": [
        {{
            "id": "unique_id",
            "type": "EntityType",
            "properties": {{
                "name": "entity_name",
                "description": "description_if_applicable"
            }}
        }}
    ],
    "relationships": [
        {{
            "source": "source_entity_id",
            "target": "target_entity_id",
            "type": "relationship_type",
            "properties": {{
                "confidence": 0.9,
                "source_type": "source_entity_type",
                "target_type": "target_entity_type"
            }}
        }}
    ]
}}

Be precise and only extract information that is explicitly mentioned in the text.
"""
        return ChatPromptTemplate.from_template(template)

    def _parse_response_to_graph_document(
        self, response: str, metadata: Dict[str, Any], source_document: Document = None
    ) -> Optional[GraphDocument]:
        """Parse LLM response into a GraphDocument"""
        try:
            # Parse JSON response
            parsed_response = json.loads(response)

            # Create nodes
            nodes = []
            for entity in parsed_response.get("entities", []):
                node = Node(
                    id=entity["id"],
                    type=entity["type"],
                    properties=entity.get("properties", {}),
                )
                nodes.append(node)

            # Create relationships
            relationships = []
            for rel in parsed_response.get("relationships", []):
                # Find the corresponding Node objects for source and target
                # Try exact match first, then case-insensitive match
                source_node = None
                target_node = None

                # Try exact match
                source_node = next(
                    (node for node in nodes if node.id == rel["source"]), None
                )
                target_node = next(
                    (node for node in nodes if node.id == rel["target"]), None
                )

                # If exact match fails, try case-insensitive match
                if not source_node:
                    source_node = next(
                        (
                            node
                            for node in nodes
                            if node.id.lower() == rel["source"].lower()
                        ),
                        None,
                    )
                if not target_node:
                    target_node = next(
                        (
                            node
                            for node in nodes
                            if node.id.lower() == rel["target"].lower()
                        ),
                        None,
                    )

                # If still no match, try partial match (contains)
                if not source_node:
                    source_node = next(
                        (
                            node
                            for node in nodes
                            if rel["source"].lower() in node.id.lower()
                            or node.id.lower() in rel["source"].lower()
                        ),
                        None,
                    )
                if not target_node:
                    target_node = next(
                        (
                            node
                            for node in nodes
                            if rel["target"].lower() in node.id.lower()
                            or node.id.lower() in rel["target"].lower()
                        ),
                        None,
                    )

                if source_node and target_node:
                    relationship = Relationship(
                        source=source_node,
                        target=target_node,
                        type=rel["type"],
                        properties=rel.get("properties", {}),
                    )
                    relationships.append(relationship)
                else:
                    logger.warning(
                        f"Could not find source or target node for relationship: {rel}"
                    )
                    logger.debug(f"Available node IDs: {[node.id for node in nodes]}")

            # Create graph document
            # Use the source document if available, otherwise create a minimal document
            if source_document:
                source = source_document
            else:
                # Create a minimal document as fallback
                source = Document(page_content="Market data", metadata=metadata)

            graph_doc = GraphDocument(
                nodes=nodes,
                relationships=relationships,
                source=source,
                metadata=metadata,
            )

            return graph_doc

        except Exception as e:
            logger.error(f"Error parsing response to graph document: {str(e)}")
            return None

    def get_entity_statistics(
        self, graph_documents: List[GraphDocument]
    ) -> Dict[str, Any]:
        """Get statistics about entities and relationships in graph documents"""
        stats = {
            "total_documents": len(graph_documents),
            "total_nodes": 0,
            "total_relationships": 0,
            "entity_types": {},
            "relationship_types": {},
            "sources": {},
        }

        for doc in graph_documents:
            # Count nodes
            stats["total_nodes"] += len(doc.nodes)

            # Count relationships
            stats["total_relationships"] += len(doc.relationships)

            # Count entity types
            for node in doc.nodes:
                entity_type = node.type
                stats["entity_types"][entity_type] = (
                    stats["entity_types"].get(entity_type, 0) + 1
                )

            # Count relationship types
            for rel in doc.relationships:
                rel_type = rel.type
                stats["relationship_types"][rel_type] = (
                    stats["relationship_types"].get(rel_type, 0) + 1
                )

            # Count sources
            source = doc.source
            stats["sources"][source] = stats["sources"].get(source, 0) + 1

        return stats

    async def generate_content(
        self, prompt: str, enable_web_search: bool = False
    ) -> str:
        """Generate content using LLM with conditional web search"""
        try:
            if enable_web_search:
                # Use agent with web search capabilities
                result = await self.agent.ainvoke(prompt)
            else:
                # Use LLM directly without web search tools
                result = await self.llm.ainvoke(prompt)

            # Debug logging
            logger.debug(f"LLM result type: {type(result)}")
            logger.debug(
                f"LLM result attributes: {dir(result) if hasattr(result, '__dict__') else 'No attributes'}"
            )

            # Handle different response formats
            if hasattr(result, "content"):
                # If result is a response object with content attribute
                logger.debug(
                    f"Extracting content from response object: {type(result.content)}"
                )
                content = result.content
                # Handle case where content might be a list
                if isinstance(content, list) and len(content) > 0:
                    return str(content[0])
                return str(content)
            elif isinstance(result, dict):
                # If result is a dict with 'output' key, extract it
                if "output" in result:
                    return str(result["output"])
                # If result is a dict with 'content' key, extract it
                elif "content" in result:
                    return str(result["content"])
                # If result is a dict with 'text' key, extract it
                elif "text" in result:
                    return str(result["text"])
                # If result is a dict with 'message' key, extract content from message
                elif "message" in result and hasattr(result["message"], "content"):
                    return str(result["message"].content)
                # Otherwise, convert the whole dict to string
                else:
                    return str(result)
            else:
                # If result is already a string or other type, convert to string
                return str(result)

        except Exception as e:
            logger.error(f"Error generating content: {str(e)}")
            return "I apologize, but I'm unable to generate content at this time. Please try again later."
