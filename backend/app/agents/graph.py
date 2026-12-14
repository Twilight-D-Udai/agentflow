"""LangGraph workflow wiring Planner, Researcher, Analyst, Reviewer, and Synthesizer."""

from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from app.agents.demo_content import (
    build_demo_analysis,
    build_demo_builder_output,
    build_demo_final_response,
    build_demo_plan,
    build_demo_research,
    build_demo_review,
)
from app.agents.state import AgentFlowState, SubtaskState
from app.llm.factory import AgentLLMClient
from app.schemas import (
    AnalysisOutput,
    BuilderOutput,
    PlannerOutput,
    ResearchOutput,
    ReviewOutput,
)


@dataclass
class WorkflowCallbacks:
    """Hooks invoked by LangGraph nodes to persist state and stream live events."""

    on_agent_start: Callable[[str, str], None] = lambda agent, msg: None
    on_activity: Callable[[str, str, str, dict[str, Any]], None] = (
        lambda agent, action, msg, meta: None
    )
    on_plan_created: Callable[[str, str, list[SubtaskState]], None] = (
        lambda title, strategy, subtasks: None
    )
    on_subtask_updated: Callable[[SubtaskState], None] = lambda subtask: None
    on_subtask_added: Callable[[SubtaskState], None] = lambda subtask: None
    on_memory_updated: Callable[[str, str, Any], None] = lambda key, author, value: None
    on_review_completed: Callable[[int, bool, int], None] = (
        lambda score, approved, revision_count: None
    )
    is_cancelled: Callable[[], bool] = lambda: False


def _dependencies_satisfied(subtask: SubtaskState, all_subtasks: list[SubtaskState]) -> bool:
    completed_indices = {s["step_index"] for s in all_subtasks if s["status"] == "completed"}
    return all(dep in completed_indices for dep in subtask.get("depends_on", []))


