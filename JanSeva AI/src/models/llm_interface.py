"""
LLM Interface
Handles interactions with language models (OpenAI GPT-4)
"""

from openai import OpenAI
from typing import Dict, List, Optional, Any
import os
import json
from loguru import logger
from tenacity import retry, stop_after_attempt, wait_exponential
import yaml


class LLMInterface:
    """
    Interface for interacting with Large Language Models.
    
    Features:
    - Prompt template management
    - Response parsing
    - Error handling and retries
    - Token usage tracking
    """
    
    def __init__(self, config: Dict):
        self.config = config
        llm_config = config.get("models", {}).get("llm", {})
        
        # Initialize OpenAI client
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in environment")
        
        self.client = OpenAI(api_key=api_key)
        
        # Model configuration
        self.model = llm_config.get("model", "gpt-4-turbo-preview")
        self.temperature = llm_config.get("temperature", 0.1)
        self.max_tokens = llm_config.get("max_tokens", 4096)
        
        # Load prompt templates
        self.prompts = self._load_prompts()
        
        # Usage tracking
        self.total_tokens = 0
        self.total_requests = 0
        
        logger.info(f"Initialized LLM interface with model: {self.model}")
    
    def _load_prompts(self) -> Dict:
        """Loads prompt templates from config"""
        prompts_path = "config/prompts.yaml"
        
        if os.path.exists(prompts_path):
            with open(prompts_path, 'r', encoding='utf-8') as f:
                prompts = yaml.safe_load(f)
            logger.info("Loaded prompt templates")
            return prompts
        else:
            logger.warning("Prompts file not found, using defaults")
            return {}
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    def complete(
        self,
        prompt: str,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[Dict] = None
    ) -> str:
        """
        Gets a completion from the LLM.
        
        Args:
            prompt: Input prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            response_format: Optional response format (e.g., {"type": "json_object"})
            
        Returns:
            Model response text
        """
        temperature = temperature or self.temperature
        max_tokens = max_tokens or self.max_tokens
        
        messages = [{"role": "user", "content": prompt}]
        
        kwargs = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens
        }
        
        if response_format:
            kwargs["response_format"] = response_format
        
        try:
            response = self.client.chat.completions.create(**kwargs)
            
            # Track usage
            self.total_tokens += response.usage.total_tokens
            self.total_requests += 1
            
            result = response.choices[0].message.content
            
            logger.debug(f"LLM completion: {len(result)} chars, {response.usage.total_tokens} tokens")
            
            return result
            
        except Exception as e:
            logger.error(f"LLM completion error: {e}")
            raise
    
    def complete_json(
        self,
        prompt: str,
        temperature: Optional[float] = None
    ) -> Dict:
        """
        Gets a JSON-formatted completion from the LLM.
        
        Args:
            prompt: Input prompt
            temperature: Sampling temperature
            
        Returns:
            Parsed JSON response
        """
        response_text = self.complete(
            prompt,
            temperature=temperature,
            response_format={"type": "json_object"}
        )
        
        try:
            # Parse JSON
            result = json.loads(response_text)
            return result
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse JSON response: {e}")
            # Try to extract JSON from markdown code blocks
            if "```json" in response_text:
                json_str = response_text.split("```json")[1].split("```")[0].strip()
                return json.loads(json_str)
            elif "```" in response_text:
                json_str = response_text.split("```")[1].split("```")[0].strip()
                return json.loads(json_str)
            else:
                raise
    
    def generate_with_template(
        self,
        template_name: str,
        variables: Dict[str, Any],
        return_json: bool = False
    ) -> Any:
        """
        Generates a completion using a named prompt template.
        
        Args:
            template_name: Name of the template in prompts.yaml
            variables: Variables to inject into template
            return_json: Whether to parse response as JSON
            
        Returns:
            Model response (string or dict)
        """
        if template_name not in self.prompts:
            raise ValueError(f"Template '{template_name}' not found")
        
        # Get template
        template = self.prompts[template_name]
        
        # Inject variables
        prompt = template.format(**variables)
        
        # Generate completion
        if return_json:
            return self.complete_json(prompt)
        else:
            return self.complete(prompt)
    
    def batch_complete(
        self,
        prompts: List[str],
        temperature: Optional[float] = None
    ) -> List[str]:
        """
        Processes multiple prompts (sequentially for now).
        
        Args:
            prompts: List of prompts
            temperature: Sampling temperature
            
        Returns:
            List of responses
        """
        results = []
        
        for prompt in prompts:
            result = self.complete(prompt, temperature=temperature)
            results.append(result)
        
        return results
    
    def analyze_with_context(
        self,
        system_message: str,
        user_message: str,
        temperature: Optional[float] = None
    ) -> str:
        """
        Generates completion with system context.
        
        Args:
            system_message: System context/instructions
            user_message: User query/task
            temperature: Sampling temperature
            
        Returns:
            Model response
        """
        temperature = temperature or self.temperature
        
        messages = [
            {"role": "system", "content": system_message},
            {"role": "user", "content": user_message}
        ]
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=self.max_tokens
            )
            
            self.total_tokens += response.usage.total_tokens
            self.total_requests += 1
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"LLM completion error: {e}")
            raise
    
    def get_usage_stats(self) -> Dict:
        """
        Gets usage statistics.
        
        Returns:
            Dictionary with usage metrics
        """
        return {
            "total_requests": self.total_requests,
            "total_tokens": self.total_tokens,
            "estimated_cost_usd": self.total_tokens * 0.00003  # Rough estimate
        }
