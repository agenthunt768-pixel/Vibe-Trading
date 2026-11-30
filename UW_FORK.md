# Unusual Whales fork of Vibe-Trading

This fork of [HKUDS/Vibe-Trading](https://github.com/HKUDS/Vibe-Trading) adds
[Unusual Whales](https://unusualwhales.com/public-api/mcp) (UW) as the market
data source for US stocks, ETFs and options.

## Branches

| Branch | Purpose |
| --- | --- |
| `main` | Clean mirror of upstream `main`. Never commit here. |
| `uw-integration` | Our changes, on top of `main`. Run and develop from here. |

## What we change

Keep the diff small so upstream merges stay clean:

1. **Agent tools (no code):** the official UW MCP is added to
   `~/.vibe-trading/agent.json` under `mcp_servers` (in Docker, the `vibe-home`
   volume). Hosted URL `https://api.unusualwhales.com/api/mcp`, header
   `Authorization: Bearer <UW_API_KEY>`.
2. **Backtest data:** one new file, `agent/backtest/loaders/unusualwhales_loader.py`,
   plus its registration lines in `agent/backtest/loaders/registry.py`.
3. **Source order:** set in `agent/.env`, not in code:
   `MARKET_DATA_ORDER_US_EQUITY=unusualwhales,yahoo,...`

Secrets live only in `agent/.env` (`UW_API_KEY`). Never commit `.env` files.
`.gitignore` ignores every `.env*` file (except `.env.example`), and
`.githooks/pre-commit` refuses to commit one even with `git add -f`. Enable the
hook once per clone:

```bash
git config core.hooksPath .githooks
```

## Sync with upstream

```bash
git fetch upstream
git checkout main && git merge --ff-only upstream/main && git push origin main
git checkout uw-integration && git merge main && git push origin uw-integration
```

Or press **Sync fork** on GitHub for `main`, then merge `main` into
`uw-integration`.
