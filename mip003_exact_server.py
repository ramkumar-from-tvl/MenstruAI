#!/usr/bin/env python3
"""
MenstruAI MIP-003 EXACT Specification Server
Real Masumi payment integration - waits for payment confirmation before processing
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

# Masumi Payment Integration - Real payment system
try:
    from masumi.config import Config
    from masumi.payment import Payment, Amount
    MASUMI_AVAILABLE = True
except Exception:
    MASUMI_AVAILABLE = False

load_dotenv()

# ============================================================================
# CONFIGURATION (env vars)
# ============================================================================
PAYMENT_SERVICE_URL = os.getenv("PAYMENT_SERVICE_URL")
PAYMENT_API_KEY = os.getenv("PAYMENT_API_KEY")
AGENT_IDENTIFIER = os.getenv("AGENT_IDENTIFIER", "menstruai-multi-agent-v1")
SELLER_VKEY = os.getenv("SELLER_VKEY", "addr1qxlkjl23k4jlksdjfl234jlksdf")
NETWORK = os.getenv("NETWORK", "Preprod")
PAYMENT_AMOUNT = os.getenv("PAYMENT_AMOUNT", "11000000")
PAYMENT_UNIT = os.getenv("PAYMENT_UNIT", "lovelace")

masumi_config = None
payment_instances: Dict[str, Any] = {}

if MASUMI_AVAILABLE and PAYMENT_SERVICE_URL and PAYMENT_API_KEY:
    try:
        masumi_config = Config(payment_service_url=PAYMENT_SERVICE_URL, payment_api_key=PAYMENT_API_KEY)
    except Exception:
        MASUMI_AVAILABLE = False

# ============================================================================
# Pydantic models
# ============================================================================
class StartJobRequest(BaseModel):
    identifier_from_purchaser: str
    input_data: Optional[Dict[str, Any]] = None

class StartJobResponse(BaseModel):
    id: str
    status: str
    job_id: str
    blockchainIdentifier: str
    payByTime: int
    submitResultTime: int
    unlockTime: int
    externalDisputeUnlockTime: int
    agentIdentifier: str
    sellerVKey: str
    identifierFromPurchaser: str
    input_hash: str

class StatusResponse(BaseModel):
    id: str
    job_id: str
    status: str
    input_schema: Optional[Dict[str, Any]] = None
    result: Optional[str] = None

class AvailabilityResponse(BaseModel):
    status: str
    type: str
    message: Optional[str] = None

class ProvideInputRequest(BaseModel):
    job_id: str
    status_id: str
    input_data: Optional[Dict[str, Any]] = None
    input_groups: Optional[Dict[str, Dict[str, Any]]] = None

class ProvideInputResponse(BaseModel):
    status: str
    input_hash: str
    signature: str

# ============================================================================
# Utilities & state
# ============================================================================
jobs_storage: Dict[str, Dict[str, Any]] = {}
agents_factory = MenstruAIAgents()

HEX_RE = re.compile(r'^[0-9a-fA-F]+$')

def is_hex_string(s: Optional[str]) -> bool:
    return bool(s and HEX_RE.fullmatch(s))

def to_purchaser_hex(identifier: str) -> str:
    # Masumi requires identifierFromPurchaser to be 14-26 characters hex
    full_hash = hashlib.sha256(identifier.encode()).hexdigest()
    # Truncate to 26 characters (max allowed by Masumi)
    return full_hash[:26]

def generate_input_hash(input_data: Dict[str, Any]) -> str:
    input_str = str(input_data) if input_data else ""
    return hashlib.md5(input_str.encode()).hexdigest()

def generate_signature() -> str:
    return hashlib.sha256(str(uuid.uuid4()).encode()).hexdigest()

def get_seller_vkey() -> str:
    return SELLER_VKEY

def get_agent_identifier() -> str:
    return AGENT_IDENTIFIER

def get_gemini_llm():
    gemini_api_key = os.getenv("GEMINI_API_KEY", os.getenv("GOOGLE_API_KEY", ""))
    os.environ["GOOGLE_API_KEY"] = gemini_api_key
    return LLM(model="gemini/gemini-2.0-flash-exp", api_key=gemini_api_key, temperature=0.7)

# ============================================================================
# Masumi payment helper
# ============================================================================
async def create_real_payment_request(identifier_from_purchaser: str, input_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Create payment request via Masumi Payment SDK.
    If identifier_from_purchaser is not hex, convert deterministically to sha256 hex.
    """
    if not MASUMI_AVAILABLE or not masumi_config:
        raise HTTPException(status_code=503, detail="Payment service unavailable - Masumi not configured")

    purchaser_to_send = identifier_from_purchaser
    if not is_hex_string(identifier_from_purchaser):
        converted = to_purchaser_hex(identifier_from_purchaser)
        print(f"[payment] identifier_from_purchaser '{identifier_from_purchaser}' is not hex. Converting -> '{converted}'")
        purchaser_to_send = converted

    try:
        # Initialize Payment with correct parameters
        payment = Payment(
            agent_identifier=AGENT_IDENTIFIER,
            config=masumi_config,
            identifier_from_purchaser=purchaser_to_send,
            input_data=input_data,
            network=NETWORK
        )
        
        # Create payment request - this calls the Payment Service
        payment_request = await payment.create_payment_request()
        
        # Extract blockchain identifier
        blockchain_identifier = payment_request.get("data", {}).get("blockchainIdentifier")
        if not blockchain_identifier:
            raise ValueError("No blockchainIdentifier in payment response")
        
        # Track this payment
        if hasattr(payment, 'payment_ids'):
            payment.payment_ids.add(blockchain_identifier)

        return {
            "payment_instance": payment,
            "payment_request": payment_request,
            "blockchain_identifier": blockchain_identifier,
            "real_payment": True
        }
        
    except Exception as e:
        print(f"[payment] Error creating payment request: {str(e)}")
        print(f"[payment] Error type: {type(e).__name__}")
        print(f"[payment] Payment Service URL: {PAYMENT_SERVICE_URL}")
        print(f"[payment] Agent Identifier: {AGENT_IDENTIFIER}")
        raise HTTPException(status_code=500, detail=f"Payment request failed: {str(e)}")

