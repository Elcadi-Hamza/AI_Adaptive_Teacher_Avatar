
from pathlib import Path

import ollama

from app.config.settings import settings
from app.core.schemas import SupervisorDecision


class SupervisorError(RuntimeError):
    """Raised when the Supervisor cannot produce a safe decision."""


class SupervisorAgent:

    def __init__(self):
        self.model = settings.ollama_model

        self.prompt = Path(
            "app/prompts/supervisor.txt"
        ).read_text(encoding="utf-8")

        self.allowed_agents = {
            "conversation": {"conversation"},
            "explain": {"knowledge", "teacher"},
            "search_knowledge": {"knowledge"},
            "generate_exercise": {"teacher"},
            "clarify": {"knowledge", "teacher"},
            "evaluate_answer": set()
        }

        self.agent_aliases = {
            "knowledge_agent": "knowledge",
            "teacher_agent": "teacher",
            "explain_agent": "teacher"
        }

    def decide(
        self,
        question: str,
        context: str = ""
    ) -> SupervisorDecision:

        # prompt = self.prompt.format(
        #     question=question,
        #     context=context
        # )

        prompt = self.prompt.replace(
            "{question}", question
        ).replace(
            "{context}", context
        )

        try:
            response = ollama.chat(
                model=self.model,
                messages=[
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                format=SupervisorDecision.model_json_schema(),
                options={"temperature": 0}
            )
        except Exception as exc:
            raise SupervisorError("Supervisor LLM call failed") from exc

        try:
            decision = SupervisorDecision.model_validate_json(
                response.message.content
            )
        except Exception as exc:
            raise SupervisorError(
                "Supervisor returned an invalid decision"
            ) from exc

        # Normaliser les noms d'agents connus.
        normalized_agents = [
            self.agent_aliases.get(agent, agent)
            for agent in decision.required_agents
        ]

        decision.required_agents = list(
            dict.fromkeys(normalized_agents)
        )

        # Vérifier les agents autorisés pour cette intention.
        allowed = self.allowed_agents[decision.intent]
        selected = set(decision.required_agents)

        if not selected.issubset(allowed):
            raise SupervisorError(
                f"Unauthorized agent selection: "
                f"intent={decision.intent}, "
                f"required_agents={decision.required_agents}, "
                f"allowed={allowed}"
            )

        return decision
