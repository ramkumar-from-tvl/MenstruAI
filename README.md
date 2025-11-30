# 🌸 MenstruAI - Multi-Agent Menstrual Health Consultation System

**MenstruAI** is an innovative AI-powered health consultation platform that combines three specialized health agents to provide comprehensive menstrual health guidance. Built with CrewAI framework and integrated with Masumi Network's decentralized payment system on Cardano blockchain.

## 🎯 **Key Features**

- **🤖 Multi-Agent Intelligence**: Three specialized AI agents working together
  - **👩‍⚕️ Clinical Sentinel**: Medical risk assessment and clinical guidance
  - **🥗 Functional Nutritionist**: Cycle-synced nutrition recommendations
  - **🧘‍♀️ Somatic Movement Coach**: Body awareness and movement therapy
- **💳 Blockchain Payments**: Integrated with Masumi Network for decentralized payments
- **🌐 Web Interface**: Beautiful Streamlit demo for easy interaction
- **🔒 Privacy-First**: Secure, confidential health consultations
- **📱 API-Ready**: RESTful API following MIP-003 specification
- **🧪 Development Mode**: Test without real payments for development

## 🚀 **Quick Start**

### Prerequisites
- Python >= 3.10 and < 3.13
- Git
- Virtual environment (venv or conda)

### 1. Clone and Setup

```bash
git clone https://github.com/ramkumar-from-tvl/MenstruAI.git
cd MenstruAI

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 2. Environment Configuration

```bash
# Copy environment template
cp .env.example .env

# Edit .env file with your API keys
nano .env  # or use your preferred editor
```

**Required API Keys:**
- **GEMINI_API_KEY**: Get from [Google AI Studio](https://makersuite.google.com/app/apikey)
- **GOOGLE_API_KEY**: Same as Gemini API key
- **MASUMI Configuration**: For blockchain payments (optional for development)

### 3. Development Mode (Recommended for Testing)

Set `DEVELOPMENT_MODE=true` in your `.env` file to bypass real payments:

```bash
# In .env file
DEVELOPMENT_MODE=true
```

### 4. Run the Application

**Option A: FastAPI Server**
```bash
python mip003_exact_server.py
```
Server runs on: http://0.0.0.0:8001

**Option B: Streamlit Demo**
```bash
streamlit run streamlit_demo.py
```
Demo runs on: http://localhost:8501

## 🤖 **The Three AI Agents**

### 👩‍⚕️ Clinical Sentinel
- **Role**: Medical risk assessment and symptom evaluation
- **Capabilities**: Identifies potential health concerns, provides evidence-based medical guidance
- **Use Cases**: Unusual symptoms, pain assessment, when to seek medical care

### 🥗 Functional Nutritionist  
- **Role**: Nutrition optimization for menstrual health
- **Capabilities**: Cycle-synced meal planning, supplement recommendations, hormone balance
- **Use Cases**: PMS management, energy optimization, dietary concerns

### 🧘‍♀️ Somatic Movement Coach
- **Role**: Body awareness and movement therapy
- **Capabilities**: Pain relief exercises, stress reduction techniques, body alignment
- **Use Cases**: Cramp relief, posture improvement, mind-body connection

## 🛠️ **API Endpoints**

The MenstruAI server provides RESTful endpoints following the MIP-003 specification:

### Core Endpoints

```bash
# Health check
GET /health

# Multi-agent consultation (all three agents)
POST /start_job
{
  "identifier_from_purchaser": "user_123",
  "input_data": {
    "user_input": "I have severe cramps and low energy",
    "cycle_day": 2,
    "urgency_level": "Moderate"
  }
}

# Individual agent consultations
POST /a1/start_job  # Clinical Sentinel only
POST /a2/start_job  # Nutritionist only  
POST /a3/start_job  # Somatic Coach only

