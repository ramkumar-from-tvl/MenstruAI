"""
Mock Database for MenstruAI/CycleSync
Handles user profiles and wallet balance storage using JSON files.
"""
import json
import os
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from logging_config import get_logger

logger = get_logger(__name__)

class MockDB:
    def __init__(self, db_file: str = "backend/utils/user_data.json"):
        self.db_file = db_file
        self.ensure_db_exists()
        logger.info(f"MockDB initialized with file: {db_file}")

    def ensure_db_exists(self):
        """Create the database file if it doesn't exist with default structure"""
        if not os.path.exists(self.db_file):
            # Create directory if it doesn't exist
            os.makedirs(os.path.dirname(self.db_file), exist_ok=True)
            
            # Default user data structure
            default_data = {
                "user_profile": {
                    "name": "",
                    "cycle_length": 28,
                    "last_period_date": "",
                    "goals": [],
                    "wearable_connected": False,
                    "wallet_balance": 500,  # Initial USDM balance
                    "created_at": datetime.now().isoformat(),
                    "updated_at": datetime.now().isoformat()
                },
                "agent_payments": [],  # Track agent hiring payments
                "session_logs": []     # Track session activities
            }
            
            with open(self.db_file, 'w') as f:
                json.dump(default_data, f, indent=2)
            logger.info(f"Created new database file: {self.db_file}")

    def _read_data(self) -> Dict[str, Any]:
        """Read data from JSON file"""
        try:
            with open(self.db_file, 'r') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.error(f"Error reading database: {e}")
            self.ensure_db_exists()
            return self._read_data()

    def _write_data(self, data: Dict[str, Any]) -> bool:
        """Write data to JSON file"""
        try:
            data["user_profile"]["updated_at"] = datetime.now().isoformat()
            with open(self.db_file, 'w') as f:
                json.dump(data, f, indent=2)
            logger.info("Database updated successfully")
            return True
        except Exception as e:
            logger.error(f"Error writing to database: {e}")
            return False

    def save_user_profile(self, profile_data: Dict[str, Any]) -> bool:
        """Save or update user profile data"""
        try:
            data = self._read_data()
            
            # Update user profile
            for key, value in profile_data.items():
                if key in data["user_profile"]:
                    data["user_profile"][key] = value
            
            # If this is first time setup, initialize wallet balance
            if not data["user_profile"]["name"] and "name" in profile_data:
                data["user_profile"]["wallet_balance"] = 500
                logger.info("New user profile created with 500 USDM initial balance")
            
            return self._write_data(data)
        except Exception as e:
            logger.error(f"Error saving user profile: {e}")
            return False

    def get_user_profile(self) -> Dict[str, Any]:
        """Get current user profile"""
        data = self._read_data()
        return data.get("user_profile", {})

    def get_wallet_balance(self) -> int:
        """Get current wallet balance"""
        profile = self.get_user_profile()
        return profile.get("wallet_balance", 0)

    def deduct_wallet_balance(self, amount: int, agent_name: str, description: str = "") -> bool:
        """Deduct amount from wallet balance and log the payment"""
        try:
            data = self._read_data()
            current_balance = data["user_profile"]["wallet_balance"]
            
            if current_balance < amount:
                logger.warning(f"Insufficient balance. Current: {current_balance}, Required: {amount}")
                return False
            
            # Deduct balance
            data["user_profile"]["wallet_balance"] = current_balance - amount
            
            # Log payment
            payment_record = {
                "agent_name": agent_name,
                "amount": amount,
                "description": description,
                "timestamp": datetime.now().isoformat(),
                "remaining_balance": data["user_profile"]["wallet_balance"]
            }
            
            data["agent_payments"].append(payment_record)
            
            success = self._write_data(data)
            if success:
                logger.info(f"💸 Paid {amount} USDM to {agent_name}. Remaining balance: {data['user_profile']['wallet_balance']}")
            
            return success
        except Exception as e:
            logger.error(f"Error deducting wallet balance: {e}")
            return False

    def add_session_log(self, log_entry: Dict[str, Any]) -> bool:
        """Add a session log entry with privacy protection"""
        try:
            data = self._read_data()
            log_entry["timestamp"] = datetime.now().isoformat()
            
            # PRIVACY: Don't store raw user input - only store anonymized metadata
            if "user_input" in log_entry:
                # Store only the length and a hash, not the actual content
                import hashlib
                raw_input = log_entry["user_input"]
                log_entry["input_hash"] = hashlib.sha256(raw_input.encode()).hexdigest()[:16]
                log_entry["input_length"] = len(raw_input)
                del log_entry["user_input"]  # Remove raw input
                
            data["session_logs"].append(log_entry)
            return self._write_data(data)
        except Exception as e:
            logger.error(f"Error adding session log: {e}")
            return False

    def get_payment_history(self) -> list:
        """Get payment history"""
        data = self._read_data()
        return data.get("agent_payments", [])

    def calculate_cycle_day(self) -> int:
        """Calculate current cycle day based on last period date"""
        try:
            profile = self.get_user_profile()
            last_period = profile.get("last_period_date")
            cycle_length = profile.get("cycle_length", 28)
            
            if not last_period:
                return 1  # Default to day 1 if no data
            
            last_date = datetime.fromisoformat(last_period.replace('Z', '+00:00').replace('+00:00', ''))
            current_date = datetime.now()
            
            days_since = (current_date - last_date).days
            cycle_day = (days_since % cycle_length) + 1
            
            logger.info(f"Calculated cycle day: {cycle_day} (Days since last period: {days_since})")
            return cycle_day
            
        except Exception as e:
            logger.error(f"Error calculating cycle day: {e}")
            return 1  # Default to day 1 on error

    def get_cycle_phase(self) -> str:
        """Get current menstrual cycle phase"""
        cycle_day = self.calculate_cycle_day()
        
        if 1 <= cycle_day <= 5:
            return "menstrual"
        elif 6 <= cycle_day <= 13:
            return "follicular"
        elif cycle_day == 14:
            return "ovulation"
        else:
            return "luteal"

# Global instance
db = MockDB()