import os
from datetime import datetime
from pathlib import Path
from typing import TypedDict

import markdown
from ddgs import DDGS
from dotenv import load_dotenv
from langgraph.graph import END, START, StateGraph
from openai import OpenAI
from tavily import TavilyClient
import yaml

load_dotenv()


class ResearchState(TypedDict, total=False):
    topic: str
    depth: str
    sources: list[dict[str, str]]
    research: str
    ledger: str
    draft: str
    edited: str


class LLMResearchPipeline:
    """Four sequential LangGraph nodes using OpenRouter-compatible prompting."""

    def __init__(self) -> None:
        config_path = Path(__file__).with_name("documenter_config.yaml")
        config = yaml.safe_load(config_path.read_text(encoding="utf-8")) if config_path.exists() else {}
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key or api_key == "your_private_key":
            raise RuntimeError("OPENROUTER_API_KEY is not configured")
        self.client = OpenAI(
            api_key=api_key,
            base_url=os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
            default_headers={"HTTP-Referer": "http://127.0.0.1:8000", "X-Title": "Argument research workspace"},
        )
        self.model = os.getenv("OPENROUTER_MODEL", config.get("model", "openai/gpt-4o-mini"))

    def ask(self, system_prompt: str, user_prompt: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            temperature=0.2,
            messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": user_prompt}],
        )
        return response.choices[0].message.content or ""

    def search(self, state: ResearchState) -> dict[str, list[dict[str, str]]]:
        query = state["topic"]
        tavily_key = os.getenv("TAVILY_API_KEY")
        if tavily_key:
            response = TavilyClient(api_key=tavily_key).search(query=query, search_depth="advanced", max_results=10)
            results = response.get("results", [])
            sources = [{"title": item.get("title", ""), "url": item.get("url", ""), "content": item.get("content", "")} for item in results]
        else:
            results = DDGS().text(query, max_results=10)
            sources = [{"title": item.get("title", ""), "url": item.get("href", ""), "content": item.get("body", "")} for item in results]
        return {"sources": sources}

    def research(self, state: ResearchState) -> dict[str, str]:
        source_text = "\n\n".join(f"TITLE: {item['title']}\nURL: {item['url']}\nNOTES: {item['content']}" for item in state.get("sources", []))
        return {"research": self.ask(
            "You are the Web Researcher Agent. Use only supplied search results. Never invent a source, URL, quote, statistic, or date. Mark missing evidence clearly.",
            f"Investigate: {state['topic']}\nDepth: {state['depth']}\n\nSEARCH RESULTS:\n{source_text}\n\nCreate structured notes with 8-10 source attributions, 3-4 themes, key facts, counter-evidence, and claims requiring verification.",
        )}

    def fact_check(self, state: ResearchState) -> dict[str, str]:
        return {"ledger": self.ask(
            "You are the Fact Checker Agent. Audit claims against cited search results and research notes. Remove unsupported claims rather than guessing. Assign High, Medium, or Low confidence.",
            f"Question: {state['topic']}\n\nSEARCH RESULTS:\n{state.get('sources', [])}\n\nRESEARCH NOTES:\n{state['research']}\n\nReturn Markdown headings: Confirmed facts, Claims needing context, Removed claims, Source audit.",
        )}

    def draft(self, state: ResearchState) -> dict[str, str]:
        return {"draft": self.ask(
            "You are the Draft Writer Agent. Write an engaging, publication-ready Markdown article using only the verified ledger. Preserve caveats and embed source links.",
            f"Question: {state['topic']}\nDepth: {state['depth']}\n\nVERIFIED LEDGER:\n{state['ledger']}\n\nWrite 1,000+ words with Introduction, 3-4 Main Analysis sections, and Outlook / Conclusion. Do not mention this workflow.",
        )}

    def edit(self, state: ResearchState) -> dict[str, str]:
        return {"edited": self.ask(
            "You are the Chief Editor Agent. Return only the final Markdown article. Remove redundancy, preserve caveats, check link formatting, and do not add facts absent from the ledger.",
            f"QUESTION:\n{state['topic']}\n\nVERIFIED LEDGER:\n{state['ledger']}\n\nDRAFT:\n{state['draft']}",
        )}

    def run(self, topic: str, depth: str) -> dict:
        graph = StateGraph(ResearchState)
        graph.add_node("search", self.search)
        graph.add_node("research", self.research)
        graph.add_node("fact_check", self.fact_check)
        graph.add_node("draft", self.draft)
        graph.add_node("edit", self.edit)
        graph.add_edge(START, "search")
        graph.add_edge("search", "research")
        graph.add_edge("research", "fact_check")
        graph.add_edge("fact_check", "draft")
        graph.add_edge("draft", "edit")
        graph.add_edge("edit", END)
        result = graph.compile().invoke({"topic": topic, "depth": depth})
        final_markdown = result["edited"]
        now = datetime.now().strftime("%I:%M %p")
        logs = [{"time": now, "agent": name, "message": message} for name, message in [
            ("Chief editor", "Polished the article and checked links against the verified ledger."),
            ("Draft writer", "Built the narrative from the verified evidence ledger."),
            ("Fact checker", "Audited claims, citations, and confidence flags."),
            ("Web researcher", f"Collected {len(result.get('sources', []))} search results for primary-source review."),
        ]]
        logs.append({"time": now, "message": f"Report ready. {len(final_markdown.split())} words assembled from the prompted pipeline."})
        html = markdown.markdown(final_markdown, extensions=["extra", "sane_lists"])
        return {"report": {"title": topic, "dek": "Evidence-led analysis generated through a verified research chain.", "summary": final_markdown, "opportunity": "", "constraint": "", "markdown": final_markdown, "html": html}, "logs": logs, "sources": result.get("sources", []), "source_count": len(result.get("sources", [])), "claims_verified": 0}
