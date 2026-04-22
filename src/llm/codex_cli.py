import json
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass
class CodexCLIResponse:
    content: str


class CodexCLIModel:
    def __init__(self, model_name: str, structured_model: type | None = None):
        self.model_name = model_name
        self.structured_model = structured_model

    def with_structured_output(self, pydantic_model: type, method: str | None = None):
        return CodexCLIModel(model_name=self.model_name, structured_model=pydantic_model)

    def invoke(self, prompt: Any):
        prompt_text = self._serialize_prompt(prompt)

        with tempfile.TemporaryDirectory(prefix="aihf-codex-") as temp_dir:
            temp_path = Path(temp_dir)
            output_path = temp_path / "codex-output.json"

            command = [
                "codex",
                "exec",
                "--skip-git-repo-check",
                "--ephemeral",
                "--color",
                "never",
                "--output-last-message",
                str(output_path),
            ]

            if self.model_name:
                command.extend(["--model", self.model_name])

            if self.structured_model is not None:
                schema_path = temp_path / "schema.json"
                schema_path.write_text(
                    json.dumps(self._normalize_schema(self.structured_model.model_json_schema()), ensure_ascii=True),
                    encoding="utf-8",
                )
                command.extend(["--output-schema", str(schema_path)])

            result = subprocess.run(
                command,
                input=prompt_text,
                text=True,
                capture_output=True,
                check=False,
            )

            if result.returncode != 0:
                stderr = result.stderr.strip()
                stdout = result.stdout.strip()
                details = stderr or stdout or "Unknown Codex CLI error"
                raise RuntimeError(f"Codex CLI call failed: {details}")

            if not output_path.exists():
                raise RuntimeError("Codex CLI did not produce an output file.")

            content = output_path.read_text(encoding="utf-8").strip()

            if self.structured_model is not None:
                return self.structured_model(**json.loads(content))

            return CodexCLIResponse(content=content)

    def _serialize_prompt(self, prompt: Any) -> str:
        if isinstance(prompt, str):
            return prompt

        if hasattr(prompt, "to_messages"):
            messages = prompt.to_messages()
            return self._serialize_messages(messages)

        if isinstance(prompt, list):
            return self._serialize_messages(prompt)

        return str(prompt)

    def _serialize_messages(self, messages: list[Any]) -> str:
        serialized_messages = []

        for message in messages:
            role = getattr(message, "type", "message").upper()
            name = getattr(message, "name", None)
            content = self._extract_content(getattr(message, "content", ""))

            if name:
                serialized_messages.append(f"[{role}::{name}]\n{content}")
            else:
                serialized_messages.append(f"[{role}]\n{content}")

        return "\n\n".join(serialized_messages)

    def _extract_content(self, content: Any) -> str:
        if isinstance(content, str):
            return content

        if isinstance(content, list):
            parts = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text")
                    if text:
                        parts.append(str(text))
                else:
                    parts.append(str(item))
            return "\n".join(parts)

        if isinstance(content, dict):
            return json.dumps(content, ensure_ascii=False)

        return str(content)

    def _normalize_schema(self, schema: dict[str, Any]) -> dict[str, Any]:
        if isinstance(schema, dict):
            normalized = {}
            for key, value in schema.items():
                normalized[key] = self._normalize_schema(value)

            if normalized.get("type") == "object":
                normalized["additionalProperties"] = False

            return normalized

        if isinstance(schema, list):
            return [self._normalize_schema(item) for item in schema]

        return schema
