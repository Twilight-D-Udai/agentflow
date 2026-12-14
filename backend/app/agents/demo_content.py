"""Prompt-aware deterministic demo outputs for zero-config AgentFlow testing."""

from app.schemas import (
    AnalysisOutput,
    PlannedSubtaskSpec,
    PlannerOutput,
    ResearchOutput,
    ReviewOutput,
)


def _short_topic(prompt: str, max_len: int = 72) -> str:
    cleaned = " ".join(prompt.strip().split())
    if len(cleaned) <= max_len:
        return cleaned
    return cleaned[: max_len - 3].rstrip() + "..."


def build_demo_plan(prompt: str) -> PlannerOutput:
    topic = _short_topic(prompt, 64)
    return PlannerOutput(
        task_title=f"AgentFlow Plan: {topic}",
        strategy_summary=(
            "Decompose the request into structured domain research, comparative/root-cause "
            "analysis, and an independent quality review before synthesizing the final deliverable."
        ),
        subtasks=[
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
        ],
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


def build_demo_final_response(
    prompt: str,
    title: str,
    research_findings: list[dict],
    analysis_insights: list[dict],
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
        f"AgentFlow collaborated across **Planner**, **Researcher**, **Analyst**, and **Reviewer** agents to address:",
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
