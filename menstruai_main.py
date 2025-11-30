"""
MenstruAI FastAPI Server - Masumi Network Compliant
CycleSync Menstrual Health Multi-Agent System
"""
import os
import uvicorn
import uuid
from dotenv import load_dotenv
from fastapi import FastAPI, Query, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, field_validator
from masumi.config import Config
from masumi.payment import Payment, Amount
from menstruai_crew import cyclesync_crew
from backend.utils.mock_db import db
from logging_config import setup_logging
from typing import Dict, Any, Optional
import json

# Configure logging
logger = setup_logging()

# Load environment variables
load_dotenv(override=True)

# Retrieve API Keys and URLs
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AIzaSyB6gYjQEt3oXJ7UHq8ZX8FxTxlxy6dejjc")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")  # Fallback for Masumi if needed
PAYMENT_SERVICE_URL = os.getenv("PAYMENT_SERVICE_URL")
PAYMENT_API_KEY = os.getenv("PAYMENT_API_KEY")
NETWORK = os.getenv("NETWORK")

# Set Gemini API key for agents
os.environ["GEMINI_API_KEY"] = GEMINI_API_KEY

logger.info("Starting MenstruAI application with configuration:")
logger.info(f"PAYMENT_SERVICE_URL: {PAYMENT_SERVICE_URL}")
logger.info(f"GEMINI_API_KEY configured: {'Yes' if GEMINI_API_KEY else 'No'}")

# Initialize FastAPI
app = FastAPI(
    title="MenstruAI - CycleSync API (Masumi Network Compliant)",
    description="Menstrual Health Multi-Agent System with Masumi payment integration for agent-to-agent collaboration",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# Add CORS middleware for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure appropriately for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─────────────────────────────────────────────────────────────────────────────
# Temporary in-memory job store (DO NOT USE IN PRODUCTION)
# ─────────────────────────────────────────────────────────────────────────────
jobs = {}
payment_instances = {}

# ─────────────────────────────────────────────────────────────────────────────
# Initialize Masumi Payment Config
# ─────────────────────────────────────────────────────────────────────────────
config = None
if PAYMENT_SERVICE_URL and PAYMENT_API_KEY:
    config = Config(
        payment_service_url=PAYMENT_SERVICE_URL,
        payment_api_key=PAYMENT_API_KEY
    )
    logger.info("Masumi payment configuration initialized")
else:
    logger.warning("Masumi payment not configured - running in demo mode")

# ─────────────────────────────────────────────────────────────────────────────
# Pydantic Models for API requests/responses
# ─────────────────────────────────────────────────────────────────────────────
class StartJobRequest(BaseModel):
    identifier_from_purchaser: str
    input_data: dict[str, str]
    
    class Config:
        json_schema_extra = {
            "example": {
                "identifier_from_purchaser": "user_12345",
                "input_data": {
                    "user_input": "I'm having terrible cramps and feeling really tired today. My period started 2 days ago.",
                    "user_id": "optional_user_id"
                }
            }
        }

class UserOnboardingRequest(BaseModel):
    name: str = Field(..., description="User's name")
    cycle_length: int = Field(28, ge=21, le=45, description="Average cycle length in days")
    last_period_date: str = Field(..., description="Last period start date (ISO format)")
    goals: list[str] = Field(default=[], description="Health goals like 'reduce_cramps', 'improve_energy'")
    wearable_connected: bool = Field(False, description="Whether wearable devices are connected")

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Sarah",
                "cycle_length": 28,
                "last_period_date": "2023-10-01",
                "goals": ["reduce_cramps", "improve_energy"],
                "wearable_connected": True
            }
        }

class QuickConsultRequest(BaseModel):
    user_input: str = Field(..., description="User's symptoms or questions")
    user_id: Optional[str] = Field(None, description="Optional user ID for tracking")

    class Config:
        json_schema_extra = {
            "example": {
                "user_input": "I have cramps and feel exhausted. What should I eat today?",
                "user_id": "user_123"
            }
        }

