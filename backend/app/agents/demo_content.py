"""Prompt-aware deterministic demo outputs for zero-config AgentFlow testing."""

from app.schemas import (
    AnalysisOutput,
    BuilderOutput,
    CodeArtifact,
    PlannedSubtaskSpec,
    PlannerOutput,
    ResearchOutput,
    ReviewOutput,
)

BUILD_KEYWORDS = (
    "make",
    "build",
    "create",
    "code",
    "script",
    "implement",
    "develop",
    "program",
    "analyzer",
    "analyser",
    "bot",
    "api",
    "tool",
    "python",
    "app",
)


def _needs_builder(prompt: str) -> bool:
    lowered = prompt.lower()
    return any(word in lowered for word in BUILD_KEYWORDS)


def _short_topic(prompt: str, max_len: int = 72) -> str:
    cleaned = " ".join(prompt.strip().split())
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 3].rstrip() + "..."


def build_demo_plan(prompt: str) -> PlannerOutput:
    topic = _short_topic(prompt, 64)
    subtasks = [
        PlannedSubtaskSpec(
            step_index=1,
            title="Domain & Requirements Research",
            description=f"Gather core concepts, constraints, and key considerations for: {prompt}",
            assigned_agent="researcher",
            depends_on=[],
        ),
        PlannedSubtaskSpec(
            step_index=2,
            title="Implementation & Best-Practice Investigation",
            description=f"Identify proven patterns, tooling options, and operational metrics relevant to: {topic}",
            assigned_agent="researcher",
            depends_on=[1],
        ),
        PlannedSubtaskSpec(
            step_index=3,
            title="Trade-off & Risk Analysis",
            description="Analyze research findings to compare options, risks, and implementation priorities.",
            assigned_agent="analyst",
            depends_on=[1, 2],
        ),
    ]
    if _needs_builder(prompt):
        subtasks.append(
            PlannedSubtaskSpec(
                step_index=4,
                title="Build Runnable Code Implementation",
                description=f"Generate complete, runnable code and usage instructions for: {topic}",
                assigned_agent="builder",
                depends_on=[3],
            )
        )

    return PlannerOutput(
        task_title=f"AgentFlow Plan: {topic}",
        strategy_summary=(
            "Decompose the request into structured domain research, comparative/root-cause "
            "analysis, code implementation (when building software), and quality review before synthesis."
        ),
        subtasks=subtasks,
    )


def build_demo_research(prompt: str, subtask_title: str, step_index: int) -> ResearchOutput:
    topic = _short_topic(prompt, 80)
    if step_index == 1:
        return ResearchOutput(
            summary=f"Foundational research completed for '{topic}'. Identified primary scope, stakeholders, and technical constraints.",
            key_facts=[
                f"Primary objective centers on solving: {topic}",
                "Clear separation of concerns, observability, and measurable success criteria are critical drivers.",
                "Iterative validation reduces downstream integration errors and rework.",
            ],
            evidence_and_context=[
                f"Subtask '{subtask_title}' mapped functional requirements against operational constraints.",
                "Shared memory context initialized with baseline assumptions and boundary conditions.",
            ],
            open_questions=[
                "Which architectural trade-offs optimize latency vs. reliability for the target workload?"
            ],
        )

    return ResearchOutput(
        summary=f"Applied best-practice and implementation research completed for '{subtask_title}'.",
        key_facts=[
            "Modular architectures with explicit contracts enable parallel or specialized execution.",
            "Structured persistence and audit logging improve debuggability and reproducibility.",
            "Automated validation checkpoints catch incomplete outputs before final delivery.",
        ],
        evidence_and_context=[
            f"Evaluated standard industry patterns applicable to: {topic}",
            "Cross-referenced findings with Step 1 requirements in shared memory.",
        ],
        open_questions=[],
    )


