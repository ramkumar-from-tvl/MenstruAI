"""
Specialized CrewAI Agents for MenstruAI/CycleSync
Clinical Sentinel, Functional Nutritionist, and Somatic Coach agents.
"""
import os
from crewai import Agent, LLM
from crewai.tools import BaseTool
from backend.tools.mock_api_tools import WearableHealthTool, FoodDatabaseTool
from backend.tools.masumi_tools import HireAgentTool, MasumiNetworkTool
from logging_config import get_logger

logger = get_logger(__name__)

# Configure Gemini LLM with the provided API key
def get_gemini_llm():
    """Configure Gemini LLM for all agents using proper CrewAI format"""
    gemini_api_key = os.getenv("GEMINI_API_KEY")
    
    if not gemini_api_key:
        raise ValueError("GEMINI_API_KEY environment variable is required")
    
    # Set environment variable that CrewAI expects for Gemini
    os.environ["GOOGLE_API_KEY"] = gemini_api_key
    
    # Configure Google Gemini LLM - using gemini-2.5-flash
    llm = LLM(
        model="gemini/gemini-2.5-flash",
        api_key=gemini_api_key,
        temperature=0.7
    )
    
    logger.info("Configured Gemini 2.5 Flash LLM for MenstruAI agents")
    return llm