# Check job status
GET /status?job_id=your_job_id
```

### Example Usage

```bash
# Start a complete consultation
curl -X POST "http://0.0.0.0:8001/start_job" \
-H "Content-Type: application/json" \
-d '{
    "identifier_from_purchaser": "user_' + $(date +%s) + '",
    "input_data": {
        "user_input": "I have irregular periods and mood swings",
        "cycle_day": 15,
        "urgency_level": "Moderate"  
    }
}'

# Check status
curl "http://0.0.0.0:8001/status?job_id=YOUR_JOB_ID"
```

## 🌐 **Streamlit Demo Interface**

Access the beautiful web interface at: http://localhost:8501

### Features:
- **🤖 Multi-Agent Consultation**: Get insights from all three agents
- **👩‍⚕️ Clinical Assessment**: Focused medical evaluation  
- **🥗 Nutrition Guidance**: Personalized dietary recommendations
- **🧘‍♀️ Movement Coaching**: Body awareness and exercise guidance
- **📋 Job Status Tracker**: Monitor consultation progress
- **🎨 Beautiful UI**: Intuitive, health-focused design

## 💳 **Payment Integration (Production)**

MenstruAI integrates with Masumi Network for decentralized payments on Cardano:

### Development Mode (Default)
```bash
# In .env file
DEVELOPMENT_MODE=true
```
- No real payments required
- Instant job processing
- Perfect for testing and development

### Production Mode  
```bash
# In .env file  
DEVELOPMENT_MODE=false
PAYMENT_SERVICE_URL=https://masumi-payment-service-production-683e.up.railway.app/api/v1
PAYMENT_API_KEY=your_masumi_api_key
AGENT_IDENTIFIER=your_registered_agent_id
SELLER_VKEY=your_cardano_wallet_vkey
NETWORK=Preprod  # or Mainnet
```

### Setting Up Production Payments

1. **Get Test ADA**: Visit [Cardano Faucet](https://docs.cardano.org/cardano-testnets/tools/faucet)
2. **Register Agent**: Use [Masumi Network Documentation](https://docs.masumi.network)
3. **Configure Environment**: Update `.env` with your Masumi credentials

## 🏗️ **Architecture & Technology Stack**

### Core Technologies
- **🐍 Python 3.10+**: Main programming language
- **🤖 CrewAI**: Multi-agent orchestration framework
- **⚡ FastAPI**: High-performance API framework
- **🎨 Streamlit**: Interactive web interface
- **🧠 Google Gemini AI**: Advanced language model
- **⛓️ Masumi Network**: Cardano-based payment system

### Project Structure
```
MenstruAI/
├── 📄 mip003_exact_server.py     # Main FastAPI server
├── 🎨 streamlit_demo.py          # Web interface
├── 🤖 menstruai_crew.py         # Agent definitions  
├── 🧠 backend/
│   ├── agents.py                 # Agent configurations
│   ├── tools/                    # Agent tools
│   └── utils/                    # Utilities
├── 📋 requirements.txt           # Dependencies
├── 🔒 .env.example              # Environment template
└── 📚 README.md                 # This file
```

### Agent Architecture
Each agent is specialized with:
- **Unique Role & Backstory**: Specialized medical knowledge
- **Specific Goals**: Targeted health outcomes  
- **Custom Tools**: Domain-specific capabilities
- **Memory & Context**: Conversation awareness

## � **Development & Testing**

### Local Testing
```bash
# Test individual agents
python -c "from menstruai_crew import MenstruAIAgents; agents = MenstruAIAgents(); print(agents.create_clinical_sentinel())"

# Test API endpoints
curl -X GET "http://0.0.0.0:8001/health"

