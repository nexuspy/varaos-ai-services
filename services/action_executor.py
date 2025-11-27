import logging
from typing import Dict, Any, Optional
from services.intent_classifier import IntentClassifier
from agents.gemini2_5_agent import Gemini25Agent

logger = logging.getLogger(__name__)

class ActionExecutor:
    """
    Service to execute actions based on classified intent.
    """
    
    def __init__(self):
        self.classifier = IntentClassifier()
        self.agent = Gemini25Agent()
        
    async def process_prompt(self, prompt: str, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Main entry point: Classify intent and execute corresponding action.
        """
        # 1. Classify Intent
        classification = await self.classifier.classify(prompt, context)
        intent = classification.get("intent")
        logger.info(f"Classified intent: {intent} for prompt: {prompt}")
        
        # 2. Route to Handler
        if intent == "CREATE_WORKFLOW":
            return await self._handle_workflow_creation(prompt, classification)
        elif intent == "EXECUTE_ACTION":
            return await self._handle_execution(prompt, classification)
        elif intent == "GENERAL_QUERY" or intent == "EXPLAIN":
            return await self._handle_general_query(prompt, classification)
        else:
            # Fallback
            return await self._handle_general_query(prompt, classification)

    async def _handle_workflow_creation(self, prompt: str, classification: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle workflow creation requests.
        For now, this might just return a structured plan or call the automation builder API.
        """
        # TODO: Integrate with actual Automation Builder logic
        return {
            "status": "success",
            "action": "create_workflow",
            "message": "I've identified you want to create a workflow.",
            "data": {
                "proposed_workflow": classification.get("parameters"),
                "original_intent": classification
            }
        }

    async def _handle_execution(self, prompt: str, classification: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle direct execution requests.
        """
        # TODO: Integrate with internal tools/APIs
        return {
            "status": "success",
            "action": "execute_tool",
            "message": "I'm ready to execute this action, but I need confirmation.",
            "data": {
                "tool": classification.get("parameters", {}).get("tool"),
                "params": classification.get("parameters")
            }
        }

    async def _handle_general_query(self, prompt: str, classification: Dict[str, Any]) -> Dict[str, Any]:
        """
        Handle general chat/queries using the standard agent.
        """
        response = await self.agent.generate_response(prompt)
        return {
            "status": "success",
            "action": "chat_response",
            "message": response.get("response"),
            "data": response
        }
