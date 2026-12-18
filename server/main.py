"""
LLX Agent — MCP server entry point.

Skills live in the skills/ folder, ONE FOLDER PER SKILL (like Claude's Skills):

    skills/<skill-name>/SKILL.md   natural-language instructions
    skills/<skill-name>/*.py       optional code the skill uses (runs on server)

To add a skill: make a new folder under skills/ with a SKILL.md (and optional
.py code). It is picked up automatically — no edits needed here.

Run locally:
    pip install -r ../requirements.txt
    # Set LLX_BEARER_TOKEN_HASHES as described in MAINTENANCE.md first.
    python main.py            # serves at http://127.0.0.1:8000/mcp
"""

import uvicorn

from app import mcp
from bearer_auth import BearerAuthentication, load_token_hashes
from skill_loader import load_skills


def create_app():
    token_hashes = load_token_hashes()
    load_skills(mcp)
    app = mcp.streamable_http_app()
    app.add_middleware(BearerAuthentication, token_hashes=token_hashes)
    return app


if __name__ == "__main__":
    uvicorn.run(
        create_app(), host=mcp.settings.host, port=mcp.settings.port,
        log_level=mcp.settings.log_level.lower(),
    )
