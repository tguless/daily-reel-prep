# Install MockSlicer MCP in Codex

MockSlicer turns a design into HTML that you can animate for a reel. Its Model Context Protocol (MCP) server runs online. Connect it once on the computer that prepares your reels. Briefs, campaign links and the dashboard work without it.

[Sign in to MockSlicer](https://mock.paperiq.ai/login) or [create an account](https://mock.paperiq.ai/register). Check that your own workspace is active. Then choose **one** setup method below. If this server is already connected, skip to [Check the connection](#check-the-connection).

## Desktop app

1. Open **Settings → MCP servers → Add server**.
2. Name it `mock-slicer`, select **Streamable HTTP**, and paste this server URL.

   ```text
   https://mock.paperiq.ai/mcp
   ```

3. Leave client ID, client secret, bearer token and custom headers blank. Save the server and select **Restart** if prompted.
4. Return to **MCP servers**, select **Authenticate** if needed and finish OAuth in your browser. Check the account and requested workspace access before choosing **Allow**.

## Terminal

With the [Codex CLI](https://developers.openai.com/codex/cli/) installed, run this in PowerShell or a terminal.

```sh
codex mcp add mock-slicer --url https://mock.paperiq.ai/mcp
```

Complete the browser sign-in if it opens. If you still need to authenticate, run the following command and approve access using your own MockSlicer account.

```sh
codex mcp login mock-slicer
```

Run `codex mcp list` to confirm that the server is enabled. Keep passwords, OAuth redirects and tokens out of chat, project files and Git.

## Check the connection

Start a new local Codex chat in this project. Type `/mcp` to check that the server is available. Then send this prompt.

```text
Use MockSlicer to call list_asset_library once with no arguments.
Report only whether it succeeded and the number of galleries.
Do not show names, links or IDs. Do not upload anything, create a job,
start a render or spend credits.
```

**Success** means the tool returned a result, even if you have zero galleries. This check reads your library. The connection also supports uploads and job creation, so review the assets and costs before starting production.

## If it does not connect

- **Missing tools** — Check that the server is enabled on the same computer and Codex profile that runs your morning task. Use the exact URL ending in `/mcp` with Streamable HTTP. If you chose a different server name, use it in every command.
- **Sign-in required or expired** — Select **Authenticate** or run `codex mcp login mock-slicer`. If the server asks for an explicit scope, use `codex mcp login mock-slicer --scopes slicer.jobs`. This scope permits changes even though the test only reads the library.
- **Wrong account** — Pause before sending artwork. Sign out of the connector in the app or run `codex mcp logout mock-slicer`. Switch to the intended account in your browser, sign in again through Codex and repeat the check.

Once the check passes, follow the [production checklist](WORKFLOW.md#4-make-the-reel-in-produce-mode). Submit one approved page at a time and inspect its animation before continuing.

See [MockSlicer's connector instructions](https://mock.paperiq.ai/connect) and [OpenAI's MCP guide](https://developers.openai.com/codex/mcp/) for more setup options.