def build_demo_analysis(prompt: str, research_count: int, is_revision: bool = False) -> AnalysisOutput:
    topic = _short_topic(prompt, 80)
    if is_revision:
        return AnalysisOutput(
            executive_insights=[
                f"Refined analysis incorporating reviewer feedback across {research_count} research bundles.",
                "Added concrete phased execution milestones, measurable KPIs, and fallback controls.",
            ],
            tradeoffs_and_risks=[
                "Complexity vs. Speed: start with an observable MVP before adding distributed queues.",
                "Model Reliability: enforce schema validation and deterministic fallbacks at boundaries.",
            ],
            recommendations=[
                "Phase 1 (Foundation): Establish core data model, contracts, and baseline automation.",
                "Phase 2 (Hardening): Add monitoring metrics, automated tests, and failure recovery.",
                "Phase 3 (Scale): Tune latency, caching, and role specialization based on telemetry.",
            ],
            structured_summary=(
                f"Revised analytical synthesis for '{topic}' now includes concrete phased execution "
                "steps, measurable acceptance criteria, and risk mitigations."
            ),
        )

    return AnalysisOutput(
        executive_insights=[
            f"Synthesized {research_count} research findings for '{topic}' into actionable priorities.",
            "High-leverage improvements come from decoupling orchestration state from execution steps.",
        ],
        tradeoffs_and_risks=[
            "Over-engineering early vs. maintainability: favor clean interfaces with minimal moving parts.",
            "Quality drift in multi-step pipelines: mitigate using an explicit verification gate.",
        ],
        recommendations=[
            "Adopt a phased rollout with clear ownership and verifiable checkpoints.",
            "Track execution metrics (completion rate, latency, quality score) in persistent storage.",
        ],
        structured_summary=(
            f"Initial analytical synthesis for '{topic}' identifying core trade-offs, "
            "prioritized recommendations, and risk controls."
        ),
    )


def build_demo_review(revision_count: int) -> ReviewOutput:
    if revision_count == 0:
        return ReviewOutput(
            approved=False,
            quality_score=74,
            strengths=[
                "Research clearly captures core objectives and operational constraints.",
                "Initial analysis identifies relevant architectural trade-offs.",
            ],
            gaps_or_errors=[
                "Recommendations need concrete phased milestones and measurable acceptance criteria."
            ],
            revision_instructions=(
                "Expand the analysis into concrete phased milestones (Phase 1-3) with explicit "
                "risk mitigations and measurable success criteria."
            ),
            revision_agent="analyst",
        )

    return ReviewOutput(
        approved=True,
        quality_score=93,
        strengths=[
            "All subtasks executed cleanly with strong alignment to the user prompt.",
            "Phased recommendations, trade-offs, and risk controls are concrete and actionable.",
            "Shared memory context remained consistent across Planner, Researcher, and Analyst.",
        ],
        gaps_or_errors=[],
        revision_instructions="",
        revision_agent="analyst",
    )


def build_demo_builder_output(prompt: str) -> BuilderOutput:
    lowered = prompt.lower()
    if any(k in lowered for k in ("trading", "stock", "market", "price", "predict", "outcome")):
        code = '''"""Starter Market Trend & Signal Analyzer (for educational/backtesting use)."""

from __future__ import annotations

from dataclasses import dataclass
import math
from statistics import mean, stdev
from typing import Sequence


@dataclass
class AnalysisResult:
    symbol: str
    latest_price: float
    sma_short: float
    sma_long: float
    rsi: float
    predicted_bias: str
    confidence_score: float


def compute_rsi(prices: Sequence[float], period: int = 14) -> float:
    if len(prices) <= period:
        return 50.0
    deltas = [prices[i] - prices[i - 1] for i in range(1, len(prices))]
    recent = deltas[-period:]
    gains = [d for d in recent if d > 0]
    losses = [-d for d in recent if d < 0]
    avg_gain = sum(gains) / period
    avg_loss = sum(losses) / period
    if avg_loss == 0:
        return 100.0
    rs = avg_gain / avg_loss
    return round(100.0 - (100.0 / (1.0 + rs)), 2)


def analyze_series(symbol: str, closes: Sequence[float]) -> AnalysisResult:
    if len(closes) < 20:
        raise ValueError("Provide at least 20 closing prices for reliable indicators.")

    sma_short = mean(closes[-5:])
    sma_long = mean(closes[-20:])
    rsi = compute_rsi(closes)
    volatility = stdev(closes[-20:]) / max(mean(closes[-20:]), 1e-9)

    momentum_score = (sma_short - sma_long) / max(sma_long, 1e-9)
    if momentum_score > 0.005 and rsi < 70:
        bias = "BULLISH"
    elif momentum_score < -0.005 and rsi > 30:
        bias = "BEARISH"
    else:
        bias = "NEUTRAL"

    raw_conf = min(0.92, max(0.35, 0.55 + abs(momentum_score) * 12 - volatility * 1.5))
    return AnalysisResult(
        symbol=symbol,
        latest_price=round(closes[-1], 2),
        sma_short=round(sma_short, 2),
        sma_long=round(sma_long, 2),
        rsi=rsi,
        predicted_bias=bias,
        confidence_score=round(raw_conf * 100, 1),
    )


if __name__ == "__main__":
    sample_closes = [
        102.4, 103.1, 102.8, 104.0, 104.7, 105.2, 104.9, 106.1, 106.8, 107.4,
        106.9, 107.8, 108.5, 109.1, 108.7, 109.9, 110.6, 111.2, 111.9, 112.5,
    ]
    result = analyze_series("DEMO-ASSET", sample_closes)
    print(result)
'''
        return BuilderOutput(
            summary="Built a standalone Python technical & momentum signal analyzer with SMA crossover, RSI, volatility-adjusted confidence scoring, and a runnable sample.",
            files=[
                CodeArtifact(
                    filename="trading_analyzer.py",
                    language="python",
                    purpose="Computes SMA-5/SMA-20 trend bias, RSI-14, and volatility-adjusted confidence from closing price series.",
                    code=code,
                    run_instructions="python trading_analyzer.py",
                )
            ],
            setup_commands=["python --version  # Uses Python standard library only"],
            verification_notes=[
                "Replace sample_closes with real OHLCV history (e.g. yfinance or exchange REST API) and backtest before live use."
            ],
        )

    topic = _short_topic(prompt, 64)
    generic_code = f'''"""Starter implementation generated by AgentFlow Builder Agent."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class TaskResult:
    objective: str
    status: str
    executed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    details: dict[str, str] = field(default_factory=dict)


def run_automation(objective: str) -> TaskResult:
    # Core execution entrypoint — extend with domain-specific logic or API calls.
    return TaskResult(
        objective=objective,
        status="completed",
        details={{"summary": f"Executed workflow for: {{objective}}"}},
    )


if __name__ == "__main__":
    output = run_automation("{topic.replace('"', "'")}")
    print(output)
'''
    return BuilderOutput(
        summary=f"Generated starter Python module for: {topic}",
        files=[
            CodeArtifact(
                filename="automation_runner.py",
                language="python",
                purpose=f"Runnable Python entrypoint structured for: {topic}",
                code=generic_code,
                run_instructions="python automation_runner.py",
            )
        ],
        setup_commands=["python automation_runner.py"],
        verification_notes=["Extend run_automation() with external integrations or unit tests."],
    )


