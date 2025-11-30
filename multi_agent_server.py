"""
MenstruAI Multi-Agent Server with Separate Masumi MIP-003 Endpoints per Agent

This server implements the Masumi MIP-003 specification with SEPARATE endpoints 
for each specialist agent, all on the same port (8001):

- /a1/* - Clinical Sentinel Agent (5 endpoints)
- /a2/* - Functional Nutritionist Agent (5 endpoints)
- /a3/* - Somatic Movement Coach Agent (5 endpoints)
- /orchestrator/* - Orchestrator that calls all 3 agents (5 endpoints)

Each agent has the full MIP-003 compliant endpoint set:
- POST /start_job
- GET /status
- GET /availability
- GET /input_schema  
- GET /health
"""

import os
import uuid
import asyncio
import hashlib
from datetime import datetime
from typing import Optional, Dict, Any

from fastapi import FastAPI, APIRouter, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

from crewai import Agent, Task, Crew, LLM
from backend.agents import MenstruAIAgents
from backend.utils.mock_db import MockDB

load_dotenv()

# ============================================================================
# PYDANTIC MODELS
# ============================================================================

class JobInput(BaseModel):
    user_input: str

class JobResponse(BaseModel):
    job_id: str
    status: str
    agent: str
    timestamp: str

class StatusResponse(BaseModel):
    status: str
    result: Optional[str] = None
    agent: str
    error: Optional[str] = None

# ============================================================================
# SHARED STATE & UTILITIES
# ============================================================================

# Job storage for each agent
agent_jobs: Dict[str, Dict[str, Any]] = {
    "clinical_sentinel": {},
    "functional_nutritionist": {},
    "somatic_movement_coach": {},
    "orchestrator": {}
}

# Initialize agents factory
agents_factory = MenstruAIAgents()

def hash_input(user_input: str) -> str:
    """Hash user input for privacy-preserving logging"""
    return hashlib.sha256(user_input.encode()).hexdigest()[:16]

def get_gemini_llm():
    """Get configured Gemini LLM"""
    gemini_api_key = os.getenv("GEMINI_API_KEY", os.getenv("GOOGLE_API_KEY", ""))
    os.environ["GOOGLE_API_KEY"] = gemini_api_key
    return LLM(
        model="gemini/gemini-2.5-flash",
        api_key=gemini_api_key,
        temperature=0.7
    )

# ============================================================================
# AGENT ROUTER FACTORY - Creates 5 MIP-003 endpoints for each agent
# ============================================================================