# ─────────────────────────────────────────────────────────────────────────────
# Core MenstruAI Task Execution
# ─────────────────────────────────────────────────────────────────────────────
async def execute_cyclesync_task(user_input: str, user_profile: Dict[str, Any] = None) -> Dict[str, Any]:
    """Execute CycleSync multi-agent consultation"""
    logger.info(f"Starting CycleSync consultation with input: {user_input[:100]}...")
    
    try:
        # Process through CycleSync crew
        result = cyclesync_crew.process_user_request(user_input, user_profile)
        logger.info("CycleSync consultation completed successfully")
        return result
    except Exception as e:
        logger.error(f"Error in CycleSync consultation: {e}")
        return {
            "status": "error",
            "message": f"Consultation failed: {str(e)}",
            "wallet_balance": db.get_wallet_balance()
        }

# ─────────────────────────────────────────────────────────────────────────────
# 1) Start Job (MIP-003: /start_job) - Masumi Network Standard
# ─────────────────────────────────────────────────────────────────────────────
@app.post("/start_job")
async def start_job(data: StartJobRequest):
    """Initiates a MenstruAI consultation job and creates a payment request"""
    try:
        job_id = str(uuid.uuid4())
        agent_identifier = os.getenv("AGENT_IDENTIFIER", "menstruai-cyclesync-v1")
        
        # Extract user input
        user_input = data.input_data.get("user_input", "")
        if not user_input:
            raise HTTPException(status_code=400, detail="user_input is required in input_data")
        
        logger.info(f"Starting MenstruAI job {job_id} with input: '{user_input[:100]}...'")
        
        # Store job info (Awaiting payment)
        jobs[job_id] = {
            "status": "awaiting_payment",
            "payment_status": "pending",
            "input_data": data.input_data,
            "result": None,
            "identifier_from_purchaser": data.identifier_from_purchaser,
            "job_type": "menstrual_health_consultation"
        }

        # If Masumi payment is configured, create payment request
        if config:
            # Define payment amounts for MenstruAI consultation
            payment_amount = os.getenv("PAYMENT_AMOUNT", "15000000")  # 15 ADA for consultation
            payment_unit = os.getenv("PAYMENT_UNIT", "lovelace")
            amounts = [Amount(amount=payment_amount, unit=payment_unit)]
            
            logger.info(f"Using payment amount: {payment_amount} {payment_unit}")
            
            # Create payment request
            payment = Payment(
                agent_identifier=agent_identifier,
                config=config,
                identifier_from_purchaser=data.identifier_from_purchaser,
                input_data=data.input_data,
                network=NETWORK
            )
            
            logger.info("Creating Masumi payment request...")
            payment_request = await payment.create_payment_request()
            blockchain_identifier = payment_request["data"]["blockchainIdentifier"]
            payment.payment_ids.add(blockchain_identifier)
            
            jobs[job_id]["blockchain_identifier"] = blockchain_identifier
            payment_instances[job_id] = payment
            
            # Set up payment callback
            async def payment_callback(blockchain_identifier: str):
                await handle_payment_status(job_id, blockchain_identifier)
            
            # Start payment monitoring
            await payment.start_status_monitoring(payment_callback)
            logger.info(f"Payment monitoring started for job {job_id}")
            
            return {
                "status": "success",
                "job_id": job_id,
                "blockchainIdentifier": blockchain_identifier,
                "submitResultTime": payment_request["data"]["submitResultTime"],
                "unlockTime": payment_request["data"]["unlockTime"],
                "externalDisputeUnlockTime": payment_request["data"]["externalDisputeUnlockTime"],
                "agentIdentifier": agent_identifier,
                "sellerVKey": os.getenv("SELLER_VKEY"),
                "identifierFromPurchaser": data.identifier_from_purchaser,
                "amounts": amounts,
                "input_hash": payment.input_hash,
                "payByTime": payment_request["data"]["payByTime"],
                "service_type": "menstrual_health_consultation"
            }
        else:
            # Demo mode - execute immediately without payment
            logger.info("Running in demo mode - executing consultation immediately")
            result = await execute_cyclesync_task(user_input)
            
            jobs[job_id]["status"] = "completed"
            jobs[job_id]["payment_status"] = "demo_mode"
            jobs[job_id]["result"] = result
            
            return {
                "status": "success",
                "job_id": job_id,
                "demo_mode": True,
                "result": result,
                "message": "Consultation completed in demo mode (no payment required)"
            }

    except Exception as e:
        logger.error(f"Error in start_job: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=400,
            detail=f"Failed to start MenstruAI consultation: {str(e)}"
        )

