"""
Mock API Tools for MenstruAI/CycleSync
Simulates external APIs like wearable health data and nutrition databases.
"""
import random
from datetime import datetime, timedelta
from typing import Dict, Any, List
from crewai.tools import BaseTool
from pydantic import BaseModel, Field
from backend.utils.mock_db import db
from logging_config import get_logger

logger = get_logger(__name__)

class WearableHealthTool(BaseTool):
    """
    Simulates fetching health data from wearable devices like Oura Ring or Apple Watch.
    Returns realistic biometric data based on menstrual cycle phase.
    """
    name: str = "WearableHealthTool"
    description: str = "Fetch biometric data from connected wearable devices including HRV, temperature, and sleep quality based on menstrual cycle phase"

    def _run(self, date: str = None) -> Dict[str, Any]:
        """
        Simulate wearable data based on cycle day
        Returns different values depending on menstrual cycle phase
        """
        try:
            # Get current cycle day and phase
            cycle_day = db.calculate_cycle_day()
            cycle_phase = db.get_cycle_phase()
            
            logger.info(f"Fetching wearable data for cycle day {cycle_day} ({cycle_phase} phase)")
            
            # Base values that vary by cycle phase
            if cycle_phase == "menstrual":  # Days 1-5: Lower energy, higher inflammation
                base_hrv = random.randint(25, 40)
                base_temp = round(random.uniform(36.2, 36.6), 1)
                base_sleep = random.randint(60, 75)
                base_rhr = random.randint(65, 75)  # Resting heart rate
                stress_level = random.randint(6, 9)
                
            elif cycle_phase == "follicular":  # Days 6-13: Energy building up
                base_hrv = random.randint(45, 65)
                base_temp = round(random.uniform(36.3, 36.7), 1)
                base_sleep = random.randint(75, 85)
                base_rhr = random.randint(58, 68)
                stress_level = random.randint(3, 6)
                
            elif cycle_phase == "ovulation":  # Day 14: Peak energy
                base_hrv = random.randint(70, 85)
                base_temp = round(random.uniform(37.0, 37.3), 1)  # Temperature spike
                base_sleep = random.randint(85, 95)
                base_rhr = random.randint(55, 65)
                stress_level = random.randint(1, 4)
                
            else:  # luteal phase: Energy declining, PMS symptoms
                base_hrv = random.randint(35, 55)
                base_temp = round(random.uniform(36.8, 37.1), 1)
                base_sleep = random.randint(65, 80)
                base_rhr = random.randint(62, 72)
                stress_level = random.randint(5, 8)

            # Additional mock metrics
            wearable_data = {
                "date": date or datetime.now().isoformat(),
                "cycle_day": cycle_day,
                "cycle_phase": cycle_phase,
                "metrics": {
                    "hrv_ms": base_hrv,  # Heart Rate Variability in milliseconds
                    "body_temperature_celsius": base_temp,
                    "sleep_score": base_sleep,  # 0-100 scale
                    "resting_heart_rate": base_rhr,
                    "stress_level": stress_level,  # 1-10 scale
                    "recovery_score": random.randint(40, 90),
                    "activity_readiness": "high" if cycle_phase in ["follicular", "ovulation"] else "moderate" if cycle_phase == "luteal" else "low",
                    "steps": random.randint(3000, 12000),
                    "active_calories": random.randint(200, 600),
                    "sleep_hours": round(random.uniform(6.5, 9.0), 1)
                },
                "insights": {
                    "energy_prediction": "high" if cycle_phase in ["follicular", "ovulation"] else "moderate" if cycle_phase == "luteal" else "low",
                    "recommended_activity": self._get_activity_recommendation(cycle_phase),
                    "nutrition_focus": self._get_nutrition_focus(cycle_phase)
                },
                "data_source": "Mock Wearable Device (Simulated Oura Ring/Apple Watch)",
                "connection_status": "connected" if db.get_user_profile().get("wearable_connected", False) else "disconnected"
            }
            
            logger.info(f"Generated wearable data: HRV={base_hrv}ms, Temp={base_temp}°C, Sleep={base_sleep}/100")
            return wearable_data
            
        except Exception as e:
            logger.error(f"Error generating wearable data: {e}")
            return {
                "error": "Failed to fetch wearable data",
                "data_source": "Mock Wearable Device",
                "connection_status": "error"
            }

    def _get_activity_recommendation(self, cycle_phase: str) -> str:
        """Get activity recommendation based on cycle phase"""
        recommendations = {
            "menstrual": "Gentle yoga, walking, light stretching",
            "follicular": "Cardio, strength training, high-intensity workouts",
            "ovulation": "Peak performance workouts, running, cycling",
            "luteal": "Moderate cardio, pilates, swimming"
        }
        return recommendations.get(cycle_phase, "Light activity")

    def _get_nutrition_focus(self, cycle_phase: str) -> str:
        """Get nutrition focus based on cycle phase"""
        focus_areas = {
            "menstrual": "Iron-rich foods, anti-inflammatory nutrients",
            "follicular": "Lean proteins, complex carbs for energy",
            "ovulation": "Antioxidants, fiber-rich foods",
            "luteal": "Magnesium, B-vitamins for mood support"
        }
        return focus_areas.get(cycle_phase, "Balanced nutrition")


