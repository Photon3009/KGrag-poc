"""
Neo4j Integration Service for Knowledge Graph Storage and Management - Fixed Version
"""

from typing import Dict, List, Any, Optional
from datetime import datetime
import logging
import os
from dotenv import load_dotenv

from neo4j import GraphDatabase
from langchain_community.graphs.graph_document import GraphDocument, Node, Relationship

load_dotenv()

logger = logging.getLogger(__name__)


class Neo4jService:
    """Service for managing Neo4j knowledge graph operations"""

    def __init__(self):
        self.uri = os.getenv("NEO4J_URI")
        self.username = os.getenv("NEO4J_USERNAME")
        self.password = os.getenv("NEO4J_PASSWORD")

        # Initialize driver
        self.driver = GraphDatabase.driver(
            self.uri, auth=(self.username, self.password)
        )

        # Test connection
        self._test_connection()

    def _test_connection(self):
        """Test Neo4j connection"""
        try:
            with self.driver.session() as session:
                result = session.run("RETURN 1 as test")
                result.single()
                logger.info("Neo4j connection successful")
        except Exception as e:
            logger.error(f"Neo4j connection failed: {str(e)}")
            raise

    def close(self):
        """Close Neo4j driver"""
        if self.driver:
            self.driver.close()

    def add_graph_documents(
        self, graph_documents: List[GraphDocument]
    ) -> Dict[str, Any]:
        """Add graph documents to Neo4j database"""
        results = {
            "total_documents": len(graph_documents),
            "nodes_created": 0,
            "relationships_created": 0,
            "errors": [],
        }

        with self.driver.session() as session:
            for doc in graph_documents:
                try:
                    # Add nodes
                    for node in doc.nodes:
                        self._add_node(session, node)
                        results["nodes_created"] += 1

                    # Add relationships
                    for relationship in doc.relationships:
                        self._add_relationship(session, relationship)
                        results["relationships_created"] += 1

                except Exception as e:
                    error_msg = f"Error adding document: {str(e)}"
                    logger.error(error_msg)
                    results["errors"].append(error_msg)

            # Create indexes after adding documents
            try:
                self._create_search_indexes(session)
            except Exception as e:
                logger.warning(f"Could not create search indexes: {e}")

        return results

    def _add_node(self, session, node: Node):
        """Add a single node to Neo4j"""
        # Create properties string
        properties = {}
        for key, value in node.properties.items():
            if value is not None:
                properties[key] = value

        # Add metadata
        properties["created_at"] = datetime.now().isoformat()

        # Debug logging
        logger.debug(
            f"Adding node: id={node.id}, type={node.type}, properties={properties}"
        )

        # Create node with both specific type label and __Entity__ label for full-text search
        query = f"""
        MERGE (n:{node.type} {{id: $id}})
        SET n += $properties
        SET n:__Entity__
        RETURN n
        """

        session.run(query, id=node.id, properties=properties)

    def _create_search_indexes(self, session):
        """Create search indexes for better query performance"""
        try:

            def create_fulltext_index(tx):
                query = """
                CREATE FULLTEXT INDEX `fulltext_entity_id` IF NOT EXISTS
                FOR (n:__Entity__) 
                ON EACH [n.id]
                """
                tx.run(query)

            session.execute_write(create_fulltext_index)
            logger.debug("Created fulltext_entity_id index")
        except Exception as e:
            logger.debug(f"fulltext_entity_id index may already exist: {e}")

    def _add_relationship(self, session, relationship: Relationship):
        """Add a single relationship to Neo4j"""
        try:
            # Create properties string
            properties = {}
            for key, value in relationship.properties.items():
                if value is not None:
                    properties[key] = value

            # Add metadata
            properties["created_at"] = datetime.now().isoformat()

            # Get source and target IDs from Node objects
            source_id = (
                relationship.source.id
                if hasattr(relationship.source, "id")
                else str(relationship.source)
            )
            target_id = (
                relationship.target.id
                if hasattr(relationship.target, "id")
                else str(relationship.target)
            )

            logger.debug(
                f"Creating relationship: {source_id} -[{relationship.type}]-> {target_id}"
            )

            # Create relationship
            query = f"""
            MATCH (source {{id: $source_id}})
            MATCH (target {{id: $target_id}})
            MERGE (source)-[r:{relationship.type}]->(target)
            SET r += $properties
            RETURN r
            """

            session.run(
                query,
                source_id=source_id,
                target_id=target_id,
                properties=properties,
            )
        except Exception as e:
            logger.error(f"Error adding relationship: {e}")
            logger.error(f"Relationship source: {relationship.source}")
            logger.error(f"Relationship target: {relationship.target}")
            raise

    def setup_indexes(self) -> Dict[str, Any]:
        """Setup Neo4j indexes"""
        logger.info("Setting up Neo4j indexes...")
        indexes_created = []

        try:
            with self.driver.session() as session:

                def create_fulltext_index(tx):
                    query = """
                    CREATE FULLTEXT INDEX `fulltext_entity_id` IF NOT EXISTS
                    FOR (n:__Entity__) 
                    ON EACH [n.id, n.name, n.description]
                    """
                    tx.run(query)

                session.execute_write(create_fulltext_index)
                indexes_created.append("fulltext_entity_id")
                logger.info("Fulltext index created successfully.")

        except Exception as e:
            logger.warning(f"Index creation note: {e}")

        return {
            "indexes_created": indexes_created,
            "total_indexes": len(indexes_created),
        }

    def get_graph_statistics(self) -> Dict[str, Any]:
        """Get statistics about the knowledge graph"""
        with self.driver.session() as session:
            # Get total node count
            result = session.run("MATCH (n) RETURN count(n) as total_nodes")
            total_nodes = result.single()["total_nodes"]

            # Get total relationship count
            result = session.run(
                "MATCH ()-[r]->() RETURN count(r) as total_relationships"
            )
            total_relationships = result.single()["total_relationships"]

            # Get node types
            result = session.run(
                """
                MATCH (n) 
                RETURN labels(n)[0] as node_type, count(n) as count 
                ORDER BY count DESC
            """
            )
            node_types = {record["node_type"]: record["count"] for record in result}

            # Get relationship types
            result = session.run(
                """
                MATCH ()-[r]->() 
                RETURN type(r) as relationship_type, count(r) as count 
                ORDER BY count DESC
            """
            )
            relationship_types = {
                record["relationship_type"]: record["count"] for record in result
            }

            # Get sources (handle cases where source property might not exist)
            try:
                result = session.run(
                    """
                    MATCH (n) 
                    WHERE n.source IS NOT NULL
                    RETURN n.source as source, count(n) as count 
                    ORDER BY count DESC
                """
                )
                sources = {record["source"]: record["count"] for record in result}
            except Exception as e:
                logger.warning(f"Could not retrieve sources: {e}")
                sources = {}

            return {
                "total_nodes": total_nodes,
                "total_relationships": total_relationships,
                "node_types": node_types,
                "relationship_types": relationship_types,
                "sources": sources,
                "last_updated": datetime.now().isoformat(),
            }

    def search_entities(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Search for entities in the knowledge graph using full-text search"""
        logger.info(f"Searching for entities with query: '{query}'")
        with self.driver.session() as session:
            # Skip fulltext search for now since it's not working properly
            # Go directly to pattern matching which we know works
            logger.info("Skipping fulltext search, using pattern matching directly")

            # Use the same approach that works in _try_pattern_matching
            fallback_queries = [
                # Strategy 1: Search __Entity__ nodes (same as working pattern matching)
                """
                MATCH (n:__Entity__)
                WHERE toLower(n.id) CONTAINS toLower($query)
                   OR (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query))
                   OR (n.description IS NOT NULL AND toLower(n.description) CONTAINS toLower($query))
                RETURN n
                
                """,
                # Strategy 2: Search all nodes by ID (in case __Entity__ label is missing)
                """
                MATCH (n)
                WHERE toLower(n.id) CONTAINS toLower($query)
                   OR (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query))
                   OR (n.description IS NOT NULL AND toLower(n.description) CONTAINS toLower($query))
                RETURN n
            
                """,
            ]

            entities = []
            for i, fallback_query in enumerate(fallback_queries):
                try:
                    logger.info(
                        f"Trying fallback query {i+1}: {fallback_query[:100]}..."
                    )
                    result = session.run(
                        fallback_query, {"query": query, "limit": limit}
                    )
                    query_entities = []
                    record_count = 0
                    for record in result:
                        record_count += 1
                        node = record["n"]
                        entity = {
                            "id": node.get("id"),
                            "type": (
                                list(node.labels)[0] if node.labels else "Unknown"
                            ),
                            "properties": dict(node),
                            "score": 1.0,
                        }
                        query_entities.append(entity)
                        logger.info(f"Fallback query {i+1} found entity: {entity}")

                    logger.info(
                        f"Fallback query {i+1} processed {record_count} records, found {len(query_entities)} entities"
                    )

                    if query_entities:
                        entities = query_entities
                        logger.info(
                            f"Fallback search (query {i+1}) found {len(entities)} entities - using these results"
                        )
                        break
                    else:
                        logger.info(
                            f"Fallback query {i+1} found no entities, trying next query"
                        )

                except Exception as e:
                    logger.warning(f"Fallback query {i+1} failed: {e}")
                    continue

            logger.info(f"Fallback search found {len(entities)} entities")
            if entities:
                for entity in entities:
                    logger.info(f"Found entity: {entity}")
                return entities

            # If still no entities found, try using graph_retrieve results
            logger.info(
                "No entities found via direct search, trying graph_retrieve approach"
            )
            try:
                graph_result = self.graph_retrieve(query)
                if graph_result and graph_result != "No graph data available":
                    graph_entities = self.extract_entities_from_graph_results(
                        graph_result
                    )
                    if graph_entities:
                        logger.info(
                            f"Found {len(graph_entities)} entities via graph_retrieve"
                        )
                        return graph_entities
            except Exception as e:
                logger.warning(f"Error in graph_retrieve fallback: {e}")

            return entities

    def graph_retrieve(self, question: str) -> str:
        """Retrieve information from graph database with improved search"""
        result = ""
        try:
            entities = self.extract_entities(question)
            logger.info(f"Extracted entities: {entities}")

            with self.driver.session() as session:
                for entity in entities:
                    logger.info(f"Processing entity: '{entity}'")
                    try:
                        # Try fulltext search with wildcards for partial matching
                        fulltext_queries = [
                            f"*{entity}*",  # Wildcard search
                            entity,  # Exact search
                            f"{entity}*",  # Prefix search
                            f"*{entity}",  # Suffix search
                        ]

                        entity_results = []
                        for query_variant in fulltext_queries:
                            try:
                                response = session.run(
                                    """
                                        CALL db.index.fulltext.queryNodes('fulltext_entity_search', $query) 
                                        YIELD node, score
                                        WITH node, score
                                        WHERE score > 0.1
                                        LIMIT 5
                                        CALL (node) {
                                            WITH node
                                            MATCH (node)-[r]->(neighbor)
                                            RETURN node.id + ' - ' + type(r) + ' -> ' + neighbor.id AS output
                                            UNION ALL
                                            WITH node
                                            MATCH (node)<-[r]-(neighbor)
                                            RETURN neighbor.id + ' - ' + type(r) + ' -> ' + node.id AS output
                                        }
                                        RETURN output 
                                        LIMIT 20
                                        """,
                                    {"query": query_variant},
                                )
                                query_results = [
                                    el["output"]
                                    for el in response
                                    if el["output"] is not None
                                ]
                                entity_results.extend(query_results)
                                if query_results:
                                    logger.info(
                                        f"Query '{query_variant}' found {len(query_results)} results"
                                    )
                                    break  # Found results, no need to try other variants
                            except Exception as variant_error:
                                logger.debug(
                                    f"Query variant '{query_variant}' failed: {variant_error}"
                                )
                                continue

                        if entity_results:
                            logger.info(
                                f"Total fulltext results for '{entity}': {len(entity_results)}"
                            )
                            result += "\n".join(entity_results) + "\n"
                        else:
                            # Fallback to pattern matching
                            logger.info(
                                f"No fulltext results for '{entity}', trying pattern matching"
                            )
                            result += self._try_pattern_matching(session, entity)

                    except Exception as e:
                        logger.warning(f"Error in fulltext search for '{entity}': {e}")
                        # Fallback to pattern matching
                        result += self._try_pattern_matching(session, entity)

            logger.info(f"Total graph retrieve result length: {len(result)}")
            return result.strip() if result else "No graph data available"
        except Exception as e:
            logger.error(f"Error in graph retrieval: {e}")
            return "No graph data available"

    def _try_pattern_matching(self, session, entity: str) -> str:
        """Fallback pattern matching for entity search"""
        try:
            # More comprehensive pattern matching
            fallback_response = session.run(
                """
                MATCH (n:__Entity__)
                WHERE toLower(n.id) CONTAINS toLower($query)
                OR (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query))
                OR (n.description IS NOT NULL AND toLower(n.description) CONTAINS toLower($query))
                WITH n
                LIMIT 10
                OPTIONAL MATCH (n)-[r]->(neighbor)
                WITH n, r, neighbor
                WHERE r IS NOT NULL
                RETURN n.id + ' - ' + type(r) + ' -> ' + neighbor.id AS output
                UNION ALL
                MATCH (n:__Entity__)
                WHERE toLower(n.id) CONTAINS toLower($query)
                OR (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query))
                OR (n.description IS NOT NULL AND toLower(n.description) CONTAINS toLower($query))
                WITH n
                LIMIT 10
                OPTIONAL MATCH (n)<-[r]-(neighbor)
                WITH n, r, neighbor
                WHERE r IS NOT NULL
                RETURN neighbor.id + ' - ' + type(r) + ' -> ' + n.id AS output
                """,
                {"query": entity},
            )
            fallback_results = [
                el["output"] for el in fallback_response if el["output"] is not None
            ]
            logger.info(
                f"Pattern matching for '{entity}' returned {len(fallback_results)} results"
            )
            if fallback_results:
                logger.info(f"Pattern results sample: {fallback_results[:3]}")
            return "\n".join(fallback_results)
        except Exception as fallback_error:
            logger.warning(f"Pattern matching failed for '{entity}': {fallback_error}")
            return ""

    def debug_all_nodes(self) -> List[Dict[str, Any]]:
        """Debug method to see all nodes in the database"""
        with self.driver.session() as session:
            query = """
            MATCH (n)
            RETURN n
            LIMIT 50
            """
            result = session.run(query)
            nodes = []
            for record in result:
                node = record["n"]
                nodes.append(
                    {
                        "id": node.get("id"),
                        "type": list(node.labels)[0] if node.labels else "Unknown",
                        "all_labels": list(node.labels),
                        "properties": dict(node),
                    }
                )
            logger.info(f"Total nodes in database: {len(nodes)}")
            for node in nodes[:10]:  # Log first 10 nodes
                logger.info(f"Node: {node}")
            return nodes

    def extract_entities_from_graph_results(
        self, graph_result: str
    ) -> List[Dict[str, Any]]:
        """Extract unique entity nodes from graph retrieve results with actual properties"""
        entities = []
        seen_ids = set()

        if not graph_result or graph_result == "No graph data available":
            return entities

        # Parse relationship strings like "Commodity_Gold - HAS_VALUE -> Value_Gold_2025-09-11"
        lines = graph_result.strip().split("\n")
        entity_ids = set()

        for line in lines:
            if " - " in line and " -> " in line:
                try:
                    # Extract source and target entity IDs
                    parts = line.split(" -> ")
                    if len(parts) == 2:
                        source_part = parts[0]
                        target_id = parts[1]

                        # Extract source ID (before the " - ")
                        if " - " in source_part:
                            source_id = source_part.split(" - ")[0]
                            entity_ids.add(source_id)
                            entity_ids.add(target_id)
                except Exception as e:
                    logger.debug(f"Error parsing line '{line}': {e}")
                    continue

        # Now fetch actual properties for each entity ID from Neo4j
        if entity_ids:
            with self.driver.session() as session:
                for entity_id in entity_ids:
                    try:
                        # Query the actual node properties
                        result = session.run(
                            """
                            MATCH (n)
                            WHERE n.id = $entity_id
                            RETURN n, labels(n) as node_labels
                        """,
                            {"entity_id": entity_id},
                        )

                        for record in result:
                            node = record["n"]
                            labels = record["node_labels"]

                            # Extract all properties from the node
                            node_properties = dict(node)

                            # Determine entity type from labels
                            entity_type = labels[0] if labels else "Entity"

                            entities.append(
                                {
                                    "id": entity_id,
                                    "type": entity_type,
                                    "properties": node_properties,  # ✅ Now includes actual properties!
                                    "score": 1.0,
                                }
                            )

                            logger.info(
                                f"Extracted entity with properties: {entity_id} -> {node_properties}"
                            )

                    except Exception as e:
                        logger.warning(
                            f"Error fetching properties for entity {entity_id}: {e}"
                        )
                        # Fallback to basic entity without properties
                        entities.append(
                            {
                                "id": entity_id,
                                "type": "Entity",
                                "properties": {
                                    "source": "graph_retrieve",
                                    "error": "Could not fetch properties",
                                },
                                "score": 1.0,
                            }
                        )

        logger.info(
            f"Extracted {len(entities)} unique entities from graph results with properties"
        )
        return entities

    def test_fulltext_search_directly(self, query: str) -> Dict[str, Any]:
        """Test fulltext search directly to see what's happening"""
        result = {
            "query": query,
            "fulltext_results": [],
            "simple_search_results": [],
            "error": None,
        }

        with self.driver.session() as session:
            # Test fulltext search directly
            try:
                fulltext_query = """
                CALL db.index.fulltext.queryNodes('fulltext_entity_id', $query)
                YIELD node, score
                RETURN node.id as id, node.name as name, labels(node) as labels, score
                LIMIT 10
                """
                fulltext_result = session.run(fulltext_query, {"query": query})

                for record in fulltext_result:
                    result["fulltext_results"].append(
                        {
                            "id": record["id"],
                            "name": record["name"],
                            "labels": record["labels"],
                            "score": record["score"],
                        }
                    )
            except Exception as e:
                result["error"] = str(e)

            # Test simple search with different patterns
            simple_queries = [
                # Search by ID containing the query
                """
                MATCH (n:__Entity__)
                WHERE toLower(n.id) CONTAINS toLower($query)
                RETURN n.id as id, n.name as name, labels(n) as labels
                LIMIT 10
                """,
                # Search by name containing the query
                """
                MATCH (n:__Entity__)
                WHERE n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query)
                RETURN n.id as id, n.name as name, labels(n) as labels
                LIMIT 10
                """,
                # Search all nodes (not just __Entity__)
                """
                MATCH (n)
                WHERE toLower(n.id) CONTAINS toLower($query)
                   OR (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query))
                RETURN n.id as id, n.name as name, labels(n) as labels
                LIMIT 10
                """,
            ]

            for i, simple_query in enumerate(simple_queries):
                try:
                    simple_result = session.run(simple_query, {"query": query})
                    query_results = []
                    for record in simple_result:
                        query_results.append(
                            {
                                "id": record["id"],
                                "name": record["name"],
                                "labels": record["labels"],
                            }
                        )
                    result[f"simple_search_{i+1}"] = query_results
                except Exception as e:
                    result[f"simple_search_{i+1}_error"] = str(e)

        return result

    def extract_entities(self, question: str) -> List[str]:
        """Extract entities from a question using simple regex"""
        import re

        # Simple entity extraction - look for words that might be entities
        # This is a basic implementation - you could use more sophisticated NLP here
        words = re.findall(r"\b\w+\b", question.lower())

        # Filter out common stop words
        stop_words = {
            "the",
            "a",
            "an",
            "and",
            "or",
            "but",
            "in",
            "on",
            "at",
            "to",
            "for",
            "of",
            "with",
            "by",
            "is",
            "are",
            "was",
            "were",
            "be",
            "been",
            "have",
            "has",
            "had",
            "do",
            "does",
            "did",
            "will",
            "would",
            "could",
            "should",
            "about",
            "write",
            "something",
            "what",
            "how",
            "when",
            "where",
            "why",
        }

        entities = [word for word in words if word not in stop_words and len(word) > 2]

        # Remove duplicates while preserving order
        seen = set()
        unique_entities = []
        for entity in entities:
            if entity not in seen:
                seen.add(entity)
                unique_entities.append(entity)

        return unique_entities

    def test_fulltext_index_directly(self, query: str) -> Dict[str, Any]:
        """Test fulltext index directly to debug why it's not working"""
        result = {
            "query": query,
            "index_exists": False,
            "index_status": None,
            "fulltext_results": [],
            "simple_search_results": [],
            "error": None,
        }

        with self.driver.session() as session:
            # 1. Check if index exists and its status
            try:
                index_result = session.run(
                    """
                    SHOW INDEXES
                    YIELD name, type, labelsOrTypes, properties, state
                    WHERE name = 'fulltext_entity_id'
                    RETURN name, type, labelsOrTypes, properties, state
                """
                )

                for record in index_result:
                    result["index_exists"] = True
                    result["index_status"] = {
                        "name": record["name"],
                        "type": record["type"],
                        "labels": record["labelsOrTypes"],
                        "properties": record["properties"],
                        "state": record["state"],
                    }
                    break
            except Exception as e:
                result["error"] = f"Index check error: {e}"

            # 2. Test fulltext search with different query formats
            test_queries = [
                query,
                query.lower(),
                query.upper(),
                f"*{query}*",
                f"{query}*",
            ]

            for test_query in test_queries:
                try:
                    fulltext_result = session.run(
                        """
                        CALL db.index.fulltext.queryNodes('fulltext_entity_id', $query)
                        YIELD node, score
                        RETURN node.id as id, node.name as name, labels(node) as labels, score
                        LIMIT 5
                    """,
                        {"query": test_query},
                    )

                    query_results = []
                    for record in fulltext_result:
                        query_results.append(
                            {
                                "id": record["id"],
                                "name": record["name"],
                                "labels": record["labels"],
                                "score": record["score"],
                            }
                        )

                    if query_results:
                        result["fulltext_results"].extend(query_results)
                        break  # Found results, no need to try other formats

                except Exception as e:
                    result["error"] = f"Fulltext search error for '{test_query}': {e}"

            # 3. Test simple search for comparison
            try:
                simple_result = session.run(
                    """
                    MATCH (n:__Entity__)
                    WHERE toLower(n.id) CONTAINS toLower($query)
                       OR (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query))
                    RETURN n.id as id, n.name as name, labels(n) as labels
                    LIMIT 5
                """,
                    {"query": query},
                )

                for record in simple_result:
                    result["simple_search_results"].append(
                        {
                            "id": record["id"],
                            "name": record["name"],
                            "labels": record["labels"],
                        }
                    )
            except Exception as e:
                result["error"] = f"Simple search error: {e}"

        return result

    def test_simple_search(self, query: str) -> Dict[str, Any]:
        """Test simple search to see what's in the database"""
        result = {
            "query": query,
            "total_nodes": 0,
            "entity_nodes": 0,
            "search_results": [],
            "all_node_ids": [],
        }

        with self.driver.session() as session:
            # Count total nodes
            total_result = session.run("MATCH (n) RETURN count(n) as total")
            result["total_nodes"] = total_result.single()["total"]

            # Count __Entity__ nodes
            entity_result = session.run("MATCH (n:__Entity__) RETURN count(n) as total")
            result["entity_nodes"] = entity_result.single()["total"]

            # Get all node IDs
            all_nodes_result = session.run(
                "MATCH (n) RETURN n.id as id, labels(n) as labels LIMIT 20"
            )
            for record in all_nodes_result:
                result["all_node_ids"].append(
                    {"id": record["id"], "labels": record["labels"]}
                )

            # Test simple search
            search_query = """
            MATCH (n)
            WHERE toLower(n.id) CONTAINS toLower($query)
               OR (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query))
            RETURN n.id as id, n.name as name, labels(n) as labels
            LIMIT 10
            """

            search_result = session.run(search_query, {"query": query})
            for record in search_result:
                result["search_results"].append(
                    {
                        "id": record["id"],
                        "name": record["name"],
                        "labels": record["labels"],
                    }
                )

        return result

    def show_all_node_ids(self) -> List[Dict[str, Any]]:
        """Show all node IDs in the database for debugging"""
        with self.driver.session() as session:
            query = """
            MATCH (n)
            RETURN n.id as id, n.name as name, labels(n) as labels
            ORDER BY n.id
            LIMIT 100
            """
            result = session.run(query)
            nodes = []
            for record in result:
                nodes.append(
                    {
                        "id": record["id"],
                        "name": record["name"],
                        "labels": record["labels"],
                    }
                )
            return nodes

    def get_entity_relationships(
        self, entity_id: str, depth: int = 2
    ) -> Dict[str, Any]:
        """Get relationships for a specific entity - Updated without APOC dependency"""
        with self.driver.session() as session:
            try:
                # Simple approach without APOC - get direct relationships
                if depth == 1:
                    query = """
                    MATCH (n {id: $entity_id})
                    OPTIONAL MATCH (n)-[r]-(connected)
                    RETURN n, collect(DISTINCT r) as relationships, collect(DISTINCT connected) as connected_nodes
                    """
                else:
                    # For depth > 1, use a path-based approach
                    query = """
                    MATCH (n {id: $entity_id})
                    OPTIONAL MATCH path = (n)-[*1..{depth}]-(connected)
                    WITH n, path, connected
                    UNWIND relationships(path) as r
                    UNWIND nodes(path) as node
                    RETURN n, collect(DISTINCT r) as relationships, collect(DISTINCT node) as all_nodes
                    """.replace(
                        "{depth}", str(depth)
                    )

                result = session.run(query, {"entity_id": entity_id})
                record = result.single()

                if record:
                    nodes = record.get("connected_nodes", []) or record.get(
                        "all_nodes", []
                    )
                    relationships = record.get("relationships", [])

                    return {
                        "entity_id": entity_id,
                        "nodes": [dict(node) for node in nodes if node],
                        "relationships": [dict(rel) for rel in relationships if rel],
                        "depth": depth,
                    }
                else:
                    return {
                        "entity_id": entity_id,
                        "nodes": [],
                        "relationships": [],
                        "depth": depth,
                    }
            except Exception as e:
                logger.error(f"Error getting entity relationships: {str(e)}")
                return {
                    "entity_id": entity_id,
                    "nodes": [],
                    "relationships": [],
                    "depth": depth,
                    "error": str(e),
                }

    def clear_database(self) -> Dict[str, Any]:
        """Clear all data from the database"""
        with self.driver.session() as session:
            # Delete all relationships first
            session.run("MATCH ()-[r]->() DELETE r")

            # Delete all nodes
            session.run("MATCH (n) DELETE n")

            return {
                "message": "Database cleared successfully",
                "timestamp": datetime.now().isoformat(),
            }

    def get_topic_analysis(self, topic: str) -> Dict[str, Any]:
        """Get analysis for a specific topic"""
        with self.driver.session() as session:
            # Search for entities related to the topic
            query = """
            MATCH (n)
            WHERE (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($topic))
               OR (n.description IS NOT NULL AND toLower(n.description) CONTAINS toLower($topic))
               OR (n.id IS NOT NULL AND toLower(n.id) CONTAINS toLower($topic))
            RETURN n
            LIMIT 50
            """

            result = session.run(query, {"topic": topic})
            entities = []
            for record in result:
                node = record["n"]
                entities.append(
                    {
                        "id": node.get("id"),
                        "type": list(node.labels)[0] if node.labels else "Unknown",
                        "properties": dict(node),
                    }
                )

            # Get relationships between these entities
            if entities:
                entity_ids = [e["id"] for e in entities]
                rel_query = """
                MATCH (n)-[r]->(m)
                WHERE n.id IN $entity_ids AND m.id IN $entity_ids
                RETURN n, r, m
                LIMIT 100
                """

                result = session.run(rel_query, {"entity_ids": entity_ids})
                relationships = []
                for record in result:
                    relationships.append(
                        {
                            "source": dict(record["n"]),
                            "relationship": dict(record["r"]),
                            "target": dict(record["m"]),
                        }
                    )
            else:
                relationships = []

            return {
                "topic": topic,
                "entities_found": len(entities),
                "relationships_found": len(relationships),
                "entities": entities,
                "relationships": relationships,
                "timestamp": datetime.now().isoformat(),
            }

    def simple_graph_retrieve(self, question: str) -> str:
        """Simplified graph retrieval without fulltext search dependencies"""
        result = ""
        try:
            entities = self.extract_entities(question)
            logger.info(f"Extracted entities: {entities}")

            with self.driver.session() as session:
                for entity in entities:
                    try:
                        # Simple pattern matching without fulltext search
                        response = session.run(
                            """
                            MATCH (n:__Entity__)
                            WHERE toLower(n.id) CONTAINS toLower($query)
                               OR (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query))
                               OR (n.description IS NOT NULL AND toLower(n.description) CONTAINS toLower($query))
                            WITH n
                            LIMIT 5
                            MATCH (n)-[r]->(neighbor)
                            RETURN n.id + ' - ' + type(r) + ' -> ' + neighbor.id AS output
                            UNION ALL
                            MATCH (n:__Entity__)
                            WHERE toLower(n.id) CONTAINS toLower($query)
                               OR (n.name IS NOT NULL AND toLower(n.name) CONTAINS toLower($query))
                               OR (n.description IS NOT NULL AND toLower(n.description) CONTAINS toLower($query))
                            WITH n
                            LIMIT 5
                            MATCH (n)<-[r]-(neighbor)
                            RETURN neighbor.id + ' - ' + type(r) + ' -> ' + n.id AS output
                            """,
                            {"query": entity},
                        )
                        entity_results = [el["output"] for el in response]
                        if entity_results:
                            result += "\n".join(entity_results) + "\n"

                    except Exception as e:
                        logger.warning(
                            f"Error retrieving graph data for entity '{entity}': {e}"
                        )

            return result.strip() if result else "No graph data available"
        except Exception as e:
            logger.error(f"Error in simple graph retrieval: {e}")
            return "No graph data available"

    def fix_entity_labels(self) -> Dict[str, Any]:
        """Fix __Entity__ labels on existing nodes"""
        try:
            with self.driver.session() as session:
                # Add __Entity__ label to all nodes that don't have it
                result = session.run(
                    """
                    MATCH (n)
                    WHERE NOT n:__Entity__
                    SET n:__Entity__
                    RETURN count(n) as nodes_updated
                """
                )

                nodes_updated = result.single()["nodes_updated"]
                logger.info(f"Added __Entity__ label to {nodes_updated} nodes")

                return {
                    "success": True,
                    "nodes_updated": nodes_updated,
                    "message": f"Added __Entity__ label to {nodes_updated} nodes",
                }
        except Exception as e:
            logger.error(f"Error fixing entity labels: {e}")
            return {"success": False, "error": str(e)}