# Test complete workflow
curl -X POST "http://0.0.0.0:8001/start_job" \
-H "Content-Type: application/json" \
-d '{"identifier_from_purchaser": "test_user", "input_data": {"user_input": "test symptoms"}}'
```

### Environment Variables Reference

| Variable | Description | Required | Default |
|----------|-------------|----------|---------|
| `DEVELOPMENT_MODE` | Bypass payments for testing | No | `false` |
| `GEMINI_API_KEY` | Google AI API key | Yes | - |
| `PAYMENT_SERVICE_URL` | Masumi payment service URL | Production | - |
| `PAYMENT_API_KEY` | Masumi API key | Production | - |
| `AGENT_IDENTIFIER` | Registered agent ID | Production | - |
| `SELLER_VKEY` | Cardano wallet key | Production | - |
| `NETWORK` | Cardano network | Production | `Preprod` |

## 🚀 **Deployment**

### Docker Deployment (Coming Soon)
```bash
# Build image
docker build -t menstruai .

# Run container
docker run -p 8001:8001 -p 8501:8501 --env-file .env menstruai
```

### Cloud Deployment
- **Railway**: Connect GitHub repo for auto-deployment
- **Heroku**: Use provided Procfile
- **DigitalOcean**: Deploy on App Platform
- **AWS**: Use ECS or Lambda for serverless

## ⚠️ **Important Disclaimers**

> **Medical Disclaimer**: MenstruAI provides educational information only and is not a substitute for professional medical advice, diagnosis, or treatment. Always consult with qualified healthcare providers for medical concerns.

> **AI Limitations**: AI responses are based on training data and may not reflect the most current medical knowledge. Use as supplementary information only.

> **Privacy**: While we prioritize privacy, avoid sharing highly sensitive personal medical information in consultations.

## 🤝 **Contributing**

We welcome contributions to MenstruAI! Here's how you can help:

### Ways to Contribute
- 🐛 **Bug Reports**: Submit issues with detailed descriptions
- 💡 **Feature Requests**: Suggest new health-focused features  
- 🔧 **Code Contributions**: Submit pull requests with improvements
- 📚 **Documentation**: Help improve setup guides and API docs
- 🧪 **Testing**: Test with different health scenarios and report findings

### Development Setup
```bash
# Fork the repository
git clone https://github.com/your-username/MenstruAI.git
cd MenstruAI

# Create feature branch
git checkout -b feature/your-feature-name

# Make changes and test
# ... your development work ...

# Commit and push
git add .
git commit -m "Add: your feature description"  
git push origin feature/your-feature-name

# Create pull request on GitHub
```

## 📜 **License**

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 **Acknowledgments**

- **CrewAI Team**: For the amazing multi-agent framework
- **Masumi Network**: For decentralized payment infrastructure  
- **Google AI**: For the powerful Gemini language model
- **Cardano Foundation**: For the sustainable blockchain platform
- **Open Source Community**: For tools and inspiration

## 📞 **Support & Contact**

- 🐛 **Issues**: [GitHub Issues](https://github.com/ramkumar-from-tvl/MenstruAI/issues)
- 💬 **Discussions**: [GitHub Discussions](https://github.com/ramkumar-from-tvl/MenstruAI/discussions)
- 📧 **Email**: [Your contact email]
- 🌐 **Website**: [Your project website]

---

## 📚 **Additional Resources**

### Technical Documentation
- [CrewAI Documentation](https://docs.crewai.com) - Multi-agent framework
- [Masumi Network Docs](https://docs.masumi.network) - Payment integration
- [FastAPI Documentation](https://fastapi.tiangolo.com) - API framework
- [Streamlit Documentation](https://docs.streamlit.io) - Web interface

### Health & Medical Resources  
- [American College of Obstetricians and Gynecologists](https://www.acog.org)
- [International Association for the Study of Pain](https://www.iasp-pain.org)
- [Menstrual Cycle Research](https://www.menstrualcycleresearch.org)

### Blockchain & Cardano
- [Cardano Documentation](https://docs.cardano.org)
- [Cardano Testnet Faucet](https://docs.cardano.org/cardano-testnets/tools/faucet)
- [Cardano Developer Portal](https://developers.cardano.org)

---

<div align="center">

**🌸 Made with ❤️ for Women's Health 🌸**

*Empowering women through AI-powered menstrual health insights*

</div>