def build_demo_final_response(
    prompt: str,
    title: str,
    research_findings: list[dict],
    analysis_insights: list[dict],
    code_artifacts: list[dict],
    review_feedback: dict,
) -> str:
    latest_analysis = analysis_insights[-1] if analysis_insights else {}
    insights = latest_analysis.get("executive_insights", [])
    recommendations = latest_analysis.get("recommendations", [])
    risks = latest_analysis.get("tradeoffs_and_risks", [])
    score = review_feedback.get("quality_score", 90)

    lines = [
        f"# {title}",
        "",
        "## Executive Summary",
        f"AgentFlow collaborated across **Planner**, **Researcher**, **Analyst**, {'**Builder**, ' if code_artifacts else ''}and **Reviewer** agents to address:",
        f"> {prompt}",
        "",
        "## Key Research Findings",
    ]
    for idx, item in enumerate(research_findings, start=1):
        lines.append(f"### Research Stream {idx}: {item.get('subtask_title', 'Research')}")
        lines.append(item.get("summary", ""))
        for fact in item.get("key_facts", []):
            lines.append(f"- {fact}")
        lines.append("")

    lines.append("## Analytical Insights & Trade-offs")
    for insight in insights:
        lines.append(f"- **Insight:** {insight}")
    for risk in risks:
        lines.append(f"- **Trade-off / Risk:** {risk}")

    lines.extend(["", "## Actionable Recommendations"])
    for idx, rec in enumerate(recommendations, start=1):
        lines.append(f"{idx}. {rec}")

    if code_artifacts:
        lines.extend(["", "## Generated Code Implementation"])
        for bundle in code_artifacts:
            if bundle.get("summary"):
                lines.append(bundle["summary"])
                lines.append("")
            for artifact in bundle.get("files", []):
                lines.append(f"### `{artifact['filename']}`")
                if artifact.get("purpose"):
                    lines.append(artifact["purpose"])
                lang = artifact.get("language", "python")
                lines.append(f"```{lang}")
                lines.append(artifact.get("code", "").rstrip())
                lines.append("```")
                if artifact.get("run_instructions"):
                    lines.append(f"Run: `{artifact['run_instructions']}`")
                lines.append("")

    lines.extend(
        [
            "",
            "## Reviewer Quality Assessment",
            f"- **Quality Score:** {score}/100",
            f"- **Status:** {'Approved' if review_feedback.get('approved', True) else 'Completed'}",
            "",
            "*Note: Generated in AgentFlow Demo Simulator mode. Switch provider to Anthropic Claude or Ollama for live LLM reasoning.*",
        ]
    )
    return "\n".join(lines)