async def handle_payment_confirmation(job_id: str, blockchain_identifier: str, process_func, input_data: Dict[str, Any]):
    """Handle payment confirmation and start job processing"""
    try:
        if job_id in jobs_storage:
            jobs_storage[job_id]["payment_status"] = "confirmed"
            jobs_storage[job_id]["status"] = "running"

        # Process the job after payment is confirmed
        await process_func(job_id, input_data)

        # Complete the payment after job processing
        if job_id in payment_instances and payment_instances[job_id]["real_payment"]:
            try:
                result = jobs_storage[job_id].get("result", "Processing completed")
                result_string = result.raw if hasattr(result, "raw") else str(result)
                await payment_instances[job_id]["payment_instance"].complete_payment(blockchain_identifier, result_string)
            except Exception as e:
                print(f"[payment] failed to complete payment callback: {e}")

    except Exception as e:
        print(f"[payment] error handling payment confirmation: {e}")
        if job_id in jobs_storage:
            jobs_storage[job_id]["status"] = "failed"
            jobs_storage[job_id]["error"] = str(e)

# ============================================================================
# Job processors
# ============================================================================
async def process_menstrual_health_job(job_id: str, input_data: Dict[str, Any]):
    try:
        jobs_storage[job_id]["status"] = "running"
        clinical_agent = agents_factory.create_clinical_sentinel()
        nutritionist_agent = agents_factory.create_functional_nutritionist()
        somatic_agent = agents_factory.create_somatic_coach()

        user_input = input_data.get("user_input") or input_data.get("prompt") or str(input_data)

        clinical_task = Task(description=f"As the Clinical Sentinel, assess: {user_input}", agent=clinical_agent, expected_output="Clinical risk assessment")
        nutritionist_task = Task(description=f"As the Functional Nutritionist, provide: {user_input}", agent=nutritionist_agent, expected_output="Nutrition recommendations")
        somatic_task = Task(description=f"As the Somatic Movement Coach, provide: {user_input}", agent=somatic_agent, expected_output="Movement recommendations")

        crew = Crew(agents=[clinical_agent, nutritionist_agent, somatic_agent], tasks=[clinical_task, nutritionist_task, somatic_task], verbose=True, memory=False, planning=False)
        result = crew.kickoff()
        output = result.raw if hasattr(result, "raw") else str(result)

        jobs_storage[job_id]["status"] = "completed"
        jobs_storage[job_id]["result"] = output
        jobs_storage[job_id]["completed_at"] = datetime.now().isoformat()
    except Exception as e:
        jobs_storage[job_id]["status"] = "failed"
        jobs_storage[job_id]["error"] = str(e)
        jobs_storage[job_id]["failed_at"] = datetime.now().isoformat()

