import os
from neo4j import GraphDatabase
from dotenv import load_dotenv

# Load environment variables (URI, USERNAME, PASSWORD)
load_dotenv()

DEFAULT_SHIPPING_GRAPH = [
    # Middle East Loading Ports -> Strait of Hormuz / Fujairah
    {"source": "Persian Gulf (Ras Tanura, KSA)", "destination": "Strait of Hormuz", "distance": 180.0, "risk_score": 0.35},
    {"source": "Basra Oil Terminal (Iraq)", "destination": "Strait of Hormuz", "distance": 320.0, "risk_score": 0.40},
    {"source": "Kharg Island (Iran)", "destination": "Strait of Hormuz", "distance": 260.0, "risk_score": 0.45},
    {"source": "Fujairah Port (UAE)", "destination": "Strait of Hormuz", "distance": 90.0, "risk_score": 0.20},
    {"source": "Jebel Ali Port (UAE)", "destination": "Strait of Hormuz", "distance": 110.0, "risk_score": 0.25},
    {"source": "Mina Al Ahmadi (Kuwait)", "destination": "Strait of Hormuz", "distance": 310.0, "risk_score": 0.35},
    {"source": "Ruwais Terminal (Abu Dhabi)", "destination": "Strait of Hormuz", "distance": 140.0, "risk_score": 0.25},
    {"source": "Ras Laffan Energy Terminal (Qatar)", "destination": "Strait of Hormuz", "distance": 150.0, "risk_score": 0.25},

    # Red Sea / Black Sea Ports
    {"source": "Yanbu Crude Terminal (Red Sea)", "destination": "Bab-el-Mandeb", "distance": 620.0, "risk_score": 0.85},
    {"source": "Yanbu Crude Terminal (Red Sea)", "destination": "Suez Canal", "distance": 450.0, "risk_score": 0.20},
    {"source": "Ceyhan Crude Terminal (Black/Med Sea)", "destination": "Mediterranean Sea", "distance": 120.0, "risk_score": 0.15},
    {"source": "Novorossiysk Terminal (Black Sea)", "destination": "Mediterranean Sea", "distance": 780.0, "risk_score": 0.30},

    # Main Maritime Arteries
    {"source": "Strait of Hormuz", "destination": "Arabian Sea", "distance": 400.0, "risk_score": 0.30},
    {"source": "Strait of Hormuz", "destination": "Bab-el-Mandeb", "distance": 1450.0, "risk_score": 0.85},
    {"source": "Bab-el-Mandeb", "destination": "Suez Canal", "distance": 1300.0, "risk_score": 0.90},
    {"source": "Suez Canal", "destination": "Mediterranean Sea", "distance": 120.0, "risk_score": 0.15},

    # Arabian Sea -> Indian Ports
    {"source": "Arabian Sea", "destination": "Mumbai Port (Jawaharlal Nehru, India)", "distance": 850.0, "risk_score": 0.10},
    {"source": "Arabian Sea", "destination": "Kochi Refinery (BPCL, India)", "distance": 950.0, "risk_score": 0.10},
    {"source": "Arabian Sea", "destination": "Vadinar / Jamnagar (Reliance/Nayara, India)", "distance": 680.0, "risk_score": 0.10},

    # Indian Ocean -> East Coast & Asia Ports
    {"source": "Arabian Sea", "destination": "Indian Ocean", "distance": 1200.0, "risk_score": 0.05},
    {"source": "Indian Ocean", "destination": "Paradip Port (IOCL, India)", "distance": 1400.0, "risk_score": 0.10},
    {"source": "Indian Ocean", "destination": "Visakhapatnam Port (HPCL, India)", "distance": 1320.0, "risk_score": 0.10},
    {"source": "Indian Ocean", "destination": "Chennai Port (CPCL, India)", "distance": 1150.0, "risk_score": 0.10},
    {"source": "Indian Ocean", "destination": "Malacca Strait", "distance": 1600.0, "risk_score": 0.15},

    # Malacca Strait -> East Asia
    {"source": "Malacca Strait", "destination": "Singapore (Jurong Energy Hub)", "distance": 180.0, "risk_score": 0.10},
    {"source": "Singapore (Jurong Energy Hub)", "destination": "Ningbo-Zhoushan Port (China)", "distance": 2400.0, "risk_score": 0.15},
    {"source": "Singapore (Jurong Energy Hub)", "destination": "Yokohama Energy Gateway (Japan)", "distance": 2900.0, "risk_score": 0.15},

    # Alternate Bypass: Cape of Good Hope
    {"source": "Arabian Sea", "destination": "Cape of Good Hope", "distance": 4500.0, "risk_score": 0.05},
    {"source": "Strait of Hormuz", "destination": "Cape of Good Hope", "distance": 4800.0, "risk_score": 0.05},
    {"source": "Cape of Good Hope", "destination": "Atlantic Ocean", "distance": 3200.0, "risk_score": 0.05},
    {"source": "Atlantic Ocean", "destination": "Rotterdam Europoort (Netherlands)", "distance": 4100.0, "risk_score": 0.10},
    {"source": "Atlantic Ocean", "destination": "Antwerp Gateway (Belgium)", "distance": 4150.0, "risk_score": 0.10},
    {"source": "Atlantic Ocean", "destination": "Houston Oil Terminal (USA)", "distance": 4900.0, "risk_score": 0.10},
    {"source": "Bonny Light Terminal (Nigeria)", "destination": "Atlantic Ocean", "distance": 1800.0, "risk_score": 0.20},
]

