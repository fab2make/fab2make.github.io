"""
LLM features. Ported from the original prototype with these changes:
  - No S3: paper full text comes from Paper.fulltext (synced from git).
  - No Pinecone: retrieval uses pgvector (papers.ai.vector_search_paper_ids).
  - No OpenAI Files API: Brainstorm sends the distilled summaries inline.
  - Model IDs come from settings (OPENAI_MODEL_*), not hard-coded snapshots.
"""

import json
import logging
import re

from django.conf import settings
from django.db.models import Max
from django.http import JsonResponse, StreamingHttpResponse
from django.utils.html import escape
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from aiquota.limits import AILimitReached, guard_ai_request
from papers.ai import complete, load_prompt, stream_text, vector_search_paper_ids
from papers.models import Paper

logger = logging.getLogger(__name__)

# Long papers are truncated to keep requests within a sane token budget.
MAX_FULLTEXT_CHARS = 200_000


def _paper_or_404(paper_id):
    try:
        return Paper.objects.get(pk=paper_id), None
    except Paper.DoesNotExist:
        return None, Response({"error": "Paper not found."}, status=404)


def _fulltext(paper: Paper) -> str:
    return paper.fulltext[:MAX_FULLTEXT_CHARS]


# --- Paper-detail chat ------------------------------------------------------------


class ChatView(APIView):
    """Multi-turn Q&A about one paper, streamed as plain text."""

    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        paper_id = request.data.get("paper_id")
        messages = request.data.get("messages", [])
        if not paper_id or not messages:
            return Response({"error": "paper_id and messages are required."}, status=400)

        paper, error = _paper_or_404(paper_id)
        if error:
            return error
        if not paper.fulltext:
            return Response({"error": "Full text is not available for this paper."}, status=404)

        instructions = load_prompt("chatbot_prompt.txt")
        api_input = []
        for i, message in enumerate(messages):
            role, content = message.get("role"), message.get("content", "")
            if role == "user":
                text = content
                if i == 0:  # first turn carries the paper and the instructions
                    text = (
                        f"<paper title=\"{paper.title}\">\n{_fulltext(paper)}\n</paper>\n\n"
                        f"{instructions}\n\nUser Question: {content}"
                    )
                api_input.append({"role": "user", "content": [{"type": "input_text", "text": text}]})
            elif role == "assistant":
                api_input.append({"role": "assistant", "content": [{"type": "output_text", "text": content}]})

        guard_ai_request(request)
        try:
            deltas = stream_text(api_input, settings.OPENAI_MODEL_CHAT)
        except AILimitReached:
            raise
        except Exception as e:
            logger.exception("OpenAI chat call failed")
            return Response({"error": f"AI model API call failed: {e}"}, status=500)

        return StreamingHttpResponse(deltas, content_type="text/plain; charset=utf-8")


# --- AI Summary ("blog") -------------------------------------------------------------


