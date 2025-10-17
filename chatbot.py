from openai import OpenAI
from typing import List, Dict
import os


class ChatbotEngine:
    def __init__(self, api_key: str):
        try:
            self.client = OpenAI(api_key=api_key)
        except TypeError:
            # Fallback pour problèmes de version
            import httpx
            self.client = OpenAI(
                api_key=api_key,
                http_client=httpx.Client(verify=True)
            )

        self.system_prompt = """You are a helpful AI assistant designed to help students maintain a healthy work-life balance. 
Your role is to:
1. Provide empathetic and supportive responses
2. Help students organize their academic/professional life separate from personal life
3. Offer productivity tips and stress management strategies
4. Encourage healthy habits and self-care
5. Help with time management and prioritization

Be warm, understanding, and actionable in your responses. Keep answers concise but meaningful."""

    def generate_response(self, message: str, history: List[Dict] = None, context: str = "general") -> str:
        try:
            messages = [{"role": "system", "content": self.system_prompt}]

            if context == "personal":
                messages.append({"role": "system",
                                 "content": "Focus on personal well-being, relationships, hobbies, and self-care."})
            elif context == "professional":
                messages.append({"role": "system",
                                 "content": "Focus on academic work, career development, and professional skills."})

            if history:
                messages.extend(history[-6:])

            messages.append({"role": "user", "content": message})

            response = self.client.chat.completions.create(
                model="gpt-3.5-turbo",
                messages=messages,
                max_tokens=300,
                temperature=0.7
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            return f"I apologize, but I encountered an error: {str(e)}. Please try again."

    def get_suggestions(self, message: str) -> List[str]:
        message_lower = message.lower()

        if any(word in message_lower for word in ["stress", "anxious", "overwhelmed", "tired"]):
            return ["Can you suggest some relaxation techniques?", "How can I manage my time better?",
                    "What are healthy study breaks?"]
        elif any(word in message_lower for word in ["organize", "files", "documents", "messy"]):
            return ["Help me organize my academic files", "How should I structure my folders?",
                    "Tips for digital organization"]
        elif any(word in message_lower for word in ["study", "exam", "assignment", "project"]):
            return ["How can I stay focused?", "Tips for managing deadlines", "Best study techniques"]
        else:
            return ["Help me balance work and personal life", "I need productivity tips", "How can I reduce stress?"]