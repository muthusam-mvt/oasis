from fastapi import FastAPI
from pydantic import BaseModel
from typing import List, Optional
import uvicorn
import os
from Routing.dynamic_router import GeoShieldRouter
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="GeoShield Risk Engine API")

_raw_origins = os.environ.get("ALLOWED_ORIGINS", "*")
_allowed_origins: list[str] = [o.strip() for o in _raw_origins.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
router = GeoShieldRouter()

class CrisisUpdate(BaseModel):
    source: str
    destination: str
    lat: float
    lon: float
    conflict_dist: float
    vessel_type: str

class RouteRequest(BaseModel):
    start_port: str
    destination_port: str
    crisis_updates: Optional[List[CrisisUpdate]] = None

@app.post("/api/route")
def get_optimal_route(request: RouteRequest):
    updates = [u.dict() for u in request.crisis_updates] if request.crisis_updates else None
    result = router.compute_optimal_supply_chain(
        start_port=request.start_port,
        destination_port=request.destination_port,
        crisis_updates=updates
    )
    return result

if __name__ == "__main__":
    uvicorn.run("main_quant:app", host="0.0.0.0", port=8001, reload=True)