import { Bot, Plus, Search, Trash2 } from "lucide-react";
import type { TaskSummary } from "../types";

interface Props {
  tasks: TaskSummary[];
  selectedTaskId: string | null;
  search: string;
  statusFilter: string;
  onSearchChange: (val: string) => void;
  onStatusFilterChange: (val: string) => void;
  onSelectTask: (taskId: string) => void;
  onDeleteTask: (taskId: string) => void;
  onNewTask: () => void;
}

export function TaskHistorySidebar({
  tasks,
  selectedTaskId,
  search,
  statusFilter,
  onSearchChange,
  onStatusFilterChange,
  onSelectTask,
  onDeleteTask,
  onNewTask,
}: Props) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <div className="brand-icon">
          <Bot size={20} />
        </div>
        <div>
          <h1>AgentFlow</h1>
          <p>Multi-Agent AI Automation</p>
        </div>
      </div>

      <button type="button" className="btn btn-primary" onClick={onNewTask}>
        <Plus size={16} />
        New Automation Task
      </button>

      <div className="sidebar-filters">
        <div style={{ position: "relative" }}>
          <Search
            size={14}
            style={{
              position: "absolute",
              left: 10,
              top: "50%",
              transform: "translateY(-50%)",
              color: "var(--text-muted)",
            }}
          />
          <input
            className="input"
            style={{ paddingLeft: 30 }}
            placeholder="Search execution history..."
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
          />
        </div>
        <select
          className="select"
          value={statusFilter}
          onChange={(e) => onStatusFilterChange(e.target.value)}
        >
          <option value="all">All statuses</option>
          <option value="running">Running</option>
          <option value="completed">Completed</option>
          <option value="failed">Failed</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      <div className="history-list">
        {tasks.length === 0 ? (
          <div style={{ fontSize: "0.8rem", color: "var(--text-muted)", padding: "10px 4px" }}>
            No tasks in execution history yet. Submit a task to launch the agent team.
          </div>
        ) : (
          tasks.map((task) => (
            <div
              key={task.id}
              className={`history-item ${selectedTaskId === task.id ? "active" : ""}`}
              onClick={() => onSelectTask(task.id)}
              role="button"
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === "Enter") onSelectTask(task.id);
              }}
            >
              <div className="history-item-top">
                <span className="history-title">{task.title}</span>
                <button
                  type="button"
                  className="icon-btn"
                  title="Delete task"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteTask(task.id);
                  }}
                >
                  <Trash2 size={14} />
                </button>
              </div>
              <div className="history-meta">
                <span className={`badge badge-${task.status}`}>{task.status}</span>
                <span>
                  {task.quality_score !== null ? `${task.quality_score}/100` : task.provider}
                </span>
              </div>
            </div>
          ))
        )}
      </div>
    </aside>
  );
}