async def process_clinical_job(job_id: str, input_data: Dict[str, Any]):
    try:
        jobs_storage[job_id]["status"] = "running"
        clinical_agent = agents_factory.create_clinical_sentinel()
        user_input = input_data.get("symptoms") or input_data.get("user_input") or input_data.get("prompt") or str(input_data)

        clinical_task = Task(description=f"As the Clinical Sentinel, assess: {user_input}", agent=clinical_agent, expected_output="Clinical risk assessment")
        crew = Crew(agents=[clinical_agent], tasks=[clinical_task], verbose=True, memory=False, planning=False)
        result = crew.kickoff()
        output = result.raw if hasattr(result, "raw") else str(result)

        jobs_storage[job_id]["status"] = "completed"
        jobs_storage[job_id]["result"] = output
        jobs_storage[job_id]["completed_at"] = datetime.now().isoformat()
    except Exception as e:
        jobs_storage[job_id]["status"] = "failed"
        jobs_storage[job_id]["error"] = str(e)
        jobs_storage[job_id]["failed_at"] = datetime.now().isoformat()

async def process_nutrition_job(job_id: str, input_data: Dict[str, Any]):
    try:
        jobs_storage[job_id]["status"] = "running"
        nutritionist_agent = agents_factory.create_functional_nutritionist()
        user_input = input_data.get("dietary_concerns") or input_data.get("user_input") or input_data.get("prompt") or str(input_data)

        nutritionist_task = Task(description=f"As the Functional Nutritionist, provide: {user_input}", agent=nutritionist_agent, expected_output="Nutrition recommendations")
        crew = Crew(agents=[nutritionist_agent], tasks=[nutritionist_task], verbose=True, memory=False, planning=False)
        result = crew.kickoff()
        output = result.raw if hasattr(result, "raw") else str(result)

        jobs_storage[job_id]["status"] = "completed"
        jobs_storage[job_id]["result"] = output
        jobs_storage[job_id]["completed_at"] = datetime.now().isoformat()
    except Exception as e:
        jobs_storage[job_id]["status"] = "failed"
        jobs_storage[job_id]["error"] = str(e)
        jobs_storage[job_id]["failed_at"] = datetime.now().isoformat()

async def process_somatic_job(job_id: str, input_data: Dict[str, Any]):
    try:
        jobs_storage[job_id]["status"] = "running"
        somatic_agent = agents_factory.create_somatic_coach()
        user_input = input_data.get("movement_concerns") or input_data.get("user_input") or input_data.get("prompt") or str(input_data)

        somatic_task = Task(description=f"As the Somatic Movement Coach, provide: {user_input}", agent=somatic_agent, expected_output="Movement recommendations")
        crew = Crew(agents=[somatic_agent], tasks=[somatic_task], verbose=True, memory=False, planning=False)
        result = crew.kickoff()
        output = result.raw if hasattr(result, "raw") else str(result)

        jobs_storage[job_id]["status"] = "completed"
        jobs_storage[job_id]["result"] = output
        jobs_storage[job_id]["completed_at"] = datetime.now().isoformat()
    except Exception as e:
        jobs_storage[job_id]["status"] = "failed"
        jobs_storage[job_id]["error"] = str(e)
        jobs_storage[job_id]["failed_at"] = datetime.now().isoformat()

# ============================================================================
# FastAPI app + routes
# ============================================================================
app = FastAPI(title="MenstruAI MIP-003 EXACT Specification Server", version="3.0.0")

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"], expose_headers=["*"], max_age=3600)

