from typing import Dict, Any, Literal

class LLMWrapper:
    def __init__(self, model: Literal["gemini", "gpt", "claude"]):
        self.model = model

    async def prepare_prompt(self, user_prompt: str, context: Dict[str, Any] = None) -> str:
        context = context or {}
        formatted_prompt = self._structure_prompt(user_prompt, context)
        return formatted_prompt

    def _structure_prompt(self, prompt: str, context: Dict[str, Any]) -> str:
        """
        Normalizes prompts for different LLMs for consistent automation results.
        """

        if self.model == "gemini":
            return f"""
            {{
              "task": "automation_workflow_creation",
              "prompt": "{prompt}",
              "context": {context}
            }}
            """.strip()

        elif self.model == "gpt":
            return f"""
            ## VaraOS Automation Request
            Prompt: {prompt}

            Context:
            {context}
            """.strip()

        elif self.model == "claude":
            return f"""
            <automation>
              <prompt>{prompt}</prompt>
              <context>{context}</context>
            </automation>
            """.strip()

        else:
            raise ValueError(f"Unsupported model type: {self.model}")

######################################################
## TODO:
# later route to actual LLM API (Gemini, GPT, Claude)
######################################################