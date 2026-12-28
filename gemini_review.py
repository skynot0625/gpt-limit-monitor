"""Opt-in text review. No implicit project context or auto-approved tools."""
import json
import os
import subprocess
import sys
from pathlib import Path
from antigravity_monitor import cli

ROLES = {
    "spec": "가설, 비교 기준, 평가 지표, 반례, 중단 조건, 확인할 사실을 짧은 구현 명세로 정리하세요.",
    "prompt": "요청의 의미를 유지하고 가정과 검증 조건을 분리해 명확한 프롬프트로 개선하세요.",
    "review": "제안에서 오류 가능성, 누락된 가정과 반례를 찾고 검증 방법을 제시하세요.",
    "test": "Reply exactly GEMINI_OK. Do not use tools.",
}


def main():
    role = sys.argv[1] if len(sys.argv) == 2 else ""
    if role not in ROLES:
        raise SystemExit("Choose spec, prompt, review or test. Supply approved plain text via stdin.")
    body = "" if role == "test" else sys.stdin.buffer.read(12001).decode("utf-8-sig").strip()
    if role != "test" and (not body or len(body.encode()) > 12000):
        raise SystemExit("Supply 1-12000 bytes of approved text.")
    if any(os.getenv(k) for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY","GOOGLE_GENAI_USE_VERTEXAI")):
        raise SystemExit("API billing environment detected. Stopped.")
    cwd = Path(os.environ["LOCALAPPDATA"]) / "Codex-Gemini" / "empty"
    cwd.mkdir(parents=True, exist_ok=True)
    if any(cwd.iterdir()):
        raise SystemExit("Review folder is not empty.")
    denied = [action+"(*)" for action in ("read_file","write_file","command","read_url","execute_url","mcp")]
    cfg = {"toolPermission":"strict", "permissions":{"deny":denied}}
    cmd = [cli(), "--model", "gemini-helium-medium", "--mode", "plan", "--settings", json.dumps(cfg),
           "--disable-slash-commands", "--print-timeout", "3m", "--output-format", "json",
           "-p", ROLES[role] + "\n입력된 글만 검토하세요. 도구 사용과 실제 실행은 금지합니다.\n" + body]
    p = subprocess.run(cmd, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True, timeout=210,
                       creationflags=subprocess.CREATE_NO_WINDOW)
    if p.returncode:
        raise SystemExit(f"agy failed ({p.returncode}). Check agy login --status and agy models.")
    result = json.loads(p.stdout)
    if not result.get("response"):
        raise SystemExit("No response.")
    sys.stdout.buffer.write((result["response"] + "\n").encode("utf-8"))


if __name__ == "__main__":
    main()
