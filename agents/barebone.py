"""Barebone: the model alone, with nothing but its role."""

from clio import Agent, Conversation


class BareboneAgent(Agent):
    """No plugins: no tools, no context additions, and the role as the whole system prompt.

    It answers like a chat model, in one model call. For questions that need no tools, for
    experiments on the model's own behavior, and for small local models, where a stock
    agent's instructions and tool schemas (13-31k tokens) would not fit the context.

    A subclass with ``role = ""`` sends no system message at all, so the model's input is
    exactly the conversation, as attributing an answer's attention over the prompt needs
    (SPOTTER-AI).
    """

    id = "barebone"
    version = "1.1.0"
    name = "Barebone"
    role = "a language model that answers from the conversation alone, without tools"
    description = (
        "The model with only its role as the system prompt: no tools and no context "
        "injections. For plain questions, experiments on the model's own behavior, and "
        "small local models."
    )
    without = ["core", "memory", "guide", "builder"]
    # No science layer: a script that runs this agent starts its session in this mode.
    conversation = Conversation.coding