def create_agent_router(
    agent_name: str,
    agent_role: str,
    agent_goal: str,
    agent_backstory: str,
    agent_id: str,
    cost_usdm: int = 5
) -> APIRouter:
    """
    Factory function to create a router with 5 MIP-003 compliant endpoints
    for a single agent.
    """
    
    router = APIRouter(
        prefix=f"/{agent_id}",
        tags=[agent_name],
        responses={404: {"description": "Not found"}}
    )
    
    # ---- Helper: Create agent instance ----
    def create_agent() -> Agent:
        llm = get_gemini_llm()
        return Agent(
            role=agent_role,
            goal=agent_goal,
            backstory=agent_backstory,
            verbose=True,
            llm=llm,
            allow_delegation=False,
            max_iter=3,
            memory=False
        )
    
    # ---- Async job processor ----
    async def process_job(job_id: str, user_input: str, agent_key: str):
        """Process a single agent job asynchronously"""
        try:
            agent = create_agent()
            
            task = Task(
                description=f"""
                Analyze the following user input and provide expert guidance based on your role as {agent_role}.
                
                User Input: {user_input}
                
                Provide a comprehensive, actionable response that:
                1. Addresses the user's specific concern
                2. Provides evidence-based recommendations
                3. Includes practical next steps
                """,
                agent=agent,
                expected_output=f"Expert {agent_role} response with actionable recommendations"
            )
            
            crew = Crew(
                agents=[agent],
                tasks=[task],
                verbose=True,
                memory=False,
                planning=False
            )
            
            result = crew.kickoff()
            
            # Extract result
            if hasattr(result, 'raw'):
                output = result.raw
            else:
                output = str(result)
            
            agent_jobs[agent_key][job_id] = {
                "status": "completed",
                "result": output,
                "completed_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            agent_jobs[agent_key][job_id] = {
                "status": "failed",
                "error": str(e),
                "completed_at": datetime.now().isoformat()
            }
    
    # ---- ENDPOINT 1: POST /start_job ----
    @router.post("/start_job", response_model=JobResponse)
    async def start_job(request: JobInput):
        """
        MIP-003 Compliant: Start an async job with this agent.
        Deducts {cost_usdm} USDM from wallet.
        """
        job_id = str(uuid.uuid4())
        
        # Deduct cost from wallet
        db = MockDB()
        balance = db.get_wallet_balance()
        if balance < cost_usdm:
            raise HTTPException(
                status_code=402,
                detail=f"Insufficient USDM balance. Required: {cost_usdm}, Available: {balance}"
            )
        
        # Deduct and log
        db.deduct_wallet_balance(cost_usdm, agent_name, f"Job {job_id}")
        
        # Add session log
        db.add_session_log({
            "type": "agent_hire",
            "agent": agent_name,
            "amount": cost_usdm,
            "job_id": job_id,
            "user_input": request.user_input  # Will be hashed by MockDB
        })
        
        # Initialize job
        agent_key = agent_name.lower().replace(" ", "_").replace("agent", "").strip("_")
        # Normalize key
        key_map = {
            "clinical_sentinel": "clinical_sentinel",
            "functional_nutritionist": "functional_nutritionist", 
            "somatic_movement_coach": "somatic_movement_coach"
        }
        agent_key = key_map.get(agent_key, agent_key)
        
        agent_jobs[agent_key][job_id] = {
            "status": "processing",
            "started_at": datetime.now().isoformat()
        }
        
        # Start async processing
        asyncio.create_task(process_job(job_id, request.user_input, agent_key))
        
        return JobResponse(
            job_id=job_id,
            status="processing",
            agent=agent_name,
            timestamp=datetime.now().isoformat()
        )
    
    # ---- ENDPOINT 2: GET /status ----
    @router.get("/status", response_model=StatusResponse)
    async def get_status(job_id: str = Query(..., description="Job ID to check")):
        """
        MIP-003 Compliant: Get the status of a job.
        """
        agent_key = agent_name.lower().replace(" ", "_").replace("agent", "").strip("_")
        key_map = {
            "clinical_sentinel": "clinical_sentinel",
            "functional_nutritionist": "functional_nutritionist", 
            "somatic_movement_coach": "somatic_movement_coach"
        }
        agent_key = key_map.get(agent_key, agent_key)
        
        if job_id not in agent_jobs.get(agent_key, {}):
            raise HTTPException(status_code=404, detail=f"Job {job_id} not found for {agent_name}")
        
        job = agent_jobs[agent_key][job_id]
        
        return StatusResponse(
            status=job.get("status", "unknown"),
            result=job.get("result"),
            agent=agent_name,
            error=job.get("error")
        )
    
    # ---- ENDPOINT 3: GET /availability ----
    @router.get("/availability")
    async def get_availability():
        """
        MIP-003 Compliant: Check if this agent is available.
        """
        return {
            "status": "available",
            "type": "masumi-agent",
            "agentIdentifier": f"menstruai-{agent_id}",
            "agentName": agent_name,
            "costUsdm": cost_usdm
        }
    
    # ---- ENDPOINT 4: GET /input_schema ----
    @router.get("/input_schema")
    async def get_input_schema():
        """
        MIP-003 Compliant: Return the expected input schema.
        """
        return {
            "user_input": {
                "type": "string",
                "description": f"Your health concern or question for the {agent_name}",
                "required": True,
                "examples": [
                    "I have cramps on day 3 of my cycle",
                    "What foods should I eat during my period?",
                    "What exercises help with PMS?"
                ]
            }
        }
    
    # ---- ENDPOINT 5: GET /health ----
    @router.get("/health")
    async def health_check():
        """
        MIP-003 Compliant: Health check endpoint.
        """
        return {
            "status": "healthy",
            "agent": agent_name,
            "agentId": agent_id,
            "version": "1.0.0",
            "llm": "gemini-2.5-flash"
        }
    
    return router


