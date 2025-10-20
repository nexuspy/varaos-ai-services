import google.generativeai as genai
from typing import AsyncGenerator, Dict, Any, Optional
import json
import logging
from config import config

logger = logging.getLogger(__name__)

class Gemini25Agent:
    """Agent for handling Gemini 2.5 Pro API interactions"""
    
    def __init__(self):
        self.api_key = config.GOOGLE_API_KEY
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY not configured")
        
        genai.configure(api_key=self.api_key)
        self.model = genai.GenerativeModel('gemini-2.0-flash-exp')
        self.chat_session = None
    
    def start_chat(self) -> str:
        """Start a new chat session"""
        self.chat_session = self.model.start_chat(history=[])
        return "Chat session started"
    
    async def generate_response(self, prompt: str, stream: bool = False) -> Dict[str, Any]:
        """Generate a response from Gemini"""
        try:
            if stream:
                return await self._stream_response(prompt)
            else:
                return await self._generate_simple_response(prompt)
        except Exception as e:
            logger.error(f"Error generating Gemini response: {e}")
            return {"error": str(e), "status": "failed"}
    
    async def _generate_simple_response(self, prompt: str) -> Dict[str, Any]:
        """Generate a simple response without streaming"""
        try:
            response = self.model.generate_content(prompt)
            return {
                "response": response.text,
                "status": "success",
                "model": "gemini-2.0-flash-exp",
                "usage": {
                    "prompt_tokens": len(prompt.split()),
                    "response_tokens": len(response.text.split()) if response.text else 0
                }
            }
        except Exception as e:
            logger.error(f"Error in simple generation: {e}")
            return {"error": str(e), "status": "failed"}
    
    async def _stream_response(self, prompt: str) -> Dict[str, Any]:
        """Generate a streaming response"""
        try:
            response = self.model.generate_content(prompt, stream=True)
            chunks = []
            for chunk in response:
                if chunk.text:
                    chunks.append(chunk.text)
            
            return {
                "response": "".join(chunks),
                "status": "success",
                "model": "gemini-2.0-flash-exp",
                "streamed": True,
                "chunks": len(chunks)
            }
        except Exception as e:
            logger.error(f"Error in streaming generation: {e}")
            return {"error": str(e), "status": "failed"}
    
    async def chat_response(self, message: str) -> Dict[str, Any]:
        """Generate a response in an ongoing chat session"""
        if not self.chat_session:
            self.start_chat()
        
        try:
            response = self.chat_session.send_message(message)
            return {
                "response": response.text,
                "status": "success",
                "model": "gemini-2.0-flash-exp",
                "chat_session": True
            }
        except Exception as e:
            logger.error(f"Error in chat response: {e}")
            return {"error": str(e), "status": "failed"}
    
    def get_chat_history(self) -> list:
        """Get current chat history"""
        if self.chat_session:
            return [{"role": msg.role, "content": msg.parts[0].text} 
                   for msg in self.chat_session.history]
        return [] 