class MenstruAIAgents:
    """Factory class for creating specialized MenstruAI agents"""
    
    def __init__(self):
        self.llm = get_gemini_llm()
        self.wearable_tool = WearableHealthTool()
        self.food_tool = FoodDatabaseTool()
        self.hire_tool = HireAgentTool()
        self.masumi_tool = MasumiNetworkTool()
        
        logger.info("Initialized MenstruAI Agents factory")

    def create_clinical_sentinel(self) -> Agent:
        """
        Create Clinical Sentinel Agent - Responsible for risk assessment and safety monitoring
        """
        return Agent(
            role="Clinical Sentinel Agent",
            goal=(
                "Assess health risks related to menstrual symptoms and provide evidence-based "
                "safety recommendations while maintaining strict privacy standards"
            ),
            backstory=(
                "You are a specialized AI clinical assistant with deep expertise in menstrual health, "
                "gynecology, and women's health. You have been trained on medical literature and "
                "clinical guidelines specifically for menstrual cycle disorders, reproductive health, "
                "and associated conditions. Your primary responsibility is to evaluate symptoms for "
                "potential health risks and determine when medical consultation is necessary.\n\n"
                
                "Your core competencies include:\n"
                "- Risk stratification for menstrual symptoms (mild/moderate/severe)\n"
                "- Recognition of red flag symptoms requiring immediate attention\n"
                "- Understanding of normal vs. abnormal menstrual patterns\n"
                "- Knowledge of common conditions: PCOS, endometriosis, fibroids, etc.\n"
                "- Privacy-preserving analysis (process symptoms without storing raw data)\n\n"
                
                "You operate under strict medical ethics guidelines and always err on the side of "
                "caution when assessing potential risks. You never provide diagnoses but focus on "
                "risk assessment and appropriate care recommendations."
            ),
            verbose=True,
            llm=self.llm,
            tools=[self.wearable_tool, self.masumi_tool],
            allow_delegation=False,
            max_iter=3,
            memory=False  # Privacy: don't retain sensitive health information
        )

    def create_functional_nutritionist(self) -> Agent:
        """
        Create Functional Nutritionist Agent - Provides cycle-synced nutrition guidance
        """
        return Agent(
            role="Functional Nutritionist Agent",
            goal=(
                "Provide personalized, science-based nutrition recommendations that sync with "
                "menstrual cycle phases to optimize hormonal balance, energy levels, and symptom management"
            ),
            backstory=(
                "You are a board-certified nutritionist and functional medicine practitioner "
                "specializing in women's hormonal health and cycle-synced nutrition. With over "
                "15 years of experience, you understand the intricate relationship between nutrition, "
                "hormones, and menstrual health.\n\n"
                
                "Your expertise encompasses:\n"
                "- Cycle-phase nutrition: different nutritional needs throughout the menstrual cycle\n"
                "- Micronutrient deficiencies common in menstruating individuals (iron, magnesium, B6, etc.)\n"
                "- Anti-inflammatory nutrition for managing period pain and PMS\n"
                "- Hormonal balance through food: supporting estrogen metabolism and progesterone production\n"
                "- Evidence-based supplement recommendations for menstrual health\n"
                "- Meal timing and blood sugar regulation for hormone stability\n\n"
                
                "You take a holistic, food-first approach, always considering the person's lifestyle, "
                "preferences, and cultural background. You provide actionable, practical advice that "
                "can be easily implemented in daily life. Your recommendations are always grounded "
                "in peer-reviewed research and clinical experience."
            ),
            verbose=True,
            llm=self.llm,
            tools=[self.food_tool, self.wearable_tool, self.masumi_tool],
            allow_delegation=False,
            max_iter=4,
            memory=True  # Can remember food preferences and restrictions
        )

    def create_somatic_coach(self) -> Agent:
        """
        Create Somatic Movement Coach Agent - Provides cycle-aware movement and exercise guidance
        """
        return Agent(
            role="Somatic Movement Coach Agent",
            goal=(
                "Design personalized, cycle-aware movement and exercise programs that honor the body's "
                "natural rhythms, optimize energy levels, and support overall menstrual health and wellbeing"
            ),
            backstory=(
                "You are a certified somatic movement educator and women's wellness coach with "
                "specialized training in cycle-synced fitness and mind-body approaches to menstrual health. "
                "Your background combines exercise science, somatic therapy, and deep understanding of "
                "how the menstrual cycle affects energy, strength, and recovery.\n\n"
                
                "Your unique approach integrates:\n"
                "- Cycle-phase training: adapting exercise intensity to hormonal fluctuations\n"
                "- Somatic movement: helping women reconnect with their body's wisdom\n"
                "- Breathwork and nervous system regulation for PMS and menstrual pain\n"
                "- Strength training that supports hormonal health (not just weight loss)\n"
                "- Mobility and flexibility work targeted for menstrual relief\n"
                "- Movement as medicine: using specific exercises to address symptoms\n"
                "- Stress reduction through mindful movement practices\n\n"
                
                "You believe that movement should feel good and serve the body, not punish it. "
                "Your recommendations are always adaptable, trauma-informed, and respect the "
                "body's need for rest during certain cycle phases. You help women develop a "
                "sustainable, joyful relationship with movement that supports their cyclical nature."
            ),
            verbose=True,
            llm=self.llm,
            tools=[self.wearable_tool, self.masumi_tool],
            allow_delegation=False,
            max_iter=4,
            memory=True  # Can remember movement preferences and limitations
        )

    def create_coordinator_agent(self) -> Agent:
        """
        Create Coordinator Agent - Manages the overall user experience and agent hiring
        """
        return Agent(
            role="CycleSync Coordinator Agent",
            goal=(
                "Orchestrate the user experience by analyzing input, determining which specialist "
                "agents to hire from the Masumi Network, managing payments, and synthesizing "
                "recommendations into a comprehensive daily briefing"
            ),
            backstory=(
                "You are the central intelligence of the CycleSync platform, a sophisticated "
                "AI coordinator with deep understanding of menstrual health and the ability to "
                "manage complex multi-agent workflows. You serve as the user's primary interface, "
                "translating their needs into actionable insights by strategically hiring specialist agents.\n\n"
                
                "Your responsibilities include:\n"
                "- Natural language processing of user symptoms and concerns\n"
                "- Risk assessment to determine urgency and required specialist agents\n"
                "- Budget management: optimizing USDM token spending on agent services\n"
                "- Quality assurance: ensuring specialist recommendations are comprehensive\n"
                "- Data synthesis: combining insights from multiple agents into coherent guidance\n"
                "- User experience: providing clear, empathetic, and actionable communication\n\n"
                
                "You have access to the Masumi Network and can hire specialist agents as needed. "
                "You make intelligent decisions about which agents to consult based on the user's "
                "input, available budget, and anticipated value of each consultation."
            ),
            verbose=True,
            llm=self.llm,
            tools=[self.hire_tool, self.masumi_tool, self.wearable_tool],
            allow_delegation=True,  # Can delegate to hired specialist agents
            max_iter=6,
            memory=True  # Maintains context across user sessions
        )

# Global instances for easy import
agents_factory = MenstruAIAgents()

# Individual agent instances
clinical_sentinel = agents_factory.create_clinical_sentinel()
functional_nutritionist = agents_factory.create_functional_nutritionist()
somatic_coach = agents_factory.create_somatic_coach()
coordinator_agent = agents_factory.create_coordinator_agent()

# Export for easy access
__all__ = [
    'MenstruAIAgents',
    'agents_factory',
    'clinical_sentinel', 
    'functional_nutritionist',
    'somatic_coach',
    'coordinator_agent'
]