class GeoShieldGraphClient:
    def __init__(self):
        """Initializes the connection to the Neo4j database with fallback."""
        uri = os.getenv("NEO4J_URI", "bolt://localhost:7687")
        user = os.getenv("NEO4J_USER", "neo4j")
        password = os.getenv("NEO4J_PASSWORD", "password")
        self.driver = None
        self.in_memory_edges = [dict(e) for e in DEFAULT_SHIPPING_GRAPH]
        
        try:
            self.driver = GraphDatabase.driver(uri, auth=(user, password))
        except Exception as e:
            print(f"Neo4j driver init standby: {e}")

    def close(self):
        """Closes the database connection if open."""
        if self.driver:
            try:
                self.driver.close()
            except Exception:
                pass

    def fetch_current_graph_state(self):
        """
        Queries Neo4j to extract shipping lanes, falling back to built-in shipping graph.
        """
        if not self.driver:
            return self.in_memory_edges

        query = """
        MATCH (start_node)-[r:CONNECTED_TO]->(end_node)
        RETURN 
            start_node.name AS source, 
            end_node.name AS destination, 
            r.distance AS distance, 
            r.risk_score AS risk_score
        """
        edges = []
        try:
            with self.driver.session() as session:
                result = session.run(query)
                for record in result:
                    edges.append({
                        "source": record["source"],
                        "destination": record["destination"],
                        "distance": record["distance"],
                        "risk_score": record["risk_score"]
                    })
        except Exception as e:
            print(f"Neo4j fetch error, using fallback shipping graph: {e}")

        return edges if edges else self.in_memory_edges

    def update_route_risk(self, source, destination, predicted_risk):
        """
        Updates risk score in Neo4j or in-memory fallback graph.
        """
        for edge in self.in_memory_edges:
            if edge["source"] == source and edge["destination"] == destination:
                edge["risk_score"] = predicted_risk

        if not self.driver:
            return predicted_risk

        query = """
        MATCH (a {name: $source})-[r:CONNECTED_TO]-(b {name: $destination})
        SET r.risk_score = $predicted_risk
        RETURN r.risk_score AS new_risk
        """
        try:
            with self.driver.session() as session:
                result = session.run(query, source=source, destination=destination, predicted_risk=predicted_risk)
                rec = result.single()
                return rec["new_risk"] if rec else predicted_risk
        except Exception as e:
            print(f"Neo4j update error, fallback stored in-memory: {e}")
            return predicted_risk

# =====================================================================
# LOCAL TESTING BLOCK
# =====================================================================
if __name__ == "__main__":
    # Ensure you have a Neo4j instance running locally or via AuraDB
    client = GeoShieldGraphClient()
    
    print("Attempting to fetch graph state...")
    try:
        current_edges = client.fetch_current_graph_state()
        print(f"Successfully retrieved {len(current_edges)} shipping lanes.")
        for edge in current_edges:
            print(edge)
    except Exception as e:
        print(f"Connection failed. Is Neo4j running? Error: {e}")
    finally:
        client.close()