# ============================================================================
# DIAGNOSTIC ENDPOINTS
# ============================================================================
@app.get("/debug/payment-service")
async def debug_payment_service():
    """Diagnostic endpoint to check payment service connectivity"""
    if not PAYMENT_SERVICE_URL:
        return {"error": "PAYMENT_SERVICE_URL not configured"}
    
    if not HTTPX_AVAILABLE:
        return {
            "error": "httpx not available - install with: pip install httpx",
            "payment_service_url": PAYMENT_SERVICE_URL,
            "agent_identifier": AGENT_IDENTIFIER,
            "network": NETWORK,
            "masumi_available": MASUMI_AVAILABLE,
            "masumi_config": masumi_config is not None
        }
    
    try:
        async with httpx.AsyncClient() as client:
            health_url = f"{PAYMENT_SERVICE_URL.rstrip('/')}/health"
            response = await client.get(health_url, timeout=5.0)
            return {
                "status": "connected",
                "payment_service_url": PAYMENT_SERVICE_URL,
                "health_response": response.json() if response.headers.get("content-type", "").startswith("application/json") else response.text,
                "http_status": response.status_code,
                "agent_identifier": AGENT_IDENTIFIER,
                "network": NETWORK,
                "masumi_available": MASUMI_AVAILABLE,
                "masumi_config": masumi_config is not None
            }
    except Exception as e:
        return {
            "status": "failed",
            "payment_service_url": PAYMENT_SERVICE_URL,
            "error": str(e),
            "error_type": type(e).__name__,
            "agent_identifier": AGENT_IDENTIFIER,
            "network": NETWORK,
            "masumi_available": MASUMI_AVAILABLE,
            "masumi_config": masumi_config is not None
        }

# ----- a1 clinical -----
@app.post("/a1/start_job", response_model=StartJobResponse)
async def start_clinical_job(request: StartJobRequest):
    job_id = f"clinical_{uuid.uuid4().hex[:8]}"
    status_id = str(uuid.uuid4())

    # Create real payment request
    try:
        payment_data = await create_real_payment_request(request.identifier_from_purchaser, request.input_data or {})
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Payment request failed: {e}")

    payment_instances[job_id] = payment_data

    job_record = {
        "job_id": job_id,
        "identifier_from_purchaser": request.identifier_from_purchaser,
        "input_data": request.input_data,
        "status": "awaiting_payment",
        "payment_status": "pending",
        "agent_type": "clinical_sentinel",
        "real_payment": payment_data["real_payment"],
        "created_at": datetime.now().isoformat(),
        "blockchain_identifier": payment_data["blockchain_identifier"],
        "pay_by_time": payment_data["payment_request"]["data"]["payByTime"],
        "submit_result_time": payment_data["payment_request"]["data"]["submitResultTime"],
        "unlock_time": payment_data["payment_request"]["data"]["unlockTime"],
        "external_dispute_unlock_time": payment_data["payment_request"]["data"]["externalDisputeUnlockTime"],
        "input_hash": generate_input_hash(request.input_data or {})
    }
    jobs_storage[job_id] = job_record

    # Start payment monitoring - job will start ONLY after payment is confirmed
    async def payment_callback(blockchain_id: str):
        await handle_payment_confirmation(job_id, blockchain_id, process_clinical_job, request.input_data or {})

    await payment_data["payment_instance"].start_status_monitoring(payment_callback)

    return StartJobResponse(
        id=status_id,
        status="success",
        job_id=job_id,
        blockchainIdentifier=job_record["blockchain_identifier"],
        payByTime=job_record["pay_by_time"],
        submitResultTime=job_record["submit_result_time"],
        unlockTime=job_record["unlock_time"],
        externalDisputeUnlockTime=job_record["external_dispute_unlock_time"],
        agentIdentifier="menstruai-clinical-sentinel",
        sellerVKey=get_seller_vkey(),
        identifierFromPurchaser=request.identifier_from_purchaser,
        input_hash=job_record["input_hash"]
    )

@app.get("/a1/status", response_model=StatusResponse)
async def get_clinical_status(job_id: str = Query(...)):
    if job_id not in jobs_storage:
        raise HTTPException(status_code=404, detail="Job not found")
    job = jobs_storage[job_id]
    return StatusResponse(id=str(uuid.uuid4()), job_id=job_id, status=job["status"], result=job.get("result"))

@app.get("/a1/availability")
async def get_clinical_availability():
    return {"status": "available", "type": "masumi-agent", "message": "Clinical Sentinel Agent ready for menstrual health risk assessment"}

@app.get("/a1/input_schema")
async def get_clinical_input_schema():
    return {
        "input_data": [
            {"id": "symptoms", "type": "string", "name": "Current Symptoms", "data": {"description": "Describe your current menstrual health symptoms or concerns"}},
            {"id": "cycle_day", "type": "number", "name": "Current Cycle Day", "data": {"description": "What day of your menstrual cycle are you on? (1-35)"}},
            {"id": "pain_level", "type": "option", "name": "Pain Level", "data": {"values": ["None", "Mild", "Moderate", "Severe"], "description": "Rate your current pain level"}} 
        ]
    }

