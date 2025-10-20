from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.memory import ConversationBufferMemory
from langchain.chains import ConversationChain
from langchain.prompts import PromptTemplate
from langchain.schema import HumanMessage, AIMessage
from typing import Dict, Any, List, Optional
import logging
from config import config

logger = logging.getLogger(__name__)

class GeminiLangChainAgent:
    """LangChain-based agent with Gemini integration and memory"""
    
    def __init__(self):
        self.api_key = config.GOOGLE_API_KEY
        if not self.api_key:
            raise ValueError("GOOGLE_API_KEY not configured")
        
        # Initialize LangChain components
        self.llm = ChatGoogleGenerativeAI(
            model="gemini-2.0-flash-exp",
            google_api_key=self.api_key,
            temperature=0.7,
            max_output_tokens=2048
        )
        
        # Memory for conversation history
        self.memory = ConversationBufferMemory(
            memory_key="chat_history",
            return_messages=True
        )
        
        # Custom prompt template
        self.prompt_template = PromptTemplate(
            input_variables=["chat_history", "input"],
            template="""You are a helpful AI assistant. Use the conversation history to provide context-aware responses.

Current conversation:
{chat_history}

Human: {input}
AI Assistant:"""
        )
        
        # Initialize conversation chain
        self.conversation = ConversationChain(
            llm=self.llm,
            memory=self.memory,
            prompt=self.prompt_template,
            verbose=False
        )
    
    async def process_message(self, message: str, user_id: Optional[str] = None) -> Dict[str, Any]:
        """Process a message through the LangChain conversation chain"""
        try:
            # Add user context if provided
            if user_id:
                message = f"[User: {user_id}] {message}"
            
            # Process through LangChain
            response = await self.conversation.arun(message)
            
            return {
                "response": response,
                "status": "success",
                "model": "gemini-2.0-flash-exp",
                "langchain": True,
                "memory_used": True,
                "conversation_length": len(self.memory.chat_memory.messages)
            }
        except Exception as e:
            logger.error(f"Error in LangChain processing: {e}")
            return {"error": str(e), "status": "failed"}
    
    def add_context(self, context: str) -> str:
        """Add additional context to the conversation"""
        try:
            # Add context as a system message
            self.memory.chat_memory.add_user_message(f"Context: {context}")
            return "Context added successfully"
        except Exception as e:
            logger.error(f"Error adding context: {e}")
            return f"Error adding context: {str(e)}"
    
    def get_conversation_summary(self) -> Dict[str, Any]:
        """Get a summary of the current conversation"""
        try:
            messages = self.memory.chat_memory.messages
            return {
                "total_messages": len(messages),
                "conversation_summary": [
                    {
                        "role": "user" if isinstance(msg, HumanMessage) else "assistant",
                        "content": msg.content[:100] + "..." if len(msg.content) > 100 else msg.content
                    }
                    for msg in messages[-5:]  # Last 5 messages
                ]
            }
        except Exception as e:
            logger.error(f"Error getting conversation summary: {e}")
            return {"error": str(e)}
    
    def clear_memory(self) -> str:
        """Clear the conversation memory"""
        try:
            self.memory.clear()
            return "Memory cleared successfully"
        except Exception as e:
            logger.error(f"Error clearing memory: {e}")
            return f"Error clearing memory: {str(e)}"
    
    def set_temperature(self, temperature: float) -> str:
        """Set the model temperature for creativity control"""
        try:
            if 0 <= temperature <= 1:
                self.llm.temperature = temperature
                return f"Temperature set to {temperature}"
            else:
                return "Temperature must be between 0 and 1"
        except Exception as e:
            logger.error(f"Error setting temperature: {e}")
            return f"Error setting temperature: {str(e)}" 