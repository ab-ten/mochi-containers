"""Weighted random article paths from a trusted kiwix-serve instance."""

import json
import random
import re
from urllib.parse import unquote, urlsplit

import httpx

MAX_COUNT = 100
MAX_WEIGHT = 1_000_000_000


def parse_weights(raw: str) -> dict[str, int]:
  """Parse configured content names and relative integer weights.

  Zero disables random selection. At least one weight must be positive.
  Invalid configuration raises ValueError before the server starts.
  """
  def unique_pairs(pairs):
    result = {}
    for name, weight in pairs:
      if name in result:
        raise ValueError(f"Duplicate content: {name}")
      result[name] = weight
    return result

  weights = json.loads(raw, object_pairs_hook=unique_pairs)
  if not isinstance(weights, dict) or not weights:
    raise ValueError("KIWIX_CONTENT_WEIGHTS must be a non-empty JSON object")
  for name, weight in weights.items():
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
      raise ValueError(f"Invalid content name: {name!r}")
    if type(weight) is not int or not 0 <= weight <= MAX_WEIGHT:
      raise ValueError(f"Invalid weight for {name}: expected 0..{MAX_WEIGHT}")
  if not any(weights.values()):
    raise ValueError("At least one content weight must be positive")
  return weights


def select_contents(weights: dict[str, int], count: int,
                    content: str | None = None) -> list[str]:
  """Select one configured archive per result, with replacement.

  An explicit content bypasses weighting, including a zero weight.
  Unknown content or a count outside 1..MAX_COUNT raises ValueError.
  """
  if type(count) is not int or not 1 <= count <= MAX_COUNT:
    raise ValueError(f"count must be an integer between 1 and {MAX_COUNT}")
  if content is not None:
    if content not in weights:
      raise ValueError(f"Unknown content: {content}")
    return [content] * count
  return random.choices(list(weights), weights=list(weights.values()), k=count)


def decode_location(location: str) -> dict[str, str]:
  """Decode a Kiwix /content/<book>/<entry> redirect without following it.

  Preserve the complete entry path, including literal plus signs and slashes.
  The display title is only a path-derived approximation, not ZIM metadata.
  """
  path = urlsplit(location).path
  parts = path.split("/", 3)
  if len(parts) != 4 or parts[:2] != ["", "content"] or not all(parts[2:]):
    raise ValueError("Unexpected Kiwix Location path; expected /content/<book>/<entry>")
  content = unquote(parts[2], errors="strict")
  entry_path = unquote(parts[3], errors="strict")
  return {
    "content": content,
    "entry_path": entry_path,
    "title": entry_path.replace("_", " "),
  }


async def fetch_article(client: httpx.AsyncClient, content: str) -> dict[str, str]:
  """Request one random entry from Kiwix without downloading its article.

  HTTP failures, missing Location and unsupported redirect formats raise errors.
  """
  async with client.stream("GET", "/random", params={"content": content},
                           follow_redirects=False) as response:
    if response.status_code not in (301, 302, 303, 307, 308):
      raise ValueError(f"Kiwix returned HTTP {response.status_code} for {content}")
    location = response.headers.get("Location")
    if not location:
      raise ValueError(f"Kiwix returned no Location for {content}")
    return decode_location(location)