# ----- a2 nutrition -----
@app.post("/a2/start_job", response_model=StartJobResponse)
async def start_nutrition_job(request: StartJobRequest):
    job_id = f"nutrition_{uuid.uuid4().hex[:8]}"
    status_id = str(uuid.uuid4())

    # Create real payment request
    try:
        payment_data = await create_real_payment_request(request.identifier_from_purchaser, request.input_data or {})
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Payment request failed: {e}")

    payment_instances[job_id] = payment_data

    job_record = {
        "job_id": job_id,
        "identifier_from_purchaser": request.identifier_from_purchaser,
        "input_data": request.input_data,
        "status": "awaiting_payment",
        "payment_status": "pending",
        "agent_type": "functional_nutritionist",
        "real_payment": payment_data["real_payment"],
        "created_at": datetime.now().isoformat(),
        "blockchain_identifier": payment_data["blockchain_identifier"],
        "pay_by_time": payment_data["payment_request"]["data"]["payByTime"],
        "submit_result_time": payment_data["payment_request"]["data"]["submitResultTime"],
        "unlock_time": payment_data["payment_request"]["data"]["unlockTime"],
        "external_dispute_unlock_time": payment_data["payment_request"]["data"]["externalDisputeUnlockTime"],
        "input_hash": generate_input_hash(request.input_data or {})
    }
    jobs_storage[job_id] = job_record

    # Start payment monitoring - job will start ONLY after payment is confirmed
    async def payment_callback(blockchain_id: str):
        await handle_payment_confirmation(job_id, blockchain_id, process_nutrition_job, request.input_data or {})

    await payment_data["payment_instance"].start_status_monitoring(payment_callback)

    return StartJobResponse(
        id=status_id,
        status="success",
        job_id=job_id,
        blockchainIdentifier=job_record["blockchain_identifier"],
        payByTime=job_record["pay_by_time"],
        submitResultTime=job_record["submit_result_time"],
        unlockTime=job_record["unlock_time"],
        externalDisputeUnlockTime=job_record["external_dispute_unlock_time"],
        agentIdentifier="menstruai-functional-nutritionist",
        sellerVKey=get_seller_vkey(),
        identifierFromPurchaser=request.identifier_from_purchaser,
        input_hash=job_record["input_hash"]
    )

@app.get("/a2/status", response_model=StatusResponse)
async def get_nutrition_status(job_id: str = Query(...)):
    if job_id not in jobs_storage:
        raise HTTPException(status_code=404, detail="Job not found")
    job = jobs_storage[job_id]
    return StatusResponse(id=str(uuid.uuid4()), job_id=job_id, status=job["status"], result=job.get("result"))

@app.get("/a2/availability")
async def get_nutrition_availability():
    return {"status": "available", "type": "masumi-agent", "message": "Functional Nutritionist Agent ready for cycle-synced nutrition guidance"}

@app.get("/a2/input_schema")
async def get_nutrition_input_schema():
    return {
        "input_data": [
            {"id": "dietary_concerns", "type": "string", "name": "Dietary Concerns", "data": {"description": "Describe your nutrition questions or dietary concerns related to your cycle"}},
            {"id": "cycle_phase", "type": "option", "name": "Current Cycle Phase", "data": {"values": ["Menstrual", "Follicular", "Ovulation", "Luteal", "Not Sure"], "description": "What phase of your cycle are you currently in?"}},
            {"id": "current_diet", "type": "string", "name": "Current Diet Style", "data": {"description": "Describe your current eating pattern (e.g., vegetarian, keto, no restrictions)"}}
        ]
    }

