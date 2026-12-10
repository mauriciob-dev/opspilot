from contract import LLMClientContract
from pydantic import JsonValue

from opspilot_agent.llm.errors import LLMThrottledError
from opspilot_agent.llm.fake import ScriptedLLMClient, text_reply, tool_call
from opspilot_agent.llm.port import LLMClient


class TestScriptedLLMClientContract(LLMClientContract):
    def client_replying_text(self, text: str) -> LLMClient:
        return ScriptedLLMClient([text_reply(text)])

    def client_calling_tool(self, name: str, tool_input: dict[str, JsonValue]) -> LLMClient:
        return ScriptedLLMClient([tool_call(name, tool_input)])

    def client_throttled(self) -> LLMClient:
        return ScriptedLLMClient([LLMThrottledError("rate exceeded")])
