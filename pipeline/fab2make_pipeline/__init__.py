"""Fab2Make paper-ingestion pipeline.

Turns a paper (DOI and/or PDF, optional HTML page for figures) into a complete
record under data/papers/<paper_id>/. It writes files only; the database is
updated separately by `python backend/manage.py sync_papers`.
"""

PIPELINE_VERSION = "2.0"