# ----- a3 somatic -----
@app.post("/a3/start_job", response_model=StartJobResponse)
async def start_somatic_job(request: StartJobRequest):
    job_id = f"somatic_{uuid.uuid4().hex[:8]}"
    status_id = str(uuid.uuid4())

    # Create real payment request
    try:
        payment_data = await create_real_payment_request(request.identifier_from_purchaser, request.input_data or {})
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Payment request failed: {e}")

    payment_instances[job_id] = payment_data

    job_record = {
        "job_id": job_id,
        "identifier_from_purchaser": request.identifier_from_purchaser,
        "input_data": request.input_data,
        "status": "awaiting_payment",
        "payment_status": "pending",
        "agent_type": "somatic_movement_coach",
        "real_payment": payment_data["real_payment"],
        "created_at": datetime.now().isoformat(),
        "blockchain_identifier": payment_data["blockchain_identifier"],
        "pay_by_time": payment_data["payment_request"]["data"]["payByTime"],
        "submit_result_time": payment_data["payment_request"]["data"]["submitResultTime"],
        "unlock_time": payment_data["payment_request"]["data"]["unlockTime"],
        "external_dispute_unlock_time": payment_data["payment_request"]["data"]["externalDisputeUnlockTime"],
        "input_hash": generate_input_hash(request.input_data or {})
    }
    jobs_storage[job_id] = job_record

    # Start payment monitoring - job will start ONLY after payment is confirmed
    async def payment_callback(blockchain_id: str):
        await handle_payment_confirmation(job_id, blockchain_id, process_somatic_job, request.input_data or {})

    await payment_data["payment_instance"].start_status_monitoring(payment_callback)

    return StartJobResponse(
        id=status_id,
        status="success",
        job_id=job_id,
        blockchainIdentifier=job_record["blockchain_identifier"],
        payByTime=job_record["pay_by_time"],
        submitResultTime=job_record["submit_result_time"],
        unlockTime=job_record["unlock_time"],
        externalDisputeUnlockTime=job_record["external_dispute_unlock_time"],
        agentIdentifier="menstruai-somatic-movement-coach",
        sellerVKey=get_seller_vkey(),
        identifierFromPurchaser=request.identifier_from_purchaser,
        input_hash=job_record["input_hash"]
    )

@app.get("/a3/status", response_model=StatusResponse)
async def get_somatic_status(job_id: str = Query(...)):
    if job_id not in jobs_storage:
        raise HTTPException(status_code=404, detail="Job not found")
    job = jobs_storage[job_id]
    return StatusResponse(id=str(uuid.uuid4()), job_id=job_id, status=job["status"], result=job.get("result"))

@app.get("/a3/availability")
async def get_somatic_availability():
    return {"status": "available", "type": "masumi-agent", "message": "Somatic Movement Coach Agent ready for cycle-aware movement guidance"}

@app.get("/a3/input_schema")
async def get_somatic_input_schema():
    return {
        "input_data": [
            {"id": "movement_concerns", "type": "string", "name": "Movement Concerns", "data": {"description": "Describe any movement, exercise, or body concerns related to your cycle"}},
            {"id": "fitness_level", "type": "option", "name": "Current Fitness Level", "data": {"values": ["Beginner", "Intermediate", "Advanced", "Recovering from injury"], "description": "What's your current activity level?"}},
            {"id": "preferred_activities", "type": "string", "name": "Preferred Activities", "data": {"description": "What types of movement do you enjoy? (yoga, walking, strength training, etc.)"}}
        ]
    }

# ----- orchestrator -----
@app.post("/start_job", response_model=StartJobResponse)
async def start_job(request: StartJobRequest):
    job_id = f"job_{uuid.uuid4().hex[:8]}"
    status_id = str(uuid.uuid4())

    # Create real payment request
    try:
        payment_data = await create_real_payment_request(request.identifier_from_purchaser, request.input_data or {})
    except HTTPException as e:
        raise e
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Payment request failed: {e}")

    payment_instances[job_id] = payment_data

    job_record = {
        "job_id": job_id,
        "identifier_from_purchaser": request.identifier_from_purchaser,
        "input_data": request.input_data,
        "status": "awaiting_payment",
        "payment_status": "pending",
        "real_payment": payment_data["real_payment"],
        "created_at": datetime.now().isoformat(),
        "blockchain_identifier": payment_data["blockchain_identifier"],
        "pay_by_time": payment_data["payment_request"]["data"]["payByTime"],
        "submit_result_time": payment_data["payment_request"]["data"]["submitResultTime"],
        "unlock_time": payment_data["payment_request"]["data"]["unlockTime"],
        "external_dispute_unlock_time": payment_data["payment_request"]["data"]["externalDisputeUnlockTime"],
        "input_hash": generate_input_hash(request.input_data or {})
    }
    jobs_storage[job_id] = job_record

    # Start payment monitoring - job will start ONLY after payment is confirmed
    async def payment_callback(blockchain_id: str):
        await handle_payment_confirmation(job_id, blockchain_id, process_menstrual_health_job, request.input_data or {})

    await payment_data["payment_instance"].start_status_monitoring(payment_callback)

    return StartJobResponse(
        id=status_id,
        status="success",
        job_id=job_id,
        blockchainIdentifier=job_record["blockchain_identifier"],
        payByTime=job_record["pay_by_time"],
        submitResultTime=job_record["submit_result_time"],
        unlockTime=job_record["unlock_time"],
        externalDisputeUnlockTime=job_record["external_dispute_unlock_time"],
        agentIdentifier=get_agent_identifier(),
        sellerVKey=get_seller_vkey(),
        identifierFromPurchaser=request.identifier_from_purchaser,
        input_hash=job_record["input_hash"]
    )

