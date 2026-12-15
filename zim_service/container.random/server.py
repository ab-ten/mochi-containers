"""Stateless Streamable HTTP MCP adapter for Kiwix random articles."""

import asyncio
import os
from typing import Annotated
from urllib.parse import urlsplit

import httpx
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field

from random_articles import MAX_COUNT, fetch_article, parse_weights, select_contents


def main() -> None:
  """Validate environment configuration and serve two read-only MCP tools."""
  base_url = os.environ["KIWIX_BASE_URL"].rstrip("/")
  parsed = urlsplit(base_url)
  if (parsed.scheme not in ("http", "https") or not parsed.hostname
      or parsed.username or parsed.password or parsed.path
      or parsed.query or parsed.fragment):
    raise ValueError("KIWIX_BASE_URL must be an HTTP(S) origin without a path")
  weights = parse_weights(os.environ["KIWIX_CONTENT_WEIGHTS"])
  public_host = os.environ["RANDOM_MCP_HOSTNAME"]
  if not public_host or any(c in public_host for c in "/:* \t\r\n"):
    raise ValueError("RANDOM_MCP_HOSTNAME must be a hostname")

  mcp = FastMCP(
    "kiwix-random",
    instructions="Sample random article paths from configured local ZIM archives. "
                 "Titles are derived from paths, not article metadata.",
    host="0.0.0.0",
    port=8000,
    stateless_http=True,
    json_response=True,
    transport_security=TransportSecuritySettings(
      enable_dns_rebinding_protection=True,
      allowed_hosts=[public_host, f"{public_host}:443", "localhost", "localhost:*",
                     "127.0.0.1", "127.0.0.1:*"],
      allowed_origins=[f"https://{public_host}"],
    ),
  )

  @mcp.tool()
  def list_contents() -> dict[str, int]:
    """List configured Kiwix content names and relative sampling weights.

    A zero weight excludes a content from mixed sampling, but explicit selection
    remains possible. The list represents configuration, not live archive status.
    """
    return dict(weights)

  @mcp.tool()
  async def random_article(
    count: Annotated[int, Field(strict=True, ge=1, le=MAX_COUNT)] = 1,
    content: str | None = None,
  ) -> list[dict[str, str]]:
    """Return random article paths and display names, without article bodies.

    Choose a configured archive independently for each result using its weight,
    or select a specific content. Repeated results are allowed. A failed request
    fails the entire call; no replacement archive is sampled silently.
    """
    selected = select_contents(weights, count, content)
    async with asyncio.timeout(30):
      async with httpx.AsyncClient(base_url=base_url, timeout=5.0,
                                   follow_redirects=False, trust_env=False) as client:
        return [await fetch_article(client, name) for name in selected]

  mcp.run(transport="streamable-http")


if __name__ == "__main__":
  main()
