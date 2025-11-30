"""
Masumi Tools for MenstruAI/CycleSync
Implements the "hiring" simulation where agents are paid fake crypto for their services.
"""
import time
import asyncio
from datetime import datetime
from typing import Dict, Any, Optional
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from backend.utils.mock_db import db
from logging_config import get_logger

logger = get_logger(__name__)

class HireAgentTool(BaseTool):
    """
    Simulates hiring agents on the Masumi Network by deducting USDM coins 
    and providing agent services. This creates the "wow factor" for demos.
    """
    name: str = "HireAgentTool"
    description: str = "Hire specialized agents on Masumi Network by paying USDM tokens and receive their expert services"

    def _run(self, agent_name: str, service_type: str, user_input: str = "", payment_amount: int = 5) -> Dict[str, Any]:
        """
        Hire an agent by paying USDM tokens and get their service
        
        Args:
            agent_name: Name of the agent to hire (e.g., "Clinical Sentinel", "Nutrition Agent")
            service_type: Type of service needed (e.g., "risk_assessment", "nutrition_advice")
            user_input: User's symptoms or requirements
            payment_amount: Amount of USDM to pay (default: 5)
        """
        try:
            logger.info(f"🤖 Attempting to hire {agent_name} for {service_type} service")
            
            # Check wallet balance first
            current_balance = db.get_wallet_balance()
            if current_balance < payment_amount:
                return {
                    "success": False,
                    "error": f"Insufficient balance. Current: {current_balance} USDM, Required: {payment_amount} USDM",
                    "agent_name": agent_name,
                    "service_type": service_type,
                    "timestamp": datetime.now().isoformat()
                }

            # Start the "hiring" process - this is the visual part for demos
            logger.info(f"💳 Wallet Balance: {current_balance} USDM Available")
            logger.info(f"🔍 Checking Masumi Network for {agent_name}...")
            
            # Simulate network delay (makes it feel real)
            time.sleep(1.5)
            
            # Process payment
            payment_description = f"{service_type} service from {agent_name}"
            payment_success = db.deduct_wallet_balance(payment_amount, agent_name, payment_description)
            
            if not payment_success:
                return {
                    "success": False,
                    "error": "Payment processing failed",
                    "agent_name": agent_name,
                    "service_type": service_type,
                    "timestamp": datetime.now().isoformat()
                }

            # Log the transaction visibly for demo purposes
            new_balance = db.get_wallet_balance()
            logger.info(f"💸 PAYMENT SENT: {payment_amount} USDM to {agent_name}")
            logger.info(f"💰 Updated Balance: {new_balance} USDM")
            
            # Add session log for tracking (privacy-preserving - no raw user input stored)
            db.add_session_log({
                "action": "agent_hired",
                "agent_name": agent_name,
                "service_type": service_type,
                "payment_amount": payment_amount
                # NOTE: user_input intentionally NOT stored for privacy
            })

            # Simulate agent processing time
            logger.info(f"🔄 {agent_name}: Processing request...")
            time.sleep(0.8)  # Brief processing simulation

            # Get agent-specific response
            agent_response = self._get_agent_response(agent_name, service_type, user_input)
            
            logger.info(f"✅ {agent_name}: Service completed successfully")
            
            return {
                "success": True,
                "agent_name": agent_name,
                "service_type": service_type,
                "payment_amount": payment_amount,
                "wallet_balance": new_balance,
                "agent_response": agent_response,
                "transaction_id": f"masumi_tx_{int(time.time())}",
                "timestamp": datetime.now().isoformat(),
                "network_status": "completed"
            }
            
        except Exception as e:
            logger.error(f"Error hiring agent {agent_name}: {e}")
            return {
                "success": False,
                "error": f"Failed to hire {agent_name}: {str(e)}",
                "agent_name": agent_name,
                "service_type": service_type,
                "timestamp": datetime.now().isoformat()
            }

    def _get_agent_response(self, agent_name: str, service_type: str, user_input: str) -> Dict[str, Any]:
        """Generate agent-specific responses based on their specialization"""
        
        # Get user context
        cycle_day = db.calculate_cycle_day()
        cycle_phase = db.get_cycle_phase()
        user_profile = db.get_user_profile()
        
        if agent_name == "Clinical Sentinel" and service_type == "risk_assessment":
            return self._clinical_response(user_input, cycle_day, cycle_phase, user_profile)
        elif agent_name == "Nutrition Agent" and service_type == "nutrition_advice":
            return self._nutrition_response(user_input, cycle_day, cycle_phase, user_profile)
        elif agent_name == "Somatic Coach" and service_type == "movement_plan":
            return self._movement_response(user_input, cycle_day, cycle_phase, user_profile)
        else:
            return self._generic_response(agent_name, service_type, user_input)

    def _clinical_response(self, user_input: str, cycle_day: int, cycle_phase: str, user_profile: Dict) -> Dict[str, Any]:
        """Generate clinical risk assessment response"""
        
        # Analyze symptoms mentioned in user input
        symptoms = user_input.lower()
        risk_level = "low"
        recommendations = []
        
        # Risk assessment logic
        if any(word in symptoms for word in ["severe", "extreme", "unbearable", "heavy bleeding"]):
            risk_level = "high"
            recommendations.append("Consider consulting healthcare provider")
        elif any(word in symptoms for word in ["pain", "cramps", "headache", "nausea"]):
            risk_level = "moderate"
            recommendations.append("Monitor symptoms and use comfort measures")
        else:
            risk_level = "low"
            recommendations.append("Normal cycle patterns observed")

        # Phase-specific insights
        phase_insights = {
            "menstrual": "Period symptoms are common during this phase",
            "follicular": "Energy typically increases during this phase",
            "ovulation": "Peak fertility window - symptoms may vary",
            "luteal": "PMS symptoms are common before next period"
        }

        return {
            "risk_assessment": {
                "level": risk_level,
                "confidence": "85%",
                "cycle_day": cycle_day,
                "cycle_phase": cycle_phase
            },
            "analysis": {
                "symptoms_detected": self._extract_symptoms(symptoms),
                "phase_correlation": phase_insights.get(cycle_phase, ""),
                "severity_score": 3 if risk_level == "low" else 6 if risk_level == "moderate" else 9
            },
            "recommendations": recommendations,
            "privacy_note": "Raw health data not stored - only risk score computed",
            "agent_signature": "Clinical Sentinel Agent v2.1",
            "processing_time_ms": 850
        }

    def _nutrition_response(self, user_input: str, cycle_day: int, cycle_phase: str, user_profile: Dict) -> Dict[str, Any]:
        """Generate nutrition advice response"""
        
        # Determine nutritional needs based on phase and symptoms
        symptoms = user_input.lower()
        
        if cycle_phase == "menstrual":
            primary_nutrients = ["iron", "magnesium"]
            focus = "Replenish lost iron and reduce cramps"
        elif cycle_phase == "follicular":
            primary_nutrients = ["protein", "complex_carbs"]
            focus = "Support energy building"
        elif cycle_phase == "ovulation":
            primary_nutrients = ["antioxidants", "omega_3"]
            focus = "Support cellular health"
        else:  # luteal
            primary_nutrients = ["magnesium", "vitamin_b6"]
            focus = "Manage PMS symptoms"

        # Symptom-specific nutrition
        if "cramps" in symptoms or "pain" in symptoms:
            primary_nutrients.append("magnesium")
        if "tired" in symptoms or "energy" in symptoms:
            primary_nutrients.append("iron")
        if "mood" in symptoms or "stress" in symptoms:
            primary_nutrients.append("vitamin_b6")

        return {
            "nutrition_plan": {
                "cycle_phase": cycle_phase,
                "primary_focus": focus,
                "key_nutrients": primary_nutrients,
                "meal_timing": "3 main meals + 2 snacks"
            },
            "recommended_foods": [
                "Dark leafy greens (iron, magnesium)",
                "Pumpkin seeds (magnesium, zinc)",
                "Dark chocolate 70%+ (magnesium, mood support)",
                "Salmon or walnuts (omega-3)",
                "Chickpeas (vitamin B6, protein)"
            ],
            "hydration": {
                "daily_goal": "8-10 glasses water",
                "herbal_teas": ["chamomile", "ginger", "red raspberry leaf"]
            },
            "foods_to_limit": ["processed foods", "excess caffeine", "high sodium"],
            "meal_prep_tips": [
                "Batch cook iron-rich lentils and quinoa",
                "Pre-portion nuts and seeds for snacks",
                "Prepare herbal tea blends"
            ],
            "agent_signature": "Functional Nutritionist Agent v1.8",
            "personalization_note": "Recommendations based on your cycle phase and reported symptoms"
        }

    def _movement_response(self, user_input: str, cycle_day: int, cycle_phase: str, user_profile: Dict) -> Dict[str, Any]:
        """Generate movement/exercise plan response"""
        
        symptoms = user_input.lower()
        
        # Phase-appropriate exercise recommendations
        if cycle_phase == "menstrual":
            intensity = "low"
            recommended_activities = ["gentle yoga", "walking", "light stretching"]
            duration = "20-30 minutes"
        elif cycle_phase == "follicular":
            intensity = "moderate-high"
            recommended_activities = ["strength training", "cardio", "HIIT"]
            duration = "30-45 minutes"
        elif cycle_phase == "ovulation":
            intensity = "high"
            recommended_activities = ["intense cardio", "heavy lifting", "competitive sports"]
            duration = "45-60 minutes"
        else:  # luteal
            intensity = "moderate"
            recommended_activities = ["yoga", "pilates", "swimming"]
            duration = "30-40 minutes"

        # Adjust for symptoms
        if "tired" in symptoms or "low energy" in symptoms:
            intensity = "low"
            recommended_activities = ["gentle movement", "restorative yoga", "walking"]
        if "cramps" in symptoms or "pain" in symptoms:
            recommended_activities = ["yin yoga", "heat therapy", "gentle stretching"]

        return {
            "movement_plan": {
                "cycle_phase": cycle_phase,
                "intensity_level": intensity,
                "session_duration": duration,
                "frequency": "4-5 times per week"
            },
            "recommended_activities": recommended_activities,
            "today_specific": {
                "warm_up": "5-10 minutes gentle movement",
                "main_activity": recommended_activities[0],
                "cool_down": "5-10 minutes stretching"
            },
            "modifications": {
                "if_cramping": "Focus on hip openers and gentle twists",
                "if_tired": "Reduce intensity by 30-50%",
                "if_energized": "Take advantage of natural energy boost"
            },
            "recovery": {
                "rest_days": "1-2 per week",
                "sleep_priority": "7-9 hours nightly",
                "stress_management": "meditation or breathwork"
            },
            "tracking_metrics": ["energy levels", "sleep quality", "workout enjoyment"],
            "agent_signature": "Somatic Movement Coach v1.5",
            "body_wisdom_note": "Listen to your body's signals and adjust intensity accordingly"
        }

    def _generic_response(self, agent_name: str, service_type: str, user_input: str) -> Dict[str, Any]:
        """Generic response for unknown agent/service combinations"""
        return {
            "service_completed": True,
            "agent_name": agent_name,
            "service_type": service_type,
            "response": f"Specialized {service_type} service completed by {agent_name}",
            "user_input_processed": user_input[:100] + "..." if len(user_input) > 100 else user_input,
            "timestamp": datetime.now().isoformat(),
            "note": "This is a mock response for demonstration purposes"
        }

    def _extract_symptoms(self, symptoms_text: str) -> list:
        """Extract mentioned symptoms from user input"""
        common_symptoms = [
            "cramps", "pain", "headache", "nausea", "tired", "fatigue",
            "mood swings", "bloating", "acne", "sleep issues", "stress",
            "anxiety", "depression", "breast tenderness", "back pain"
        ]
        
        detected = []
        for symptom in common_symptoms:
            if symptom in symptoms_text:
                detected.append(symptom)
        
        return detected if detected else ["general discomfort"]


