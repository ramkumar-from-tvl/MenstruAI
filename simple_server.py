#!/usr/bin/env python3
"""
MenstruAI Simple Server - Auto-Payment Simulation
Simplified version that reduces logging spam from Masumi payment monitoring
"""
import os
import uuid
import asyncio
import hashlib
import re
import time
from datetime import datetime
from typing import Optional, Dict, Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

try:
    import httpx
    HTTPX_AVAILABLE = True
except ImportError:
    HTTPX_AVAILABLE = False

# Project-specific imports (adjust path if needed)
from crewai import Task, Crew, LLM
from backend.agents import MenstruAIAgents
from backend.utils.mock_db import MockDB

load_dotenv()

# ============================================================================
# CONFIGURATION (env vars) - Simplified without Masumi
# ============================================================================
AGENT_IDENTIFIER = os.getenv("AGENT_IDENTIFIER", "menstruai-multi-agent-v1")
PAYMENT_AMOUNT = os.getenv("PAYMENT_AMOUNT", "11000000")

# ============================================================================
# MODELS
# ============================================================================
class PaymentSimulationRequest(BaseModel):
    purchaser_key: str
    agent_type: str = "a1"  # Default to agent a1

class ConsultationRequest(BaseModel):
    age: int
    symptoms: str
    duration_days: int
    pain_level: int
    selected_agent: str = "a1"

# ============================================================================
# STORAGE
# ============================================================================
jobs_storage: Dict[str, Dict[str, Any]] = {}

# Database instance
db = MockDB()

# ============================================================================
# UTILITIES
# ============================================================================
def generate_hex_identifier(identifier: str) -> str:
    """Generate valid hex identifier for payment simulation"""
    # Create SHA-256 hash
    hash_obj = hashlib.sha256(identifier.encode())
    hex_digest = hash_obj.hexdigest()
    # Return first 24 characters (valid hex length)
    return hex_digest[:24]

def create_mock_payment_request(identifier_from_purchaser: str, agent_type: str) -> Dict[str, Any]:
    """
    Create mock payment request for demo purposes
    """
    try:
        # Generate deterministic payment ID from purchaser identifier
        payment_id = generate_hex_identifier(f"{identifier_from_purchaser}_{agent_type}_{time.time()}")
        
        # Simulate payment creation
        payment_data = {
            "payment_id": payment_id,
            "status": "pending",
            "amount": PAYMENT_AMOUNT,
            "agent_type": agent_type,
            "purchaser_key": identifier_from_purchaser,
            "created_at": datetime.now().isoformat(),
            "qr_code": f"payment://simulate/{payment_id}",
            "payment_url": f"http://localhost:8001/simulate_payment?payment_id={payment_id}"
        }
        
        return payment_data
        
    except Exception as e:
        print(f"Error creating mock payment: {e}")
        return {
            "payment_id": str(uuid.uuid4()),
            "status": "error",
            "error": str(e)
        }

# ============================================================================
# FASTAPI APP
# ============================================================================
app = FastAPI(title="MenstruAI Simple Server", version="1.0.0")

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8081", "http://127.0.0.1:8081"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# ROUTES
# ============================================================================

@app.get("/")
async def root():
    return {
        "message": "MenstruAI Simple Server - Auto-Payment Simulation",
        "version": "1.0.0",
        "status": "running",
        "timestamp": datetime.now().isoformat(),
        "masumi_monitoring": "disabled (reduced logging)"
    }

@app.post("/simulate_payment")
async def simulate_payment(request: PaymentSimulationRequest):
    """
    Simulate payment creation and immediately mark as confirmed for demo
    """
    try:
        # Create payment request
        payment_data = create_mock_payment_request(request.purchaser_key, request.agent_type)
        
        if payment_data.get("status") == "error":
            raise HTTPException(status_code=500, detail=payment_data.get("error"))
        
        payment_id = payment_data["payment_id"]
        
        # Create job entry
        job_id = str(uuid.uuid4())
        jobs_storage[job_id] = {
            "job_id": job_id,
            "status": "payment_confirmed",
            "payment_id": payment_id,
            "payment_status": "confirmed",  # Auto-confirm for demo
            "agent_type": request.agent_type,
            "purchaser_key": request.purchaser_key,
            "created_at": datetime.now().isoformat(),
            "payment_data": payment_data
        }
        
        print(f"✅ Auto-simulated payment for agent {request.agent_type}")
        
        return {
            "success": True,
            "job_id": job_id,
            "payment_id": payment_id,
            "status": "payment_confirmed",
            "message": f"Payment simulation completed for agent {request.agent_type}",
            "payment_data": payment_data
        }
        
    except Exception as e:
        print(f"❌ Payment simulation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Payment simulation failed: {str(e)}")