# ============================================================================
# CREATE INDIVIDUAL AGENT ROUTERS
# ============================================================================

# A1 - Clinical Sentinel Agent
clinical_router = create_agent_router(
    agent_name="Clinical Sentinel",
    agent_role="Clinical Sentinel Agent",
    agent_goal="Assess health risks related to menstrual symptoms and provide evidence-based safety recommendations",
    agent_backstory="""You are a specialized AI clinical assistant with deep expertise in menstrual health, 
gynecology, and women's health. Your primary responsibility is to evaluate symptoms for potential health risks 
and determine when medical consultation is necessary. You never provide diagnoses but focus on risk assessment 
and appropriate care recommendations.""",
    agent_id="a1",
    cost_usdm=5
)

# A2 - Functional Nutritionist Agent
nutritionist_router = create_agent_router(
    agent_name="Functional Nutritionist",
    agent_role="Functional Nutritionist Agent",
    agent_goal="Provide personalized, science-based nutrition recommendations synced with menstrual cycle phases",
    agent_backstory="""You are a board-certified nutritionist specializing in women's hormonal health and 
cycle-synced nutrition. Your expertise encompasses cycle-phase nutrition, micronutrient deficiencies common 
in menstruating individuals, anti-inflammatory nutrition for managing period pain and PMS, and evidence-based 
supplement recommendations for menstrual health.""",
    agent_id="a2",
    cost_usdm=5
)

# A3 - Somatic Movement Coach Agent
somatic_router = create_agent_router(
    agent_name="Somatic Movement Coach",
    agent_role="Somatic Movement Coach Agent",
    agent_goal="Design personalized, cycle-aware movement and exercise programs that honor the body's natural rhythms",
    agent_backstory="""You are a certified somatic movement educator and women's wellness coach with specialized 
training in cycle-synced fitness. Your approach integrates cycle-phase training, somatic movement, breathwork, 
and nervous system regulation. You help women develop a sustainable, joyful relationship with movement that 
supports their cyclical nature.""",
    agent_id="a3",
    cost_usdm=5
)


# ============================================================================
# ORCHESTRATOR ROUTER - Calls all 3 agents
# ============================================================================

orchestrator_router = APIRouter(
    prefix="/orchestrator",
    tags=["Orchestrator"],
    responses={404: {"description": "Not found"}}
)

async def process_orchestrator_job(job_id: str, user_input: str):
    """Process a job that coordinates all 3 agents"""
    try:
        # Create all 3 agents
        clinical_agent = agents_factory.create_clinical_sentinel()
        nutritionist_agent = agents_factory.create_functional_nutritionist()
        somatic_agent = agents_factory.create_somatic_coach()
        
        # Create tasks for each agent
        clinical_task = Task(
            description=f"""
            As the Clinical Sentinel, assess the following user input for any health risks:
            
            User Input: {user_input}
            
            Provide risk assessment and safety recommendations.
            """,
            agent=clinical_agent,
            expected_output="Clinical risk assessment with safety recommendations"
        )
        
        nutritionist_task = Task(
            description=f"""
            As the Functional Nutritionist, provide nutrition guidance for:
            
            User Input: {user_input}
            
            Provide cycle-synced nutrition recommendations.
            """,
            agent=nutritionist_agent,
            expected_output="Personalized nutrition recommendations"
        )
        
        somatic_task = Task(
            description=f"""
            As the Somatic Movement Coach, recommend movement practices for:
            
            User Input: {user_input}
            
            Provide cycle-aware movement and exercise guidance.
            """,
            agent=somatic_agent,
            expected_output="Movement and exercise recommendations"
        )
        
        # Create crew with all agents
        crew = Crew(
            agents=[clinical_agent, nutritionist_agent, somatic_agent],
            tasks=[clinical_task, nutritionist_task, somatic_task],
            verbose=True,
            memory=False,
            planning=False
        )
        
        result = crew.kickoff()
        
        # Extract result
        if hasattr(result, 'raw'):
            output = result.raw
        else:
            output = str(result)
        
        agent_jobs["orchestrator"][job_id] = {
            "status": "completed",
            "result": output,
            "agents_used": ["Clinical Sentinel", "Functional Nutritionist", "Somatic Movement Coach"],
            "total_cost_usdm": 15,
            "completed_at": datetime.now().isoformat()
        }
        
    except Exception as e:
        agent_jobs["orchestrator"][job_id] = {
            "status": "failed",
            "error": str(e),
            "completed_at": datetime.now().isoformat()
        }


