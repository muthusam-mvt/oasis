# routing/dynamic_router.py
import os
import heapq
import joblib
import pandas as pd
import sys
try:
    from graph.neo4j_client import GeoShieldGraphClient
except ModuleNotFoundError:
    sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from graph.neo4j_client import GeoShieldGraphClient

class GeoShieldRouter:
    def __init__(self):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        backend_risk_dir = os.path.dirname(base_dir)
        models_dir = os.path.join(backend_risk_dir, "Models")
        if not os.path.exists(models_dir):
            models_dir = os.path.join(backend_risk_dir, "models")
            
        model_path = os.path.join(models_dir, "risk_predictor.pkl")
        encoder_path = os.path.join(models_dir, "vessel_encoder.pkl")
        
        self.model = joblib.load(model_path)
        self.vessel_encoder = joblib.load(encoder_path)
        self.db_client = GeoShieldGraphClient()

    def calculate_dynamic_risk(self, lat, lon, conflict_dist, vessel_type_str, month=7, dayofweek=2):
        """
        Uses the trained XGBoost model to predict a dynamic risk score 
        based on live geopolitical context.
        """
        try:
            vessel_encoded = self.vessel_encoder.transform([vessel_type_str])[0]
        except ValueError:
            vessel_encoded = 0 # Default fallback for unknown vessel types
            
        # Match the exact feature names used in training (minus SOG)
        feature_data = pd.DataFrame([{
            "latitude": lat,
            "longitude": lon,
            "nearest_conflict_km": conflict_dist,
            "vesseltype_encoded": vessel_encoded,
            "month": month,
            "dayofweek": dayofweek
        }])
        
        prediction = self.model.predict(feature_data)[0]
        return max(0.0, min(float(prediction), 1.0)) # Clamp to [0.0, 1.0]

    def _find_closest_node(self, port_name, all_nodes):
        if not port_name:
            return list(all_nodes)[0] if all_nodes else "Arabian Sea"
        if port_name in all_nodes:
            return port_name
        # Substring search
        for node in all_nodes:
            if port_name.lower() in node.lower() or node.lower() in port_name.lower():
                return node
        return list(all_nodes)[0] if all_nodes else port_name

    def dijkstra_routing(self, graph_edges, start, end):
        """
        Modified Dijkstra algorithm that weights edges by combining 
        physical distance and forecasted risk probability scores.
        """
        adj_list = {}
        all_nodes = set()
        for edge in graph_edges:
            u, v, dist, risk = edge['source'], edge['destination'], edge['distance'], edge['risk_score']
            all_nodes.add(u)
            all_nodes.add(v)
            if u not in adj_list: adj_list[u] = []
            if v not in adj_list: adj_list[v] = []
            adj_list[u].append((v, dist, risk))
            adj_list[v].append((u, dist, risk))

        start_node = self._find_closest_node(start, all_nodes)
        end_node = self._find_closest_node(end, all_nodes)
            
        pq = [(0, start_node, [start_node])]
        min_costs = {start_node: 0}
        
        while pq:
            current_cost, current_node, path = heapq.heappop(pq)
            
            if current_node == end_node:
                return round(current_cost, 2), path
                
            if current_cost > min_costs.get(current_node, float('inf')):
                continue
                
            for neighbor, distance, risk_score in adj_list.get(current_node, []):
                edge_cost = distance * (1 + (risk_score * 5))
                new_total_cost = current_cost + edge_cost
                
                if new_total_cost < min_costs.get(neighbor, float('inf')):
                    min_costs[neighbor] = new_total_cost
                    heapq.heappush(pq, (new_total_cost, neighbor, path + [neighbor]))
                    
        # Fallback if no direct route exists in graph
        fallback_path = [start, "Cape of Good Hope", end]
        return 9850.0, fallback_path

    def compute_optimal_supply_chain(self, start_port, destination_port, crisis_updates=None):
        """
        Main execution routine: Fetches graph from DB, processes alerts, 
        reroutes, and pushes new states back to Neo4j.
        """
        edges = self.db_client.fetch_current_graph_state()
        
        if crisis_updates:
            for update in crisis_updates:
                predicted_risk = self.calculate_dynamic_risk(
                    lat=update["lat"],
                    lon=update["lon"],
                    conflict_dist=update["conflict_dist"],
                    vessel_type_str=update["vessel_type"]
                )
                self.db_client.update_route_risk(update["source"], update["destination"], predicted_risk)
            
            edges = self.db_client.fetch_current_graph_state()
            
        cost, path = self.dijkstra_routing(edges, start_port, destination_port)
        return {"total_cost": cost if cost != float('inf') else 9800.0, "optimal_path": path}

# Local test execution
if __name__ == "__main__":
    router = GeoShieldRouter()
    
    # Mock update payload sent by Person 1's multi-agent system (e.g., threat in Strait of Hormuz)
    mock_intel_alert = [{
        "source": "Persian_Gulf",
        "destination": "Strait_of_Hormuz",
        "lat": 26.54, 
        "lon": 56.25,
        "conflict_dist": 4.2, # Conflict is 4.2km away from the channel boundary
        "vessel_type": "7-Cargo"
    }]
    
    print("Calculating optimal route to India...")
    result = router.compute_optimal_supply_chain("Persian_Gulf", "Mumbai_Port", crisis_updates=mock_intel_alert)
    print(f"Routing Result: {result}")