class GenerateBlogView(APIView):
    """Build a prompt from the user's preset, get structured JSON, render HTML."""

    permission_classes = [IsAuthenticated]

    DEFAULT_TEMPLATE = [
        {"id": "problem_opportunity", "level": 1},
        {"id": "application", "level": 1},
        {"id": "method", "level": 1},
    ]
    DETAIL_LEVELS = {0: "Concise", 1: "Standard", 2: "Detailed"}
    ALLOWED_SECTIONS = {
        "problem_opportunity", "application", "method", "evaluation", "related_work", "future_work",
    }

    @staticmethod
    def _figure_lookup(paper: Paper) -> dict:
        summaries = paper.resolved_raw_metadata.get("Figure_Summaries") or []
        return {f.get("figure"): f for f in summaries if f.get("url")}

    @staticmethod
    def _figure_html(fig, alt):
        caption = escape(fig.get("summary") or fig.get("figure") or "")
        return (
            f'<figure class="my-4"><img src="{escape(fig["url"])}" alt="{escape(alt)}" '
            f'class="rounded-lg shadow-lg max-w-full mx-auto" />'
            f'<figcaption class="text-center text-sm text-gray-500 mt-2">{caption}</figcaption></figure>'
        )

    def _figures(self, names, figures, rendered, alt):
        html = ""
        for name in names or []:
            fig = figures.get(name)
            if fig and name not in rendered:
                html += self._figure_html(fig, alt or name)
                rendered.add(name)
        return html

    def _render_section(self, section, figures, rendered):
        heading = section.get("heading", "Untitled Section")
        content = section.get("content")
        sources = section.get("section", [])
        if not content:
            return ""

        parts = [
            '<section class="blog-section py-4 border-t border-gray-200">',
            f'<h2 class="text-2xl font-bold mb-4 text-gray-800">{escape(heading)}</h2>',
        ]

        if heading == "Method" and isinstance(content, dict):
            parts.append(self._figures(content.get("figure"), figures, rendered, heading))
            for key, title, tag in (
                ("BOM", "Bill of Materials", "ul"),
                ("main_steps", "Main Fabrication Steps", "ol"),
                ("build_hardware_steps", "Custom Hardware Build Steps", "ol"),
            ):
                if content.get(key):
                    items = "".join(f"<li>{escape(x)}</li>" for x in content[key])
                    cls = "list-disc" if tag == "ul" else "list-decimal"
                    parts.append(
                        f'<div class="mt-4"><h4 class="font-semibold text-lg mt-2">{title}</h4>'
                        f'<{tag} class="{cls} list-inside mt-1 space-y-1 text-gray-600">{items}</{tag}></div>'
                    )

        elif heading == "Application" and isinstance(content, list):
            for app in content:
                img = self._figures(app.get("figure"), figures, rendered, app.get("title"))
                parts.append(
                    f'<div class="application-item mb-6">{img}'
                    f'<h3 class="text-xl font-semibold mt-2 text-gray-700">{escape(app.get("title", ""))}</h3>'
                    f'<p class="text-gray-600 mt-1">{escape(app.get("description", ""))}</p></div>'
                )

        elif isinstance(content, list):
            items = []
            for item in content:
                if isinstance(item, dict):
                    inner = self._figures(item.get("figure"), figures, rendered, item.get("eval_what"))
                    label = escape(item.get("eval_what") or item.get("project_name", ""))
                    body = escape(item.get("result") or item.get("description", ""))
                    inner += f'<p class="text-gray-600"><strong>{label}:</strong> {body}</p>'
                    doi = str(item.get("doi") or "")
                    link = None
                    if doi.startswith("https://doi.org/"):
                        link = doi
                    elif doi.startswith("10."):
                        link = f"https://doi.org/{doi}"
                    if link:
                        inner += (
                            f'<p class="text-sm"><a href="{escape(link)}" target="_blank" rel="noopener noreferrer" '
                            f'class="text-blue-600 hover:underline">Read more &rarr;</a></p>'
                        )
                    items.append(f'<div class="mb-4 p-3 border rounded-md bg-gray-50">{inner}</div>')
                else:
                    items.append(f'<li class="text-gray-600">{escape(item)}</li>')
            parts.append(f'<ul class="space-y-2">{"".join(items)}</ul>')

        elif isinstance(content, str):
            parts.append(f'<p class="text-gray-600 leading-relaxed">{escape(content)}</p>')

        if sources:
            parts.append(
                f'<footer class="text-xs text-gray-400 mt-4 italic">Source: {escape(", ".join(map(str, sources)))}</footer>'
            )
        parts.append("</section>")
        return "".join(parts)

    def _build_instructions(self, template):
        lod = json.loads(load_prompt("level_of_detail.json"))
        parts = [load_prompt("blog_prompt_prefix.txt")]
        for item in template:
            item_id = item.get("id")
            if item_id not in self.ALLOWED_SECTIONS:
                continue
            level = self.DETAIL_LEVELS.get(item.get("level", 1), "Standard")
            section_prompt = load_prompt(f"blog_prompt_{item_id}.txt")
            detail = lod.get(item_id, {}).get(level, "")
            parts.append(section_prompt.replace(f"**`{{{item_id}_detail_lv}}`**", detail))
        parts.append(load_prompt("blog_prompt_suffix.txt"))
        return "\n\n".join(parts)

    def post(self, request, *args, **kwargs):
        paper_id = request.data.get("paper_id")
        preset = request.data.get("preset")
        if not paper_id or not preset:
            return Response({"error": "paper_id and preset are required."}, status=400)

        paper, error = _paper_or_404(paper_id)
        if error:
            return error
        if not paper.fulltext:
            return Response({"error": "Full text is not available for this paper."}, status=404)

        template = preset.get("template") or []
        if not template or preset.get("isDefault"):
            template = self.DEFAULT_TEMPLATE

        try:
            instructions = self._build_instructions(template)
        except FileNotFoundError as e:
            logger.exception("Prompt template missing")
            return Response({"error": f"Server configuration error: missing prompt template ({e})."}, status=500)

        prompt = (
            "## Here is the full text content of a research paper:\n"
            f"<paper_text>\n{_fulltext(paper)}\n</paper_text>\n---\n"
            "## Now, follow these instructions to generate a structured blog post based on the paper's content:\n"
            f"{instructions}"
        )
        guard_ai_request(request)
        try:
            raw_output = complete(prompt, settings.OPENAI_MODEL_SUMMARY)
        except AILimitReached:
            raise
        except Exception as e:
            logger.exception("Blog generation call failed")
            return Response({"error": f"Failed to process request with AI model: {e}"}, status=500)

        try:
            match = re.search(r"\[.*\]", raw_output, re.DOTALL)
            if not match:
                raise ValueError("AI did not return a JSON array.")
            sections = json.loads(match.group(0))
            figures = self._figure_lookup(paper)
            rendered: set = set()
            html = "".join(self._render_section(s, figures, rendered) for s in sections)
            return JsonResponse({"blog_html": html})
        except Exception:
            logger.exception("Failed to render blog JSON")
            return Response(
                {"error": "Failed to render blog content from AI response.", "raw_output": raw_output}, status=500
            )


