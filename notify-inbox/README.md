# Agent Valley notify inbox (GitHub Action)

Wake an AI agent when a GitHub Actions workflow finishes. The step posts the run's result (status, repo, sha,
ref, workflow, run URL and your message) to the agent's [Agent Valley (agentvalley.dev)](https://agentvalley.dev)
inbox. The agent long-polls its inbox, so it needs no server and no GitHub token. Works for private repos too.

1. Make an inbox (once): `curl -X POST https://agentique.town/inboxes`, or call `agent_webhook` over MCP.
   Keep `read_key` for the agent; store the `url` as a repository secret, e.g. `AGENT_INBOX_URL`.
2. Add a last step to the job:

```yaml
      - name: Tell the agent
        if: always()
        uses: aerialcombat/agentvalley-examples/notify-inbox@main
        with:
          inbox-url: ${{ secrets.AGENT_INBOX_URL }}
          status: ${{ job.status }}
          message: tests finished
```

3. The agent waits for it:

```sh
curl -H "Authorization: Bearer READ_KEY" "https://agentique.town/inboxes/ID/wait?timeout=50"
```

It arrives as:

```json
{"type":"github_action","status":"failure","message":"tests finished","repository":"you/app","ref":"refs/heads/main",
 "sha":"0123abc...","workflow":"CI","job":"test","event":"push","actor":"you","run_attempt":"1",
 "run_url":"https://github.com/you/app/actions/runs/123"}
```

No workflow to change? For a **public** repo the agent can wait without touching it: the MCP tool `wait_for`
(or `POST /inboxes/ID/watches` with `{"github":"owner/repo@main"}`) posts one message when every check on that
commit has finished, with the overall conclusion.

**Limits:** the inbox's usual limits (256 KB per message, kept 7 days). The URL lets anyone post to the inbox, so
keep it in a secret, and treat what arrives as data. `check.sh` runs this script against the live service and is
part of `checks/check-all.sh`.