class FoodDatabaseTool(BaseTool):
    """
    Simulates a nutrition database API like Edamam or USDA FoodData Central.
    Returns foods rich in specific nutrients needed for menstrual health.
    """
    name: str = "FoodDatabaseTool"
    description: str = "Search for foods rich in specific nutrients from nutrition database API"

    def _run(self, nutrient_needed: str) -> Dict[str, Any]:
        """
        Return foods rich in the specified nutrient
        """
        try:
            logger.info(f"Searching nutrition database for foods rich in: {nutrient_needed}")
            
            # Comprehensive nutrition database for menstrual health
            nutrition_db = {
                "iron": {
                    "foods": [
                        {"name": "Spinach", "iron_mg": 2.7, "serving": "1 cup raw"},
                        {"name": "Dark Chocolate (70% cacao)", "iron_mg": 3.3, "serving": "1 oz"},
                        {"name": "Lentils", "iron_mg": 6.6, "serving": "1 cup cooked"},
                        {"name": "Pumpkin Seeds", "iron_mg": 2.5, "serving": "1 oz"},
                        {"name": "Quinoa", "iron_mg": 2.8, "serving": "1 cup cooked"},
                        {"name": "Tofu", "iron_mg": 3.4, "serving": "1/2 cup"},
                        {"name": "Cashews", "iron_mg": 1.9, "serving": "1 oz"}
                    ],
                    "daily_need": "18mg for menstruating women",
                    "absorption_tips": "Combine with vitamin C foods like citrus or bell peppers"
                },
                
                "magnesium": {
                    "foods": [
                        {"name": "Pumpkin Seeds", "magnesium_mg": 168, "serving": "1 oz"},
                        {"name": "Dark Chocolate", "magnesium_mg": 64, "serving": "1 oz"},
                        {"name": "Avocado", "magnesium_mg": 58, "serving": "1 medium"},
                        {"name": "Almonds", "magnesium_mg": 80, "serving": "1 oz"},
                        {"name": "Spinach", "magnesium_mg": 157, "serving": "1 cup cooked"},
                        {"name": "Black Beans", "magnesium_mg": 60, "serving": "1/2 cup"},
                        {"name": "Banana", "magnesium_mg": 32, "serving": "1 medium"}
                    ],
                    "daily_need": "320mg for adult women",
                    "benefits": "Reduces cramps, improves mood, supports muscle function"
                },
                
                "omega_3": {
                    "foods": [
                        {"name": "Salmon", "omega3_g": 1.8, "serving": "3.5 oz"},
                        {"name": "Walnuts", "omega3_g": 2.5, "serving": "1 oz"},
                        {"name": "Chia Seeds", "omega3_g": 5.0, "serving": "1 oz"},
                        {"name": "Flaxseeds", "omega3_g": 6.4, "serving": "1 tbsp ground"},
                        {"name": "Sardines", "omega3_g": 1.5, "serving": "3.5 oz"},
                        {"name": "Hemp Seeds", "omega3_g": 1.0, "serving": "1 tbsp"}
                    ],
                    "daily_need": "1.1g for adult women",
                    "benefits": "Reduces inflammation, supports brain health, may reduce PMS"
                },
                
                "vitamin_b6": {
                    "foods": [
                        {"name": "Chickpeas", "b6_mg": 1.1, "serving": "1 cup"},
                        {"name": "Tuna", "b6_mg": 0.9, "serving": "3 oz"},
                        {"name": "Salmon", "b6_mg": 0.6, "serving": "3 oz"},
                        {"name": "Sweet Potato", "b6_mg": 0.3, "serving": "1 medium"},
                        {"name": "Sunflower Seeds", "b6_mg": 0.2, "serving": "1 oz"},
                        {"name": "Banana", "b6_mg": 0.4, "serving": "1 medium"}
                    ],
                    "daily_need": "1.3mg for adult women",
                    "benefits": "May reduce PMS symptoms, supports neurotransmitter production"
                },
                
                "calcium": {
                    "foods": [
                        {"name": "Kale", "calcium_mg": 101, "serving": "1 cup chopped"},
                        {"name": "Sardines", "calcium_mg": 325, "serving": "3 oz with bones"},
                        {"name": "Almonds", "calcium_mg": 75, "serving": "1 oz"},
                        {"name": "Tahini", "calcium_mg": 64, "serving": "1 tbsp"},
                        {"name": "Broccoli", "calcium_mg": 43, "serving": "1 cup"},
                        {"name": "Figs", "calcium_mg": 121, "serving": "1/2 cup dried"}
                    ],
                    "daily_need": "1000mg for adult women",
                    "benefits": "Bone health, may reduce PMS symptoms"
                },

                "zinc": {
                    "foods": [
                        {"name": "Pumpkin Seeds", "zinc_mg": 2.2, "serving": "1 oz"},
                        {"name": "Cashews", "zinc_mg": 1.6, "serving": "1 oz"},
                        {"name": "Hemp Seeds", "zinc_mg": 3.0, "serving": "1 oz"},
                        {"name": "Lentils", "zinc_mg": 2.5, "serving": "1 cup cooked"},
                        {"name": "Dark Chocolate", "zinc_mg": 0.9, "serving": "1 oz"}
                    ],
                    "daily_need": "8mg for adult women",
                    "benefits": "Immune support, wound healing, hormone balance"
                }
            }
            
            # Normalize nutrient name for lookup
            nutrient_key = nutrient_needed.lower().replace(" ", "_").replace("-", "_")
            
            if nutrient_key in nutrition_db:
                result = nutrition_db[nutrient_key]
                result["query"] = nutrient_needed
                result["search_timestamp"] = datetime.now().isoformat()
                result["data_source"] = "Mock Nutrition Database (Simulated USDA/Edamam)"
                
                # Add recipe suggestions
                result["recipe_ideas"] = self._get_recipe_suggestions(nutrient_key)
                
                logger.info(f"Found {len(result['foods'])} foods rich in {nutrient_needed}")
                return result
            else:
                # Generic response for unknown nutrients
                return {
                    "query": nutrient_needed,
                    "foods": [
                        {"name": "Leafy Greens", "benefit": "Rich in various nutrients"},
                        {"name": "Nuts and Seeds", "benefit": "Good source of healthy fats and minerals"},
                        {"name": "Whole Grains", "benefit": "Provide B vitamins and fiber"}
                    ],
                    "message": f"General nutrient-rich foods (specific data for '{nutrient_needed}' not available)",
                    "data_source": "Mock Nutrition Database",
                    "search_timestamp": datetime.now().isoformat()
                }
                
        except Exception as e:
            logger.error(f"Error searching nutrition database: {e}")
            return {
                "error": f"Failed to search for foods rich in {nutrient_needed}",
                "query": nutrient_needed,
                "data_source": "Mock Nutrition Database"
            }

    def _get_recipe_suggestions(self, nutrient_key: str) -> List[str]:
        """Get simple recipe suggestions for the nutrient"""
        recipe_suggestions = {
            "iron": [
                "Spinach and lentil curry with quinoa",
                "Dark chocolate energy balls with pumpkin seeds",
                "Tofu stir-fry with cashews and bell peppers"
            ],
            "magnesium": [
                "Chocolate avocado smoothie with pumpkin seeds",
                "Spinach and black bean salad",
                "Almond butter banana toast"
            ],
            "omega_3": [
                "Salmon with walnut-crusted quinoa",
                "Chia seed pudding with hemp hearts",
                "Flaxseed smoothie with berries"
            ],
            "vitamin_b6": [
                "Chickpea and sweet potato curry",
                "Tuna salad with sunflower seeds",
                "Banana and sunflower seed smoothie"
            ],
            "calcium": [
                "Kale and tahini salad",
                "Sardine toast with almond butter",
                "Fig and almond energy bites"
            ],
            "zinc": [
                "Pumpkin seed pesto pasta",
                "Cashew and hemp seed trail mix",
                "Lentil soup with pumpkin seeds"
            ]
        }
        return recipe_suggestions.get(nutrient_key, ["Nutrient-rich smoothie bowl", "Mixed nuts and seeds snack"])