def build_agentflow_graph(llm: AgentLLMClient, callbacks: WorkflowCallbacks):
    """Compile the LangGraph StateGraph for an AgentFlow task run."""

    def planner_node(state: AgentFlowState) -> dict[str, Any]:
        if callbacks.is_cancelled():
            return {"cancelled": True, "next_agent": "cancelled"}

        callbacks.on_agent_start("planner", "Planner Agent is decomposing the task into subtasks.")
        callbacks.on_activity(
            "planner",
            "planning_started",
            "Analyzing prompt and designing multi-agent execution plan.",
            {"provider": llm.provider, "model": llm.model_name},
        )

        system_prompt = (
            "You are the Planner Agent in AgentFlow, a multi-agent AI task automation system. "
            "Break down the user's task into 2 to 5 clear, sequential or parallel subtasks. "
            "Assign each subtask ONLY to 'researcher' (information gathering, context, requirements, facts), "
            "'analyst' (synthesis, comparison, technical design, calculations, recommendations), or "
            "'builder' (writing complete, runnable code files, scripts, APIs, or implementations). "
            "Whenever the user asks to make, build, create, code, implement, or automate software/tools, "
            "include at least one 'builder' subtask after research/analysis via depends_on."
        )
        user_prompt = f"User Task:\n{state['user_prompt']}"

        plan_output = llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema=PlannerOutput,
            demo_builder=lambda: build_demo_plan(state["user_prompt"]),
        )

        subtasks: list[SubtaskState] = [
            {
                "step_index": item.step_index,
                "title": item.title,
                "description": item.description,
                "assigned_agent": item.assigned_agent,
                "status": "pending",
                "depends_on": item.depends_on,
                "output": None,
            }
            for item in plan_output.subtasks
        ]

        memory = dict(state["shared_memory"])
        memory["task_goal"] = state["user_prompt"]
        memory["strategy_summary"] = plan_output.strategy_summary
        memory["plan"] = subtasks

        callbacks.on_plan_created(plan_output.task_title, plan_output.strategy_summary, subtasks)
        callbacks.on_memory_updated("plan", "planner", subtasks)
        callbacks.on_memory_updated("strategy_summary", "planner", plan_output.strategy_summary)
        callbacks.on_activity(
            "planner",
            "plan_created",
            f"Created {len(subtasks)} subtasks and delegated them to specialized agents.",
            {"subtask_count": len(subtasks), "task_title": plan_output.task_title},
        )

        return {
            "task_title": plan_output.task_title,
            "strategy_summary": plan_output.strategy_summary,
            "subtasks": subtasks,
            "shared_memory": memory,
        }

    def coordinator_node(state: AgentFlowState) -> dict[str, Any]:
        if callbacks.is_cancelled():
            return {"cancelled": True, "next_agent": "cancelled", "active_subtask_index": None}

        subtasks = state["subtasks"]
        for idx, sub in enumerate(subtasks):
            if sub["status"] == "pending" and _dependencies_satisfied(sub, subtasks):
                callbacks.on_activity(
                    "system",
                    "task_delegated",
                    f"Delegating Step {sub['step_index']} ('{sub['title']}') to {sub['assigned_agent'].title()} Agent.",
                    {"step_index": sub["step_index"], "assigned_agent": sub["assigned_agent"]},
                )
                return {
                    "active_subtask_index": idx,
                    "next_agent": sub["assigned_agent"],
                }

        # Fallback if cyclic/unsatisfied dependency left pending subtasks: pick first pending.
        for idx, sub in enumerate(subtasks):
            if sub["status"] == "pending":
                return {
                    "active_subtask_index": idx,
                    "next_agent": sub["assigned_agent"],
                }

        return {
            "active_subtask_index": None,
            "next_agent": "reviewer",
        }

    def researcher_node(state: AgentFlowState) -> dict[str, Any]:
        if callbacks.is_cancelled():
            return {"cancelled": True, "next_agent": "cancelled"}

        idx = state["active_subtask_index"]
        if idx is None:
            return {"next_agent": "reviewer"}

        subtasks = [dict(s) for s in state["subtasks"]]
        subtask: SubtaskState = subtasks[idx]  # type: ignore[assignment]
        subtask["status"] = "in_progress"
        callbacks.on_agent_start(
            "researcher",
            f"Researcher Agent executing Step {subtask['step_index']}: {subtask['title']}",
        )
        callbacks.on_subtask_updated(subtask)

        memory = dict(state["shared_memory"])
        prior_research = list(memory.get("research_findings", []))

        system_prompt = (
            "You are a Researcher Agent in AgentFlow. Gather thorough, accurate, structured "
            "information, facts, context, and constraints for your assigned subtask. "
            "Build upon prior shared memory without repeating it verbatim."
        )
        user_prompt = (
            f"Overall Goal: {state['user_prompt']}\n"
            f"Subtask Step {subtask['step_index']}: {subtask['title']}\n"
            f"Instructions: {subtask['description']}\n\n"
            f"Prior Research in Shared Memory:\n{json.dumps(prior_research, indent=2)}"
        )

        output = llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema=ResearchOutput,
            demo_builder=lambda: build_demo_research(
                state["user_prompt"], subtask["title"], subtask["step_index"]
            ),
        )

        formatted_output = (
            f"{output.summary}\n\nKey Facts:\n"
            + "\n".join(f"- {fact}" for fact in output.key_facts)
        )
        subtask["status"] = "completed"
        subtask["output"] = formatted_output

        finding_entry = {
            "step_index": subtask["step_index"],
            "subtask_title": subtask["title"],
            **output.model_dump(),
        }
        prior_research.append(finding_entry)
        memory["research_findings"] = prior_research
        memory["plan"] = subtasks

        callbacks.on_subtask_updated(subtask)
        callbacks.on_memory_updated("research_findings", "researcher", prior_research)
        callbacks.on_activity(
            "researcher",
            "research_completed",
            f"Completed Step {subtask['step_index']} ('{subtask['title']}') with {len(output.key_facts)} key facts.",
            {"step_index": subtask["step_index"], "fact_count": len(output.key_facts)},
        )

        return {"subtasks": subtasks, "shared_memory": memory, "active_subtask_index": None}

    def analyst_node(state: AgentFlowState) -> dict[str, Any]:
        if callbacks.is_cancelled():
            return {"cancelled": True, "next_agent": "cancelled"}

        idx = state["active_subtask_index"]
        if idx is None:
            return {"next_agent": "reviewer"}

        subtasks = [dict(s) for s in state["subtasks"]]
        subtask: SubtaskState = subtasks[idx]  # type: ignore[assignment]
        subtask["status"] = "in_progress"
        callbacks.on_agent_start(
            "analyst",
            f"Analyst Agent executing Step {subtask['step_index']}: {subtask['title']}",
        )
        callbacks.on_subtask_updated(subtask)

        memory = dict(state["shared_memory"])
        research_findings = memory.get("research_findings", [])
        prior_analysis = list(memory.get("analysis_insights", []))
        review_feedback = memory.get("review_feedback")

        system_prompt = (
            "You are an Analyst Agent in AgentFlow. Interpret the collected research in shared memory, "
            "identify patterns, trade-offs, risks, and produce concrete, actionable recommendations. "
            "If reviewer feedback is present, directly address every gap identified."
        )
        user_prompt = (
            f"Overall Goal: {state['user_prompt']}\n"
            f"Subtask Step {subtask['step_index']}: {subtask['title']}\n"
            f"Instructions: {subtask['description']}\n\n"
            f"Research Findings:\n{json.dumps(research_findings, indent=2)}\n\n"
            f"Reviewer Feedback (if revision):\n{json.dumps(review_feedback, indent=2)}"
        )

        output = llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema=AnalysisOutput,
            demo_builder=lambda: build_demo_analysis(
                state["user_prompt"],
                len(research_findings),
                is_revision=state["revision_count"] > 0,
            ),
        )

        formatted_output = (
            f"{output.structured_summary}\n\nRecommendations:\n"
            + "\n".join(f"- {rec}" for rec in output.recommendations)
        )
        subtask["status"] = "completed"
        subtask["output"] = formatted_output

        analysis_entry = {
            "step_index": subtask["step_index"],
            "subtask_title": subtask["title"],
            **output.model_dump(),
        }
        prior_analysis.append(analysis_entry)
        memory["analysis_insights"] = prior_analysis
        memory["plan"] = subtasks

        callbacks.on_subtask_updated(subtask)
        callbacks.on_memory_updated("analysis_insights", "analyst", prior_analysis)
        callbacks.on_activity(
            "analyst",
            "analysis_completed",
            f"Completed Step {subtask['step_index']} ('{subtask['title']}') with {len(output.recommendations)} recommendations.",
            {
                "step_index": subtask["step_index"],
                "recommendation_count": len(output.recommendations),
            },
        )

        return {"subtasks": subtasks, "shared_memory": memory, "active_subtask_index": None}

    def builder_node(state: AgentFlowState) -> dict[str, Any]:
        if callbacks.is_cancelled():
            return {"cancelled": True, "next_agent": "cancelled"}

        idx = state["active_subtask_index"]
        if idx is None:
            return {"next_agent": "reviewer"}

        subtasks = [dict(s) for s in state["subtasks"]]
        subtask: SubtaskState = subtasks[idx]  # type: ignore[assignment]
        subtask["status"] = "in_progress"
        callbacks.on_agent_start(
            "builder",
            f"Builder Agent writing code for Step {subtask['step_index']}: {subtask['title']}",
        )
        callbacks.on_subtask_updated(subtask)

        memory = dict(state["shared_memory"])
        research_findings = memory.get("research_findings", [])
        analysis_insights = memory.get("analysis_insights", [])
        prior_code = list(memory.get("code_artifacts", []))
        review_feedback = memory.get("review_feedback")

        system_prompt = (
            "You are the Builder Agent (Code Builder) in AgentFlow. Using the research and analysis "
            "in shared memory, write complete, clean, runnable source code files (no placeholders or TODO stubs). "
            "Provide exact filenames, language identifiers, and clear run instructions. "
            "If reviewer feedback is present, fix every code or edge-case gap identified."
        )
        user_prompt = (
            f"Overall Goal: {state['user_prompt']}\n"
            f"Subtask Step {subtask['step_index']}: {subtask['title']}\n"
            f"Instructions: {subtask['description']}\n\n"
            f"Research Findings:\n{json.dumps(research_findings, indent=2)}\n\n"
            f"Analysis Insights:\n{json.dumps(analysis_insights, indent=2)}\n\n"
            f"Reviewer Feedback (if revision):\n{json.dumps(review_feedback, indent=2)}"
        )

        output = llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema=BuilderOutput,
            demo_builder=lambda: build_demo_builder_output(state["user_prompt"]),
        )

        file_sections = []
        for f in output.files:
            file_sections.append(
                f"### {f.filename}\n{f.purpose}\n```{f.language}\n{f.code.rstrip()}\n```"
                + (f"\nRun: `{f.run_instructions}`" if f.run_instructions else "")
            )
        subtask["status"] = "completed"
        subtask["output"] = f"{output.summary}\n\n" + "\n\n".join(file_sections)

        code_entry = {
            "step_index": subtask["step_index"],
            "subtask_title": subtask["title"],
            **output.model_dump(),
        }
        prior_code.append(code_entry)
        memory["code_artifacts"] = prior_code
        memory["plan"] = subtasks

        callbacks.on_subtask_updated(subtask)
        callbacks.on_memory_updated("code_artifacts", "builder", prior_code)
        callbacks.on_activity(
            "builder",
            "code_built",
            f"Generated {len(output.files)} code file(s) for Step {subtask['step_index']} ('{subtask['title']}').",
            {
                "step_index": subtask["step_index"],
                "filenames": [f.filename for f in output.files],
            },
        )

        return {"subtasks": subtasks, "shared_memory": memory, "active_subtask_index": None}

    def reviewer_node(state: AgentFlowState) -> dict[str, Any]:
        if callbacks.is_cancelled():
            return {"cancelled": True, "next_agent": "cancelled"}

        callbacks.on_agent_start("reviewer", "Reviewer Agent is evaluating completeness and quality.")
        memory = dict(state["shared_memory"])
        subtasks = [dict(s) for s in state["subtasks"]]

        system_prompt = (
            "You are the Reviewer Agent in AgentFlow. Critically evaluate all research findings, "
            "analytical outputs, and any generated code artifacts against the original user task for "
            "accuracy, completeness, and actionability. Approve if quality_score >= 80 and no critical "
            "gaps remain; otherwise set approved=false, pick revision_agent ('researcher', 'analyst', or 'builder'), "
            "and provide clear revision_instructions."
        )
        user_prompt = (
            f"Original Task: {state['user_prompt']}\n"
            f"Revision Iteration: {state['revision_count']} of {state['max_revisions']}\n\n"
            f"Research Findings:\n{json.dumps(memory.get('research_findings', []), indent=2)}\n\n"
            f"Analysis Insights:\n{json.dumps(memory.get('analysis_insights', []), indent=2)}\n\n"
            f"Code Artifacts:\n{json.dumps(memory.get('code_artifacts', []), indent=2)}"
        )

        review = llm.generate_structured(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            schema=ReviewOutput,
            demo_builder=lambda: build_demo_review(state["revision_count"]),
        )

        memory["review_feedback"] = review.model_dump()
        callbacks.on_memory_updated("review_feedback", "reviewer", memory["review_feedback"])

        can_revise = (not review.approved) and (state["revision_count"] < state["max_revisions"])
        new_revision_count = state["revision_count"] + (1 if can_revise else 0)
        callbacks.on_review_completed(review.quality_score, review.approved, new_revision_count)

        if can_revise:
            next_step_idx = max((s["step_index"] for s in subtasks), default=0) + 1
            revision_subtask: SubtaskState = {
                "step_index": next_step_idx,
                "title": f"Revision Pass {new_revision_count}: Address Review Gaps",
                "description": review.revision_instructions
                or "Address quality gaps identified by the Reviewer Agent.",
                "assigned_agent": review.revision_agent,
                "status": "pending",
                "depends_on": [],
                "output": None,
            }
            subtasks.append(revision_subtask)
            memory["plan"] = subtasks
            callbacks.on_subtask_added(revision_subtask)
            callbacks.on_activity(
                "reviewer",
                "revision_requested",
                f"Score {review.quality_score}/100 — requested revision pass #{new_revision_count} from {review.revision_agent.title()} Agent.",
                {
                    "quality_score": review.quality_score,
                    "approved": False,
                    "gaps": review.gaps_or_errors,
                },
            )
            return {
                "subtasks": subtasks,
                "shared_memory": memory,
                "revision_count": new_revision_count,
                "quality_score": review.quality_score,
                "next_agent": "coordinator",
            }

        callbacks.on_activity(
            "reviewer",
            "review_approved",
            f"Quality check complete (Score: {review.quality_score}/100). Proceeding to final synthesis.",
            {"quality_score": review.quality_score, "approved": review.approved},
        )
        return {
            "shared_memory": memory,
            "quality_score": review.quality_score,
            "next_agent": "synthesizer",
        }

    def synthesizer_node(state: AgentFlowState) -> dict[str, Any]:
        if callbacks.is_cancelled():
            return {"cancelled": True, "next_agent": "cancelled"}

        callbacks.on_agent_start("synthesizer", "Synthesizing final structured response.")
        memory = state["shared_memory"]

        system_prompt = (
            "You are the Final Synthesizer in AgentFlow. Combine the validated outputs from the "
            "Planner, Researcher, Analyst, Builder, and Reviewer agents into a clear, well-structured Markdown "
            "response for the user. Include an Executive Summary, Key Findings, Analysis & Recommendations, "
            "any Generated Code blocks (with filenames and run instructions) if code_artifacts exist, "
            "and a brief Quality Note."
        )
        user_prompt = (
            f"Task Title: {state['task_title']}\n"
            f"Original Request: {state['user_prompt']}\n\n"
            f"Shared Memory:\n{json.dumps(memory, indent=2)}"
        )

        final_markdown = llm.generate_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            demo_builder=lambda: build_demo_final_response(
                prompt=state["user_prompt"],
                title=state["task_title"],
                research_findings=memory.get("research_findings", []),
                analysis_insights=memory.get("analysis_insights", []),
                code_artifacts=memory.get("code_artifacts", []),
                review_feedback=memory.get("review_feedback", {}),
            ),
        )

        callbacks.on_activity(
            "synthesizer",
            "task_completed",
            "Final multi-agent response compiled and saved.",
            {"quality_score": state.get("quality_score")},
        )
        return {"final_response": final_markdown}

    def route_from_coordinator(state: AgentFlowState) -> str:
        if state.get("cancelled"):
            return END
        next_agent = state.get("next_agent")
        if next_agent in ("researcher", "analyst", "builder", "reviewer"):
            return next_agent
        return "reviewer"

    def route_from_reviewer(state: AgentFlowState) -> str:
        if state.get("cancelled"):
            return END
        if state.get("next_agent") == "coordinator":
            return "coordinator"
        return "synthesizer"

    graph = StateGraph(AgentFlowState)
    graph.add_node("planner", planner_node)
    graph.add_node("coordinator", coordinator_node)
    graph.add_node("researcher", researcher_node)
    graph.add_node("analyst", analyst_node)
    graph.add_node("builder", builder_node)
    graph.add_node("reviewer", reviewer_node)
    graph.add_node("synthesizer", synthesizer_node)

    graph.add_edge(START, "planner")
    graph.add_edge("planner", "coordinator")
    graph.add_conditional_edges(
        "coordinator",
        route_from_coordinator,
        {
            "researcher": "researcher",
            "analyst": "analyst",
            "builder": "builder",
            "reviewer": "reviewer",
            END: END,
        },
    )
    graph.add_edge("researcher", "coordinator")
    graph.add_edge("analyst", "coordinator")
    graph.add_edge("builder", "coordinator")
    graph.add_conditional_edges(
        "reviewer",
        route_from_reviewer,
        {
            "coordinator": "coordinator",
            "synthesizer": "synthesizer",
            END: END,
        },
    )
    graph.add_edge("synthesizer", END)

    return graph.compile()