class MasumiNetworkTool(BaseTool):
    """
    Tool for checking Masumi Network status and wallet information
    """
    name: str = "MasumiNetworkTool"
    description: str = "Check Masumi Network connection status and wallet balance. Actions: 'status', 'balance', 'check_wallet_balance', 'check_connection', 'transactions'"

    def _run(self, action: str = "status") -> Dict[str, Any]:
        """
        Check network status or wallet information
        
        Args:
            action: 'status', 'balance', 'check_wallet_balance', 'check_connection', 'transactions'
        """
        try:
            # Handle wallet balance checks (multiple action names)
            if action in ["balance", "check_wallet_balance", "wallet_balance", "check_balance", "get_balance"]:
                balance = db.get_wallet_balance()
                payment_history = db.get_payment_history()
                
                return {
                    "wallet_balance": balance,
                    "current_balance": balance,
                    "currency": "USDM",
                    "recent_transactions": len(payment_history),
                    "network_status": "connected",
                    "last_updated": datetime.now().isoformat()
                }
            
            elif action == "transactions":
                payment_history = db.get_payment_history()
                return {
                    "transaction_count": len(payment_history),
                    "recent_payments": payment_history[-5:] if payment_history else [],
                    "total_spent": sum(p.get("amount", 0) for p in payment_history),
                    "network_status": "connected"
                }
            
            else:  # status or check_connection
                balance = db.get_wallet_balance()  # Include balance in status
                return {
                    "network_status": "connected",
                    "node_health": "healthy",
                    "wallet_balance": balance,
                    "currency": "USDM",
                    "available_agents": [
                        "Clinical Sentinel Agent",
                        "Functional Nutritionist Agent", 
                        "Somatic Movement Coach"
                    ],
                    "agent_costs": {
                        "Clinical Sentinel Agent": 5,
                        "Functional Nutritionist Agent": 5,
                        "Somatic Movement Coach": 5
                    },
                    "connection_latency_ms": 45,
                    "last_block_height": 12345678,
                    "timestamp": datetime.now().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error checking Masumi Network: {e}")
            return {
                "network_status": "error",
                "error": str(e),
                "timestamp": datetime.now().isoformat()
            }