@app.get("/job_status/{job_id}")
async def get_job_status(job_id: str):
    """Get status of a specific job"""
    if job_id not in jobs_storage:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs_storage[job_id]
    
    # Auto-progress job if payment is confirmed and consultation hasn't started
    if job["status"] == "payment_confirmed" and "consultation_started" not in job:
        job["status"] = "running_consultation"
        job["consultation_started"] = datetime.now().isoformat()
        print(f"🤖 Starting consultation for agent {job['agent_type']}")
        
        # Simulate consultation completion after a short delay
        asyncio.create_task(complete_consultation_later(job_id))
    
    return job

async def complete_consultation_later(job_id: str):
    """Complete consultation after a delay"""
    await asyncio.sleep(3)  # Short delay for demo
    
    if job_id in jobs_storage:
        job = jobs_storage[job_id]
        agent_type = job.get("agent_type", "a1")
        
        # Mock consultation result based on agent type
        if agent_type == "a1":
            result = {
                "agent": "Menstrual Health Specialist",
                "analysis": "Based on your symptoms, this appears to be normal menstrual discomfort. The pain level and duration you described are within typical ranges.",
                "recommendations": [
                    "Apply heat therapy to lower abdomen",
                    "Stay hydrated and maintain regular meals",
                    "Consider gentle exercise like walking",
                    "Track your cycle for patterns"
                ],
                "severity": "mild",
                "confidence": 0.85
            }
        elif agent_type == "a2":
            result = {
                "agent": "Fertility Consultant",
                "analysis": "Your cycle patterns suggest regular ovulation. The symptoms align with typical luteal phase changes.",
                "recommendations": [
                    "Continue tracking basal body temperature",
                    "Monitor cervical mucus changes",
                    "Maintain healthy diet rich in folate",
                    "Consider prenatal vitamins if trying to conceive"
                ],
                "severity": "informational",
                "confidence": 0.88
            }
        else:  # a3
            result = {
                "agent": "Women's Wellness Coach",
                "analysis": "Your symptoms indicate you could benefit from lifestyle adjustments to improve overall menstrual wellness.",
                "recommendations": [
                    "Practice stress-reduction techniques",
                    "Ensure adequate sleep (7-9 hours)",
                    "Include anti-inflammatory foods in diet",
                    "Consider yoga or meditation"
                ],
                "severity": "mild",
                "confidence": 0.82
            }
        
        job["status"] = "completed"
        job["result"] = result
        job["completed_at"] = datetime.now().isoformat()
        print(f"✅ Consultation completed for agent {agent_type}")

@app.post("/consultation")
async def create_consultation(request: ConsultationRequest):
    """
    Create a new consultation with automatic payment simulation
    """
    try:
        # Auto-generate purchaser key
        purchaser_key = generate_hex_identifier(f"user_{request.age}_{int(time.time())}")
        
        # Create payment simulation request
        payment_request = PaymentSimulationRequest(
            purchaser_key=purchaser_key,
            agent_type=request.selected_agent
        )
        
        # Simulate payment
        payment_result = await simulate_payment(payment_request)
        
        if not payment_result.get("success"):
            raise HTTPException(status_code=500, detail="Payment simulation failed")
        
        job_id = payment_result["job_id"]
        
        # Store consultation data in the job
        jobs_storage[job_id].update({
            "consultation_data": {
                "age": request.age,
                "symptoms": request.symptoms,
                "duration_days": request.duration_days,
                "pain_level": request.pain_level,
                "selected_agent": request.selected_agent
            }
        })
        
        return {
            "success": True,
            "job_id": job_id,
            "payment_id": payment_result["payment_id"],
            "status": "payment_confirmed",
            "message": f"Consultation created with auto-payment for {request.selected_agent}"
        }
        
    except Exception as e:
        print(f"❌ Consultation creation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Consultation creation failed: {str(e)}")

# Individual agent endpoints
@app.get("/a1")
async def agent_a1_status():
    return {"agent": "a1", "name": "Menstrual Health Specialist", "status": "ready"}

@app.get("/a2") 
async def agent_a2_status():
    return {"agent": "a2", "name": "Fertility Consultant", "status": "ready"}

@app.get("/a3")
async def agent_a3_status():
    return {"agent": "a3", "name": "Women's Wellness Coach", "status": "ready"}

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "version": "1.0.0",
        "active_jobs": len(jobs_storage),
        "masumi_spam_monitoring": "disabled"
    }

# ============================================================================
# STARTUP
# ============================================================================
if __name__ == "__main__":
    import uvicorn
    print("🚀 Starting MenstruAI Simple Server...")
    print("💡 Masumi payment monitoring disabled to reduce log spam")
    print("🎯 Auto-payment simulation enabled")
    uvicorn.run(app, host="0.0.0.0", port=8001)