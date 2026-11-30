"""
Split a paper record into text chunks for embedding.

Same four chunk types as the original Pinecone index
(archive: Embedding/generate_embedding.ipynb):
  summary, application, reusable_technique, inspirational_takeaway
"""

from dataclasses import dataclass


@dataclass
class Chunk:
    chunk_type: str
    position: int
    content: str


def build_chunks(record: dict) -> list[Chunk]:
    chunks: list[Chunk] = []
    title = record.get("title") or "N/A"
    description = record.get("Description") or {}
    details = description.get("version3_details") or {}
    fab_summary = details.get("fab_summary") or {}

    tags = ", ".join((record.get("Domain_Tags") or []) + (record.get("Fabrication_Method_Tags") or []))
    steps = "\n".join(f"  - {s}" for s in fab_summary.get("steps") or [])
    summary_text = (
        f"Title: {title}\n"
        f"Abstract: {record.get('abstract') or 'N/A'}\n"
        f"One-sentence Summary: {description.get('version2_pitch') or 'N/A'}\n"
        f"Problem or Opportunity: {details.get('problem_opportunity') or 'N/A'}\n\n"
        f"Fabrication Summary: {fab_summary.get('what') or 'N/A'}\n"
        f"Fabrication Steps:\n{steps}\n"
        f"Keywords: {tags}\n"
    )
    chunks.append(Chunk("summary", 0, summary_text))

    for app in details.get("application_space") or []:
        chunks.append(
            Chunk(
                "application",
                len(chunks),
                f"Application Domain: {app.get('tag') or 'N/A'}\nDescription: {app.get('description') or 'N/A'}",
            )
        )

    for tech in record.get("Reusable_Techniques") or []:
        chunks.append(
            Chunk(
                "reusable_technique",
                len(chunks),
                f"Goal: {tech.get('goal') or 'N/A'}\nMethod: {tech.get('technique') or 'N/A'}",
            )
        )

    for takeaway in record.get("Inspirational_Takeaways") or []:
        chunks.append(Chunk("inspirational_takeaway", len(chunks), f"Inspirational Takeaway: {takeaway}"))

    return chunks
