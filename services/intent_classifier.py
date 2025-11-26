import google.generativeai as genai
import json
import logging
from typing import Dict, Any, Optional
from config import config

logger = logging.getLogger(__name__)

class IntentClassifier:
    """
    Service to classify user intent from natural language prompts.
    """
    
    def __init__(self):
        self.api_key = config.GOOGLE_API_KEY
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY not configured")
        
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')

    async def classify(self, prompt: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Classify the user's intent.
        
        Returns a dictionary with:
        - intent: "CREATE_WORKFLOW", "EXECUTE_ACTION", "GENERAL_QUERY", "EXPLAIN"
        - confidence: float (0.0 - 1.0)
        - parameters: extracted parameters relevant to the intent
        """
        
        system_instruction = """
        You are an intelligent intent classifier for an AI automation system.
        Analyze the user's prompt and determine the most likely intent.
        
        Possible Intents:
        1. CREATE_WORKFLOW: User wants to build, create, or design a new automation workflow. (e.g., "Create a workflow to scrape Google", "Build an automation for email marketing")
        2. EXECUTE_ACTION: User wants to perform a specific action immediately. (e.g., "Send an email to x", "Check the weather", "Run the daily report")
        3. GENERAL_QUERY: User is asking a general question or chatting. (e.g., "How are you?", "What is the capital of France?")
        4. EXPLAIN: User wants an explanation of a system feature or previous action.
        
        Output strictly valid JSON with the following structure:
        {
            "intent": "INTENT_NAME",
            "confidence": 0.95,
            "parameters": {
                "key": "value"
            },
            "reasoning": "Brief explanation of why this intent was chosen"
        }
        """
        
        full_prompt = f"{system_instruction}\n\nUser Prompt: {prompt}\nContext: {json.dumps(context) if context else '{}'}"
        
        try:
            response = self.model.generate_content(full_prompt)
            text_response = response.text.strip()
            
            # Clean up potential markdown code blocks
            if text_response.startswith("```json"):
                text_response = text_response[7:]
            if text_response.endswith("```"):
                text_response = text_response[:-3]
                
            return json.loads(text_response)
            
        except json.JSONDecodeError:
            logger.error(f"Failed to parse JSON from intent classifier: {text_response}")
            return {
                "intent": "GENERAL_QUERY",
                "confidence": 0.0,
                "parameters": {},
                "reasoning": "Failed to parse classifier response"
            }
        except Exception as e:
            logger.error(f"Error in intent classification: {e}")
            return {
                "intent": "GENERAL_QUERY",
                "confidence": 0.0,
                "parameters": {},
                "reasoning": f"Error: {str(e)}"
            }
