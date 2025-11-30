"""
MenstruAI Crew Definition - CycleSync Multi-Agent System
Orchestrates specialized health agents with Masumi Network integration
"""
import os
from crewai import Agent, Crew, Task, Process, LLM
from backend.agents import (
    coordinator_agent, 
    clinical_sentinel, 
    functional_nutritionist, 
    somatic_coach
)
from backend.utils.mock_db import db
from logging_config import get_logger
from typing import Dict, Any
import json

# Get the Gemini API key
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "AIzaSyB6gYjQEt3oXJ7UHq8ZX8FxTxlxy6dejjc")
os.environ["GOOGLE_API_KEY"] = GEMINI_API_KEY

class CycleSyncCrew:
    def __init__(self, verbose=True, logger=None):
        self.verbose = verbose
        self.logger = logger or get_logger(__name__)
        self.crew = self.create_crew()
        self.logger.info("CycleSyncCrew initialized with specialized MenstruAI agents")

    def create_crew(self):
        """Create the CycleSync crew with specialized agents and tasks"""
        self.logger.info("Creating CycleSync crew with coordinator and specialist agents")
        
        # Create the main crew - simplified for stability
        crew = Crew(
            agents=[coordinator_agent],
            tasks=[
                self.create_coordination_task()
            ],
            process=Process.sequential,
            verbose=self.verbose,
            memory=False,  # Disabled - embedders require external APIs
            planning=False,  # Disabled - causes issues with Gemini
            max_rpm=10  # Rate limit to avoid Gemini API limits
        )
        
        self.logger.info("CycleSync crew setup completed")
        return crew

    def create_coordination_task(self) -> Task:
        """Create the main coordination task that manages the entire user interaction"""
        return Task(
            description="""
            You are the CycleSync Coordinator. Analyze the user's menstrual health input and provide guidance.
            
            Steps:
            1. Use MasumiNetworkTool with action="balance" to check wallet balance
            2. Use HireAgentTool to hire specialists (5 USDM each):
               - Clinical Sentinel Agent for risk_assessment
               - Functional Nutritionist Agent for nutrition_advice
               - Somatic Movement Coach for movement_plan
            3. Provide a comprehensive response with recommendations
            
            User Input: {user_input}
            
            Important: Always check balance first, then hire agents based on symptoms.
            """,
            expected_output="""
            A health briefing with:
            - Risk assessment (low/moderate/high)
            - Nutrition recommendations for current cycle phase
            - Movement/exercise suggestions
            - Transaction summary showing USDM spent
            - Remaining wallet balance
            """,
            agent=coordinator_agent
        )

    def process_user_request(self, user_input: str, user_profile: Dict[str, Any] = None) -> Dict[str, Any]:
        """
        Process a user request through the CycleSync system
        
        Args:
            user_input: User's symptoms, questions, or concerns
            user_profile: Optional user profile data
            
        Returns:
            Structured response with recommendations and transaction details
        """
        try:
            self.logger.info(f"Processing user request: '{user_input[:100]}...'")
            
            # Get user profile if not provided
            if user_profile is None:
                user_profile = db.get_user_profile()
            
            # Log session start
            db.add_session_log({
                "action": "session_start",
                "user_input": user_input[:200],  # Truncate for privacy
                "wallet_balance": db.get_wallet_balance()
            })
            
            # Prepare inputs for the crew
            inputs = {
                "user_input": user_input,
                "user_profile": user_profile,
                "cycle_day": db.calculate_cycle_day(),
                "cycle_phase": db.get_cycle_phase(),
                "wallet_balance": db.get_wallet_balance()
            }
            
            self.logger.info("Starting CycleSync crew execution...")
            
            # Execute the crew
            result = self.crew.kickoff(inputs)
            
            self.logger.info("CycleSync crew execution completed")
            
            # Try to parse JSON result
            try:
                if isinstance(result, str):
                    parsed_result = json.loads(result)
                    # Add metadata
                    parsed_result["session_metadata"] = {
                        "processed_at": db._read_data()["user_profile"]["updated_at"],
                        "agent_system": "CycleSync v1.0",
                        "masumi_network": "connected"
                    }
                    return parsed_result
                else:
                    # CrewOutput object - convert to string/dict properly
                    return {
                        "status": "success",
                        "message": "CycleSync analysis completed",
                        "briefing": str(result),
                        "wallet_balance": db.get_wallet_balance(),
                        "session_metadata": {
                            "agent_system": "CycleSync v1.0",
                            "masumi_network": "connected"
                        }
                    }
                
            except json.JSONDecodeError:
                # Fallback if result is not JSON
                self.logger.warning("Could not parse crew result as JSON, returning raw result")
                return {
                    "status": "success",
                    "message": "CycleSync analysis completed",
                    "raw_output": str(result),
                    "wallet_balance": db.get_wallet_balance()
                }
                
        except Exception as e:
            self.logger.error(f"Error processing user request: {e}")
            return {
                "status": "error",
                "message": f"Failed to process request: {str(e)}",
                "wallet_balance": db.get_wallet_balance()
            }

    def get_available_agents(self) -> Dict[str, Dict[str, Any]]:
        """Return information about available specialist agents"""
        return {
            "clinical_sentinel": {
                "name": "Clinical Sentinel Agent",
                "specialization": "Risk assessment and safety monitoring",
                "cost_usdm": 5,
                "capabilities": [
                    "Symptom risk stratification",
                    "Red flag identification", 
                    "Medical consultation recommendations",
                    "Privacy-preserving health analysis"
                ]
            },
            "functional_nutritionist": {
                "name": "Functional Nutritionist Agent", 
                "specialization": "Cycle-synced nutrition guidance",
                "cost_usdm": 5,
                "capabilities": [
                    "Phase-specific nutrition plans",
                    "Micronutrient recommendations",
                    "Anti-inflammatory meal planning",
                    "Supplement guidance"
                ]
            },
            "somatic_coach": {
                "name": "Somatic Movement Coach",
                "specialization": "Cycle-aware movement and exercise",
                "cost_usdm": 5,
                "capabilities": [
                    "Phase-appropriate exercise programs",
                    "Somatic movement practices",
                    "Breathwork for symptom relief",
                    "Stress reduction techniques"
                ]
            }
        }

    def estimate_consultation_cost(self, symptoms: str) -> Dict[str, Any]:
        """Estimate cost based on symptoms and required agents"""
        base_cost = 5  # Coordinator always runs
        recommended_agents = []
        
        symptoms_lower = symptoms.lower()
        
        # Always recommend clinical assessment for safety
        recommended_agents.append("clinical_sentinel")
        
        # Check if nutrition guidance is needed
        if any(word in symptoms_lower for word in [
            "cramps", "pain", "energy", "tired", "mood", "bloating", "cravings"
        ]):
            recommended_agents.append("functional_nutritionist")
            
        # Check if movement guidance is needed  
        if any(word in symptoms_lower for word in [
            "exercise", "movement", "strength", "cardio", "yoga", "stress", "sleep"
        ]):
            recommended_agents.append("somatic_coach")
        
        total_cost = len(recommended_agents) * 5
        
        return {
            "recommended_agents": recommended_agents,
            "estimated_cost_usdm": total_cost,
            "current_balance": db.get_wallet_balance(),
            "sufficient_funds": db.get_wallet_balance() >= total_cost
        }

# Global instance
cyclesync_crew = CycleSyncCrew()