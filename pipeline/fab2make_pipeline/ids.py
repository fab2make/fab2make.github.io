"""DOI normalisation and stable paper IDs."""

import re

ACM_PREFIX = "10.1145/"


def normalize_doi(value: str) -> str:
    """Accept '10.1145/x', 'doi:10.1145/x', 'https://doi.org/10.1145/x',
    'https://dl.acm.org/doi/10.1145/x', 'https://dl.acm.org/doi/pdf/10.1145/x'."""
    value = value.strip()
    m = re.search(r"(10\.\d{4,9}/[^\s?#]+)", value)
    if not m:
        raise ValueError(f"Could not find a DOI in {value!r}")
    doi = m.group(1).rstrip(".")
    doi = re.sub(r"\.pdf$", "", doi)
    return doi.lower()


def paper_id_from_doi(doi: str) -> str:
    """Stable folder name / DB primary key.

    ACM papers keep the IDs used since the first dataset (DOI suffix,
    e.g. '3544548.3580692'); other publishers get the full DOI with
    unsafe characters replaced.
    """
    doi = normalize_doi(doi)
    if doi.startswith(ACM_PREFIX):
        return doi[len(ACM_PREFIX):]
    return re.sub(r"[^a-z0-9._-]+", "_", doi)
