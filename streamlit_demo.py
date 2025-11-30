import streamlit as st
import requests
import json
import time
from datetime import datetime

# Page configuration
st.set_page_config(
    page_title="MenstruAI - Multi-Agent Health Consultation",
    page_icon="🌸",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main-header {
        text-align: center;
        color: #ff6b9d;
        font-size: 3em;
        margin-bottom: 30px;
    }
    .agent-card {
        background: linear-gradient(135deg, #ff6b9d, #c44569);
        padding: 20px;
        border-radius: 10px;
        margin: 10px 0;
        color: white;
    }
    .status-pending {
        background-color: #f39c12;
        color: white;
        padding: 5px 10px;
        border-radius: 15px;
        font-size: 12px;
    }
    .status-running {
        background-color: #3498db;
        color: white;
        padding: 5px 10px;
        border-radius: 15px;
        font-size: 12px;
    }
    .status-completed {
        background-color: #27ae60;
        color: white;
        padding: 5px 10px;
        border-radius: 15px;
        font-size: 12px;
    }
    .status-failed {
        background-color: #e74c3c;
        color: white;
        padding: 5px 10px;
        border-radius: 15px;
        font-size: 12px;
    }
</style>
""", unsafe_allow_html=True)

# Configuration
API_BASE_URL = "http://0.0.0.0:8001"

# Sidebar configuration
st.sidebar.title("⚙️ Configuration")
server_url = st.sidebar.text_input("Server URL", value=API_BASE_URL)

# Main header
st.markdown('<h1 class="main-header">🌸 MenstruAI</h1>', unsafe_allow_html=True)
st.markdown('<p style="text-align: center; font-size: 1.2em; color: #666;">Multi-Agent Menstrual Health Consultation Service</p>', unsafe_allow_html=True)

# Check server status
def check_server_status():
    try:
        response = requests.get(f"{server_url}/health", timeout=5)
        if response.status_code == 200:
            return response.json()
        else:
            return None
    except Exception as e:
        return None

# Display server status
server_status = check_server_status()
if server_status:
    st.success(f"✅ Server is healthy - {server_status.get('jobs_active', 0)} active jobs, {server_status.get('jobs_completed', 0)} completed")
else:
    st.error("❌ Server is not responding. Please check if the server is running on " + server_url)

# Tabs for different functionalities
tab1, tab2, tab3, tab4 = st.tabs(["🤖 Multi-Agent Consultation", "👩‍⚕️ Clinical Assessment", "🥗 Nutrition Guidance", "🧘‍♀️ Movement Coaching"])

def start_job(endpoint, identifier, input_data):
    """Start a job with the specified endpoint"""
    try:
        payload = {
            "identifier_from_purchaser": identifier,
            "input_data": input_data
        }
        response = requests.post(f"{server_url}{endpoint}", json=payload, timeout=30)
        if response.status_code == 200:
            return response.json()
        else:
            st.error(f"Error: {response.status_code} - {response.text}")
            return None
    except Exception as e:
        st.error(f"Request failed: {str(e)}")
        return None

def check_job_status(job_id):
    """Check the status of a job"""
    try:
        response = requests.get(f"{server_url}/status?job_id={job_id}", timeout=10)
        if response.status_code == 200:
            return response.json()
        else:
            return None
    except Exception as e:
        return None

def display_job_status(status_data):
    """Display job status with appropriate styling"""
    if not status_data:
        return
    
    status = status_data.get('status', 'unknown')
    if status == 'awaiting_payment':
        st.markdown('<span class="status-pending">⏳ Awaiting Payment</span>', unsafe_allow_html=True)
    elif status == 'running':
        st.markdown('<span class="status-running">🔄 Running</span>', unsafe_allow_html=True)
    elif status == 'completed':
        st.markdown('<span class="status-completed">✅ Completed</span>', unsafe_allow_html=True)
    elif status == 'failed':
        st.markdown('<span class="status-failed">❌ Failed</span>', unsafe_allow_html=True)
    else:
        st.markdown(f'<span class="status-pending">❓ {status}</span>', unsafe_allow_html=True)

# Tab 1: Multi-Agent Consultation
with tab1:
    st.header("🤖 Complete Multi-Agent Consultation")
    st.write("Get comprehensive insights from all three specialist agents:")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("""
        <div class="agent-card">
            <h4>👩‍⚕️ Clinical Sentinel</h4>
            <p>Risk assessment and medical guidance</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col2:
        st.markdown("""
        <div class="agent-card">
            <h4>🥗 Functional Nutritionist</h4>
            <p>Cycle-synced nutrition recommendations</p>
        </div>
        """, unsafe_allow_html=True)
    
    with col3:
        st.markdown("""
        <div class="agent-card">
            <h4>🧘‍♀️ Somatic Coach</h4>
            <p>Movement and body awareness guidance</p>
        </div>
        """, unsafe_allow_html=True)
    
    with st.form("multi_agent_form"):
        identifier = st.text_input("Your Identifier", value="user_" + str(int(time.time())))
        user_input = st.text_area("Describe your menstrual health concern:", 
                                  placeholder="e.g., I have severe cramps and feel tired during my period. What can help?",
                                  height=100)
        cycle_day = st.number_input("Current cycle day (optional)", min_value=1, max_value=35, value=1)
        urgency = st.selectbox("Urgency Level", ["Low", "Moderate", "High", "Emergency"])
        
        submitted = st.form_submit_button("🚀 Start Consultation")
        
        if submitted and user_input:
            input_data = {
                "user_input": user_input,
                "cycle_day": cycle_day,
                "urgency_level": urgency
            }
            
            with st.spinner("Creating consultation request..."):
                result = start_job("/start_job", identifier, input_data)
            
            if result:
                st.success(f"✅ Consultation request created! Job ID: {result['job_id']}")
                st.json(result)
                
                # Store job ID in session state for status checking
                if 'jobs' not in st.session_state:
                    st.session_state.jobs = []
                st.session_state.jobs.append(result['job_id'])

# Tab 2: Clinical Assessment
with tab2:
    st.header("👩‍⚕️ Clinical Sentinel Assessment")
    st.write("Get specialized clinical risk assessment for your symptoms.")
    
    with st.form("clinical_form"):
        identifier = st.text_input("Your Identifier", value="clinical_user_" + str(int(time.time())))
        symptoms = st.text_area("Current Symptoms:", 
                               placeholder="e.g., Heavy bleeding, severe pain, unusual discharge...",
                               height=80)
        cycle_day = st.number_input("Current cycle day", min_value=1, max_value=35, value=1)
        pain_level = st.selectbox("Pain Level", ["None", "Mild", "Moderate", "Severe"])
        
        submitted = st.form_submit_button("🩺 Get Clinical Assessment")
        
        if submitted and symptoms:
            input_data = {
                "symptoms": symptoms,
                "cycle_day": cycle_day,
                "pain_level": pain_level
            }
            
            with st.spinner("Processing clinical assessment..."):
                result = start_job("/a1/start_job", identifier, input_data)
            
            if result:
                st.success(f"✅ Clinical assessment started! Job ID: {result['job_id']}")
                st.json(result)

# Tab 3: Nutrition Guidance
with tab3:
    st.header("🥗 Functional Nutritionist Guidance")
    st.write("Get personalized nutrition recommendations for your menstrual cycle.")
    
    with st.form("nutrition_form"):
        identifier = st.text_input("Your Identifier", value="nutrition_user_" + str(int(time.time())))
        dietary_concerns = st.text_area("Dietary Concerns:", 
                                       placeholder="e.g., I crave sugar during PMS and feel bloated...",
                                       height=80)
        cycle_phase = st.selectbox("Current Cycle Phase", ["Menstrual", "Follicular", "Ovulation", "Luteal", "Not Sure"])
        current_diet = st.text_input("Current Diet Style", placeholder="e.g., vegetarian, keto, no restrictions")
        
        submitted = st.form_submit_button("🍎 Get Nutrition Guidance")
        
        if submitted and dietary_concerns:
            input_data = {
                "dietary_concerns": dietary_concerns,
                "cycle_phase": cycle_phase,
                "current_diet": current_diet
            }
            
            with st.spinner("Preparing nutrition recommendations..."):
                result = start_job("/a2/start_job", identifier, input_data)
            
            if result:
                st.success(f"✅ Nutrition consultation started! Job ID: {result['job_id']}")
                st.json(result)

# Tab 4: Movement Coaching
with tab4:
    st.header("🧘‍♀️ Somatic Movement Coaching")
    st.write("Get movement and body awareness guidance for your menstrual cycle.")
    
    with st.form("somatic_form"):
        identifier = st.text_input("Your Identifier", value="somatic_user_" + str(int(time.time())))
        movement_concerns = st.text_area("Movement Concerns:", 
                                        placeholder="e.g., I feel stiff and have lower back pain during my period...",
                                        height=80)
        fitness_level = st.selectbox("Current Fitness Level", ["Beginner", "Intermediate", "Advanced", "Recovering from injury"])
        preferred_activities = st.text_input("Preferred Activities", placeholder="e.g., yoga, walking, strength training")
        
        submitted = st.form_submit_button("🏃‍♀️ Get Movement Guidance")
        
        if submitted and movement_concerns:
            input_data = {
                "movement_concerns": movement_concerns,
                "fitness_level": fitness_level,
                "preferred_activities": preferred_activities
            }
            
            with st.spinner("Creating movement plan..."):
                result = start_job("/a3/start_job", identifier, input_data)
            
            if result:
                st.success(f"✅ Movement coaching started! Job ID: {result['job_id']}")
                st.json(result)

# Job Status Checker
st.header("📋 Job Status Checker")
job_id_input = st.text_input("Enter Job ID to check status:")
if st.button("🔍 Check Status"):
    if job_id_input:
        with st.spinner("Checking job status..."):
            status = check_job_status(job_id_input)
        
        if status:
            col1, col2 = st.columns([1, 3])
            with col1:
                display_job_status(status)
            with col2:
                st.write(f"**Job ID:** {status.get('job_id')}")
                
            if status.get('result'):
                st.subheader("📝 Results:")
                st.write(status['result'])
            elif status.get('error'):
                st.error(f"❌ Error: {status['error']}")
            else:
                st.info("⏳ Job is still processing...")
        else:
            st.error("❌ Could not retrieve job status. Check the job ID.")

# Recent Jobs (if any stored in session state)
if 'jobs' in st.session_state and st.session_state.jobs:
    st.header("📚 Recent Jobs")
    for job_id in reversed(st.session_state.jobs[-5:]):  # Show last 5 jobs
        with st.expander(f"Job: {job_id}"):
            status = check_job_status(job_id)
            if status:
                display_job_status(status)
                if status.get('result'):
                    st.write("**Result:**", status['result'][:200] + "..." if len(status['result']) > 200 else status['result'])

# Footer
st.markdown("---")
st.markdown("🌸 **MenstruAI** - Empowering women through AI-powered menstrual health insights")
st.markdown("*Powered by Masumi Network and CrewAI*")