@orchestrator_router.post("/start_job")
async def orchestrator_start_job(request: JobInput):
    """
    MIP-003 Compliant: Start a job that coordinates ALL 3 agents.
    Total cost: 15 USDM (5 per agent)
    """
    job_id = str(uuid.uuid4())
    total_cost = 15
    
    # Check and deduct balance
    db = MockDB()
    balance = db.get_wallet_balance()
    if balance < total_cost:
        raise HTTPException(
            status_code=402,
            detail=f"Insufficient USDM balance. Required: {total_cost}, Available: {balance}"
        )
    
    # Deduct and log
    db.deduct_wallet_balance(total_cost, "Orchestrator", f"Multi-agent job {job_id}")
    
    # Add session log
    db.add_session_log({
        "type": "orchestrator_hire",
        "agents": ["clinical_sentinel", "functional_nutritionist", "somatic_movement_coach"],
        "amount": total_cost,
        "job_id": job_id,
        "user_input": request.user_input  # Will be hashed by MockDB
    })
    
    # Initialize job
    agent_jobs["orchestrator"][job_id] = {
        "status": "processing",
        "started_at": datetime.now().isoformat()
    }
    
    # Start async processing
    asyncio.create_task(process_orchestrator_job(job_id, request.user_input))
    
    return {
        "job_id": job_id,
        "status": "processing",
        "agents": ["Clinical Sentinel", "Functional Nutritionist", "Somatic Movement Coach"],
        "total_cost_usdm": total_cost,
        "timestamp": datetime.now().isoformat()
    }


@orchestrator_router.get("/status")
async def orchestrator_status(job_id: str = Query(...)):
    """MIP-003 Compliant: Get orchestrator job status"""
    if job_id not in agent_jobs["orchestrator"]:
        raise HTTPException(status_code=404, detail=f"Job {job_id} not found")
    
    job = agent_jobs["orchestrator"][job_id]
    return {
        "status": job.get("status", "unknown"),
        "result": job.get("result"),
        "agents_used": job.get("agents_used", []),
        "error": job.get("error")
    }


@orchestrator_router.get("/availability")
async def orchestrator_availability():
    """MIP-003 Compliant: Orchestrator availability"""
    return {
        "status": "available",
        "type": "masumi-orchestrator",
        "agentIdentifier": "menstruai-orchestrator",
        "agents": [
            {"id": "a1", "name": "Clinical Sentinel", "cost": 5},
            {"id": "a2", "name": "Functional Nutritionist", "cost": 5},
            {"id": "a3", "name": "Somatic Movement Coach", "cost": 5}
        ],
        "totalCostUsdm": 15
    }


@orchestrator_router.get("/input_schema")
async def orchestrator_input_schema():
    """MIP-003 Compliant: Input schema for orchestrator"""
    return {
        "user_input": {
            "type": "string",
            "description": "Your health concern - will be analyzed by all 3 specialist agents",
            "required": True
        }
    }


@orchestrator_router.get("/health")
async def orchestrator_health():
    """MIP-003 Compliant: Health check"""
    return {
        "status": "healthy",
        "service": "MenstruAI Orchestrator",
        "agents": ["a1", "a2", "a3"],
        "version": "1.0.0"
    }


# ============================================================================
# MAIN APPLICATION
# ============================================================================