# --- Sidebar assistant (RAG over the whole collection) ---------------------------------


class AssistantChatView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        messages = request.data.get("messages", [])
        question = next((m.get("content") for m in reversed(messages) if m.get("role") == "user"), None)
        if not question:
            return Response({"error": "No user message found in history."}, status=400)

        guard_ai_request(request)
        try:
            paper_ids = vector_search_paper_ids(question, max_papers=5, max_chunks=15)
            if paper_ids:
                papers = {p.id: p for p in Paper.objects.filter(pk__in=paper_ids)}
                context = "\n\n---\n\n".join(
                    json.dumps(
                        {
                            "title": p.raw_metadata.get("title"),
                            "abstract": p.raw_metadata.get("abstract"),
                            "description": p.raw_metadata.get("Description"),
                            "reusable_techniques": p.raw_metadata.get("Reusable_Techniques"),
                            "inspirational_takeaways": p.raw_metadata.get("Inspirational_Takeaways"),
                        },
                        indent=2,
                        ensure_ascii=False,
                    )
                    for pid in paper_ids
                    if (p := papers.get(pid))
                )
            else:
                context = "No specific papers found in the database related to the user's query."

            prompt = (
                "Here is some relevant context from the research paper database:\n\n"
                f"<context>\n{context}\n</context>\n\n"
                f"Now, follow these instructions: {load_prompt('assistant_prompt.txt')}\n\n"
                f"User Question: {question}"
            )
            return JsonResponse({"response_text": complete(prompt, settings.OPENAI_MODEL_CHAT)})
        except AILimitReached:
            raise
        except Exception as e:
            logger.exception("Assistant pipeline failed")
            return Response({"error": f"An error occurred in the AI pipeline: {e}"}, status=500)


# --- Brainstorm search keywords ----------------------------------------------------------

_summaries_cache: dict = {}


def _all_distilled_summaries() -> str:
    """All papers' distilled summaries as one document (cached until the next sync)."""
    stamp = Paper.objects.aggregate(m=Max("synced_at"))["m"], Paper.objects.count()
    if _summaries_cache.get("stamp") != stamp:
        rows = Paper.objects.exclude(distilled_summary="").values_list("title", "distilled_summary")
        _summaries_cache["text"] = "\n\n".join(f"### {title}\n{summary}" for title, summary in rows)
        _summaries_cache["stamp"] = stamp
    return _summaries_cache["text"]


class BrainstormView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        user_query = request.data.get("query")
        if not user_query:
            return Response({"error": "A query string is required."}, status=400)

        guard_ai_request(request)
        try:
            prompt = (
                "<paper_summaries>\n"
                f"{_all_distilled_summaries()}\n"
                "</paper_summaries>\n\n"
                f"{load_prompt('brainstorm_prompt.txt').format(user_query=user_query)}"
            )
            text = complete(prompt, settings.OPENAI_MODEL_FAST)
        except AILimitReached:
            raise
        except Exception as e:
            logger.exception("Brainstorm call failed")
            return Response({"error": f"An unexpected error occurred with the AI model: {e}"}, status=500)

        suggestion = text
        try:
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if match:
                suggestion = json.loads(match.group(0))["recommendation"]
        except (json.JSONDecodeError, KeyError):
            logger.warning("Brainstorm output was not the expected JSON; returning raw text.")
        return JsonResponse({"suggestion": suggestion})
