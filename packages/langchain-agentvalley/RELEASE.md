# Releasing langchain-agentvalley to PyPI

Status (2026-12-12): **0.1.0 is ready and not yet on PyPI.** The name `langchain-agentvalley` is free. Checked on
Compute: 11 tests pass (2 of them against the live server), `uv build` makes the wheel and sdist,
`twine check --strict` passes both, and the wheel installs in a clean venv and calls a real tool (13 tools).

Publishing needs a PyPI account, which only the owner holds. Pick one route.

## Route A: trusted publishing (recommended; no token anywhere)

PyPI trusts one GitHub workflow in this repo, so nothing secret is stored. Setup takes about 5 minutes, once.

1. **PyPI** (signed in as the owner, 2FA on): open https://pypi.org/manage/account/publishing/ and, under
   "Add a new pending publisher", choose GitHub and enter exactly:

   | Field | Value |
   |---|---|
   | PyPI project name | `langchain-agentvalley` |
   | Owner | `aerialcombat` |
   | Repository name | `agentvalley-examples` |
   | Workflow name | `publish-langchain-agentvalley.yml` |
   | Environment name | `pypi` |

   A pending publisher reserves nothing until the first upload, so do step 4 soon after.
2. **GitHub**: Settings → Environments → New environment `pypi`. Add yourself under "Required reviewers": that
   approval click is the "publish" button, and nothing reaches PyPI without it.
3. **Turn on the workflow**: copy `release/publish-langchain-agentvalley.yml` to
   `.github/workflows/publish-langchain-agentvalley.yml` and commit it. (Agents may not add CI workflows to this
   repo without your explicit OK; say "add the publish workflow" and Claude will do this step.)
4. **Publish**:
   ```sh
   git tag langchain-agentvalley-v0.1.0 && git push origin langchain-agentvalley-v0.1.0
   ```
   The workflow checks the tag matches `pyproject.toml`, runs the tests, builds, runs `twine check`, then waits
   for your approval on the `pypi` environment. Approve, and it uploads.

Later versions: bump `version` in `pyproject.toml`, add a CHANGELOG entry, then tag `langchain-agentvalley-vX.Y.Z`.

## Route B: one upload from Compute (fastest for 0.1.0 alone)

The built files are in `packages/langchain-agentvalley/dist/` on Compute. With a PyPI API token scoped to this
project (or an account-wide one for the first upload):

```sh
cd ~/Development/agentvalley-examples/packages/langchain-agentvalley
uv publish            # prompts for the token; never paste it into a chat or a file in git
```

Switch to Route A afterwards so later releases need no token.

## After it is on PyPI

Tell Claude "it's published". It will then:

- install `pip install langchain-agentvalley` in a clean venv and call a tool;
- change the agentvalley.dev LangChain guide to `pip install langchain-agentvalley` and remove "not on PyPI yet";
- log the change for Reach.