app = FastAPI(
    title="MenstruAI Multi-Agent Server",
    description="""
    ## Masumi MIP-003 Compliant Multi-Agent Server
    
    Each agent has 5 dedicated endpoints:
    
    ### /a1/* - Clinical Sentinel Agent
    - POST /a1/start_job - Start clinical assessment (5 USDM)
    - GET /a1/status - Check job status
    - GET /a1/availability - Check availability
    - GET /a1/input_schema - Get input schema
    - GET /a1/health - Health check
    
    ### /a2/* - Functional Nutritionist Agent
    - POST /a2/start_job - Start nutrition consultation (5 USDM)
    - GET /a2/status - Check job status
    - GET /a2/availability - Check availability
    - GET /a2/input_schema - Get input schema
    - GET /a2/health - Health check
    
    ### /a3/* - Somatic Movement Coach Agent
    - POST /a3/start_job - Start movement guidance (5 USDM)
    - GET /a3/status - Check job status
    - GET /a3/availability - Check availability
    - GET /a3/input_schema - Get input schema
    - GET /a3/health - Health check
    
    ### /orchestrator/* - Full Multi-Agent Analysis
    - POST /orchestrator/start_job - Start full analysis with ALL agents (15 USDM)
    - GET /orchestrator/status - Check job status
    - GET /orchestrator/availability - Check availability
    - GET /orchestrator/input_schema - Get input schema
    - GET /orchestrator/health - Health check
    """,
    version="2.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include all routers
app.include_router(clinical_router)
app.include_router(nutritionist_router)
app.include_router(somatic_router)
app.include_router(orchestrator_router)


# Root endpoint
@app.get("/")
async def root():
    """API Root - Lists all available agent endpoints"""
    return {
        "service": "MenstruAI Multi-Agent Server",
        "version": "2.0.0",
        "agents": {
            "a1": {
                "name": "Clinical Sentinel",
                "cost_usdm": 5,
                "endpoints": [
                    "POST /a1/start_job",
                    "GET /a1/status",
                    "GET /a1/availability",
                    "GET /a1/input_schema",
                    "GET /a1/health"
                ]
            },
            "a2": {
                "name": "Functional Nutritionist",
                "cost_usdm": 5,
                "endpoints": [
                    "POST /a2/start_job",
                    "GET /a2/status",
                    "GET /a2/availability",
                    "GET /a2/input_schema",
                    "GET /a2/health"
                ]
            },
            "a3": {
                "name": "Somatic Movement Coach",
                "cost_usdm": 5,
                "endpoints": [
                    "POST /a3/start_job",
                    "GET /a3/status",
                    "GET /a3/availability",
                    "GET /a3/input_schema",
                    "GET /a3/health"
                ]
            },
            "orchestrator": {
                "name": "Multi-Agent Orchestrator",
                "cost_usdm": 15,
                "endpoints": [
                    "POST /orchestrator/start_job",
                    "GET /orchestrator/status",
                    "GET /orchestrator/availability",
                    "GET /orchestrator/input_schema",
                    "GET /orchestrator/health"
                ]
            }
        },
        "wallet_endpoint": "GET /wallet",
        "total_endpoints": 22
    }


# Global wallet endpoint
@app.get("/wallet")
async def get_wallet():
    """Get current wallet balance"""
    db = MockDB()
    profile = db.get_user_profile()
    return {
        "balance": db.get_wallet_balance(),
        "currency": "USDM",
        "user": profile.get("name", "default_user")
    }


# Global health check
@app.get("/health")
async def global_health():
    """Global health check for entire service"""
    return {
        "status": "healthy",
        "service": "MenstruAI Multi-Agent Server",
        "port": 8001,
        "agents_available": 3,
        "orchestrator_available": True
    }


# ============================================================================
# RUN SERVER
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*70)
    print("🚀 MenstruAI Multi-Agent Server")
    print("="*70)
    print("\n📌 Endpoints per Agent (5 each):")
    print("   /a1/* - Clinical Sentinel")
    print("   /a2/* - Functional Nutritionist")  
    print("   /a3/* - Somatic Movement Coach")
    print("   /orchestrator/* - Full Multi-Agent")
    print("\n💰 Costs: 5 USDM per agent, 15 USDM for orchestrator")
    print("\n🔗 Server: http://localhost:8001")
    print("📚 Docs: http://localhost:8001/docs")
    print("="*70 + "\n")
    
    uvicorn.run(app, host="0.0.0.0", port=8001)
