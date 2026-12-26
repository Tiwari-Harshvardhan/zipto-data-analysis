from dataclasses import dataclass


@dataclass
class ConversationTurn:
    question: str
    answer: str
    result_summary: str = ""


class ConversationHistory:
    def __init__(self, max_turns: int = 8):
        self.max_turns = max_turns
        self.turns: list[ConversationTurn] = []

    def add(self, question: str, answer: str, result_summary: str = "") -> None:
        self.turns.append(ConversationTurn(question, answer, result_summary))
        if len(self.turns) > self.max_turns:
            self.turns = self.turns[-self.max_turns:]

    def clear(self) -> None:
        self.turns.clear()

    def as_context(self) -> str:
        if not self.turns:
            return "No previous conversation turns."
        lines = []
        for index, turn in enumerate(self.turns[-6:], start=1):
            lines.append(
                f"Turn {index}: User: {turn.question}\n"
                f"Assistant: {turn.answer[:700]}"
                + (f"\nAnalysis context: {turn.result_summary[:1800]}" if turn.result_summary else "")
            )
        return "\n\n".join(lines)
