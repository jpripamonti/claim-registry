"""Find models on the vendors' model pages that vocab/model-pages.yaml does not list yet."""
import re

from . import quotes


def check_pages(pages, fetcher=None):
    """Yield (url, new model ids, error or None) for each page entry {url, pattern, seen}.

    A page where the pattern finds nothing is an error: its layout changed."""
    fetcher = fetcher or quotes.fetch
    for page in pages:
        try:
            found = set(re.findall(page["pattern"], fetcher(page["url"])))
        except Exception as e:      # network errors are reported, not fatal
            yield page["url"], [], str(e)
            continue
        if not found:
            yield page["url"], [], "no model names found; the page or its address changed"
            continue
        yield page["url"], sorted(found - set(page["seen"])), None
