# LLX Agent Employee Quick Start

Use LLX Agent in Codex to find study information, draft cost estimates, and get help with trial design and CRF annotations. Set up Codex once on your computer to connect to the LLX cloud service.

1. **Open Codex.** Install or update the ChatGPT desktop app, sign in, and select **Codex**. [Download the desktop app](https://chatgpt.com/download/)
2. **Open your settings folder.** On Windows, paste `%USERPROFILE%\.codex` into the File Explorer address bar. On macOS or Linux, open `~/.codex`. Create the folder if it’s missing.
3. **Add two files.**
   - **`config.toml`** — Download the template, rename it to `config.toml`, and put it in the settings folder. If you already have a `config.toml`, add only the `[mcp_servers.llx-skills]` section from the template. If that section already exists, update it in place. [Open the settings template](codex-config.toml)
   - **`AGENTS.md`** — Save the company rules in the same folder. If you already have an `AGENTS.md`, add the LLX rules to your existing file. [Open the company rules](AGENTS.md)
4. **Set your access token.** Get your personal token from the LLX maintainer. Save it as a user environment variable named `LLX_AGENT_TOKEN` and make sure it is available to the desktop app when it starts. On Windows, use **Edit environment variables for your account** in the Start menu. [Access token help](MAINTENANCE.md#temporary-bearer-tokens)
5. **Test the connection.** Quit and reopen the desktop app. In a new Codex chat, enter the following:

   > Use the `db_list_collections` tool from `llx-skills` and show me the names it returns. If the tool can’t run, tell me what went wrong.

   The connection is working when the tool runs successfully and returns a list.

For maintainers, see the [deployment and maintenance guide](MAINTENANCE.md).