# ─────────────────────────────────────────────────────────────────────────────
# 2) Process Payment and Execute Consultation
# ─────────────────────────────────────────────────────────────────────────────
async def handle_payment_status(job_id: str, payment_id: str) -> None:
    """Execute CycleSync consultation after payment confirmation"""
    try:
        logger.info(f"Payment {payment_id} completed for job {job_id}, executing consultation...")
        
        # Update job status
        jobs[job_id]["status"] = "running"
        
        # Get user input and profile
        user_input = jobs[job_id]["input_data"].get("user_input", "")
        user_profile = db.get_user_profile()
        
        # Execute the consultation
        result = await execute_cyclesync_task(user_input, user_profile)
        logger.info(f"CycleSync consultation completed for job {job_id}")
        
        # Convert result to string for Masumi
        result_string = json.dumps(result) if isinstance(result, dict) else str(result)
        
        # Complete payment on Masumi
        await payment_instances[job_id].complete_payment(payment_id, result_string)
        logger.info(f"Payment completed for job {job_id}")
        
        # Update job status
        jobs[job_id]["status"] = "completed"
        jobs[job_id]["payment_status"] = "completed"
        jobs[job_id]["result"] = result
        
        # Cleanup
        if job_id in payment_instances:
            payment_instances[job_id].stop_status_monitoring()
            del payment_instances[job_id]
            
    except Exception as e:
        logger.error(f"Error processing payment {payment_id} for job {job_id}: {str(e)}")
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)
        
        # Cleanup on failure
        if job_id in payment_instances:
            payment_instances[job_id].stop_status_monitoring()
            del payment_instances[job_id]

# ─────────────────────────────────────────────────────────────────────────────
# 3) Check Job and Payment Status (MIP-003: /status)
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/status")
async def get_status(job_id: str):
    """Retrieve the current status of a MenstruAI consultation job"""
    logger.info(f"Checking status for job {job_id}")
    
    if job_id not in jobs:
        logger.warning(f"Job {job_id} not found")
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = jobs[job_id]
    
    # Update payment status if payment instance exists
    if job_id in payment_instances:
        try:
            status = await payment_instances[job_id].check_payment_status()
            job["payment_status"] = status.get("data", {}).get("status")
            logger.info(f"Updated payment status for job {job_id}: {job['payment_status']}")
        except Exception as e:
            logger.error(f"Error checking payment status: {str(e)}")
            job["payment_status"] = "error"
    
    return {
        "job_id": job_id,
        "status": job["status"],
        "payment_status": job["payment_status"],
        "result": job.get("result"),
        "service_type": job.get("job_type", "menstrual_health_consultation")
    }

# ─────────────────────────────────────────────────────────────────────────────
# 4) MenstruAI-Specific Endpoints
# ─────────────────────────────────────────────────────────────────────────────
@app.post("/onboard")
async def onboard_user(data: UserOnboardingRequest):
    """Onboard a new user by saving their profile and initializing wallet"""
    try:
        profile_data = {
            "name": data.name,
            "cycle_length": data.cycle_length,
            "last_period_date": data.last_period_date,
            "goals": data.goals,
            "wearable_connected": data.wearable_connected
        }
        
        success = db.save_user_profile(profile_data)
        if success:
            logger.info(f"User {data.name} onboarded successfully")
            return {
                "status": "success",
                "message": f"Welcome to MenstruAI, {data.name}!",
                "user_profile": db.get_user_profile(),
                "wallet_balance": db.get_wallet_balance()
            }
        else:
            raise HTTPException(status_code=500, detail="Failed to save user profile")
            
    except Exception as e:
        logger.error(f"Error in user onboarding: {e}")
        raise HTTPException(status_code=400, detail=f"Onboarding failed: {str(e)}")

@app.get("/profile")
async def get_user_profile():
    """Get current user profile and cycle information"""
    try:
        profile = db.get_user_profile()
        return {
            "user_profile": profile,
            "cycle_day": db.calculate_cycle_day(),
            "cycle_phase": db.get_cycle_phase(),
            "wallet_balance": db.get_wallet_balance()
        }
    except Exception as e:
        logger.error(f"Error getting profile: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve profile")

@app.post("/quick_consult")
async def quick_consultation(data: QuickConsultRequest):
    """Quick consultation without Masumi payment (demo mode)"""
    try:
        logger.info(f"Quick consultation request: {data.user_input[:100]}...")
        
        # Execute consultation directly
        user_profile = db.get_user_profile()
        result = await execute_cyclesync_task(data.user_input, user_profile)
        
        return {
            "status": "success",
            "consultation_result": result,
            "mode": "quick_consultation",
            "wallet_balance": db.get_wallet_balance()
        }
    except Exception as e:
        logger.error(f"Error in quick consultation: {e}")
        raise HTTPException(status_code=500, detail=f"Consultation failed: {str(e)}")