# ----- status / availability / input_schema / provide_input -----
@app.get("/status", response_model=StatusResponse)
async def get_job_status(job_id: str = Query(..., description="The ID of the job to check")):
    if job_id not in jobs_storage:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    job = jobs_storage[job_id]
    status_id = str(uuid.uuid4())
    response_data = {"id": status_id, "job_id": job_id, "status": job.get("status", "unknown")}
    if job.get("status") == "completed" and job.get("result"):
        response_data["result"] = job["result"]
    if job.get("status") == "awaiting_input":
        response_data["input_schema"] = {"input_data": [{"id": "additional_details", "type": "string", "name": "Additional Details", "data": {"description": "Please provide more details about your concern"}}]}
    return StatusResponse(**response_data)

@app.get("/availability", response_model=AvailabilityResponse)
async def check_availability():
    return AvailabilityResponse(status="available", type="masumi-agent", message="MenstruAI Multi-Agent Service is ready to accept menstrual health consultations")

@app.get("/input_schema")
async def get_input_schema():
    return {
        "input_data": [
            {"id": "user_input", "type": "string", "name": "Menstrual Health Question", "data": {"description": "Describe your menstrual health concern, symptoms, or question", "placeholder": "I have mild cramps on day 3 of my cycle"}},
            {"id": "cycle_day", "type": "number", "name": "Current Cycle Day (Optional)", "data": {"description": "Which day of your menstrual cycle are you on? (1 = first day of period)"}},
            {"id": "urgency_level", "type": "option", "name": "Urgency Level", "data": {"values": ["Low", "Moderate", "High", "Emergency"], "description": "How urgent is your concern?"}, "validations": [{"validation": "min", "value": "1"}, {"validation": "max", "value": "1"}]}
        ]
    }

@app.post("/provide_input", response_model=ProvideInputResponse)
async def provide_additional_input(request: ProvideInputRequest):
    if request.job_id not in jobs_storage:
        raise HTTPException(status_code=404, detail=f"Job {request.job_id} not found")
    job = jobs_storage[request.job_id]
    if job.get("status") != "awaiting_input":
        raise HTTPException(status_code=400, detail=f"Job {request.job_id} is not awaiting input. Current status: {job.get('status')}")
    additional_data = request.input_data or request.input_groups or {}
    input_hash = generate_input_hash(additional_data)
    signature = generate_signature()
    job["additional_input"] = additional_data
    job["status"] = "running"
    asyncio.create_task(process_menstrual_health_job(request.job_id, {**job.get("input_data", {}), **additional_data}))
    return ProvideInputResponse(status="success", input_hash=input_hash, signature=signature)

@app.get("/")
async def root():
    return {
        "service": "MenstruAI MIP-003 EXACT Specification Server",
        "version": "3.0.0",
        "mip_003_compliance": "EXACT",
        "description": "Multi-agent menstrual health consultation service with Masumi payment integration",
        "agents": ["Clinical Sentinel", "Functional Nutritionist", "Somatic Movement Coach"],
        "payment_workflow": "real_masumi_payment",
        "workflow": "payment_confirmation_required"
    }

@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "MenstruAI MIP-003 Server",
        "timestamp": datetime.now().isoformat(),
        "jobs_active": len([j for j in jobs_storage.values() if j.get("status") in ["running", "awaiting_payment", "awaiting_input"]]),
        "jobs_completed": len([j for j in jobs_storage.values() if j.get("status") == "completed"])
    }

@app.get("/wallet")
async def get_wallet_info():
    db = MockDB()
    return {"balance": db.get_wallet_balance(), "currency": "USDM", "service": "MenstruAI"}

# ============================================================================
# Run server
# ============================================================================
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