@app.get("/wallet")
async def get_wallet_info():
    """Get wallet balance and transaction history"""
    try:
        return {
            "balance": db.get_wallet_balance(),
            "currency": "USDM",
            "payment_history": db.get_payment_history()[-10:],  # Last 10 transactions
            "available_agents": cyclesync_crew.get_available_agents()
        }
    except Exception as e:
        logger.error(f"Error getting wallet info: {e}")
        raise HTTPException(status_code=500, detail="Failed to retrieve wallet information")

@app.get("/estimate_cost")
async def estimate_consultation_cost(symptoms: str):
    """Estimate consultation cost based on symptoms"""
    try:
        estimate = cyclesync_crew.estimate_consultation_cost(symptoms)
        return estimate
    except Exception as e:
        logger.error(f"Error estimating cost: {e}")
        raise HTTPException(status_code=500, detail="Failed to estimate cost")

# ─────────────────────────────────────────────────────────────────────────────
# 5) MIP-003 Required Endpoints: availability and input_schema
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/availability")
async def check_availability():
    """
    MIP-003 Compliance: Check if the server is operational
    This is a required endpoint for Masumi Network registration
    """
    return {
        "status": "available",
        "type": "masumi-agent",
        "agentIdentifier": os.getenv("AGENT_IDENTIFIER", "menstruai-cyclesync-v1"),
        "message": "MenstruAI CycleSync server is operational and ready to accept consultations."
    }

@app.get("/input_schema")
async def get_input_schema():
    """
    MIP-003 Compliance: Returns the expected input schema for /start_job endpoint
    This tells Masumi Network what inputs this agent expects
    """
    return {
        "input_data": [
            {
                "id": "user_input",
                "type": "string",
                "name": "Symptoms & Questions",
                "data": {
                    "description": "Describe your menstrual health symptoms, concerns, or questions. Include your current cycle day if known.",
                    "placeholder": "e.g., I'm on day 14 of my cycle and experiencing cramps and fatigue..."
                }
            },
            {
                "id": "user_id",
                "type": "string",
                "name": "User ID (Optional)",
                "data": {
                    "description": "Optional user identifier for tracking consultations",
                    "placeholder": "user_12345"
                }
            }
        ]
    }

# ─────────────────────────────────────────────────────────────────────────────
# 6) Health and Info Endpoints
# ─────────────────────────────────────────────────────────────────────────────
@app.get("/health")
async def health_check():
    """Health check endpoint for monitoring"""
    return {
        "status": "healthy",
        "service": "MenstruAI CycleSync",
        "version": "1.0.0",
        "masumi_configured": config is not None,
        "gemini_configured": bool(GEMINI_API_KEY)
    }

@app.get("/info")
async def service_info():
    """Service information and capabilities"""
    return {
        "service_name": "MenstruAI - CycleSync",
        "description": "Menstrual Health Multi-Agent System",
        "version": "1.0.0",
        "capabilities": [
            "Menstrual health risk assessment",
            "Cycle-synced nutrition guidance", 
            "Movement and exercise recommendations",
            "Agent-to-agent payments via Masumi Network",
            "Privacy-preserving health analysis"
        ],
        "available_agents": list(cyclesync_crew.get_available_agents().keys()),
        "masumi_network_compatible": True,
        "payment_currency": "ADA/USDM"
    }

@app.get("/payment-information")
async def get_payment_information():
    """Payment information endpoint (Masumi standard)"""
    return {
        "agentic_service_api_endpoint": f"http://localhost:8000",  # Update for production
        "price": os.getenv("PAYMENT_AMOUNT", "15000000"),
        "token_type": os.getenv("PAYMENT_UNIT", "lovelace"),
        "service_description": "MenstruAI - Comprehensive menstrual health consultation",
        "agent_identifier": os.getenv("AGENT_IDENTIFIER", "menstruai-cyclesync-v1")
    }

# ─────────────────────────────────────────────────────────────────────────────
# Run the application
# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app, 
        host="0.0.0.0", 
        port=8002,  # Use port 8002 to avoid conflicts
        log_level="info",
        reload=False  # Disable reload to avoid multiprocessing issues
    )