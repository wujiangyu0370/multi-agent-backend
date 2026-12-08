from fastapi import FastAPI
import sqlite3
import time
import json

app = FastAPI()


# ==========================================
# 数据库初始化
# ==========================================

def get_db():
    """每次操作拿一个数据库连接"""
    conn = sqlite3.connect("backend.db")
    conn.row_factory = sqlite3.Row  # 让查询结果能按字段名取值，不靠位置
    return conn


def init_db():
    """启动时建表（表已存在就跳过）"""
    conn = get_db()
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS traces (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        run_id INTEGER NOT NULL,
        agent TEXT NOT NULL,
        output TEXT NOT NULL,
        FOREIGN KEY (run_id) REFERENCES tasks(id)
    );
    """)
    conn.commit()
    conn.close()


# 服务启动时初始化数据库
init_db()


# ==========================================
# 三个智能体（规则模拟，不接大模型）
# ==========================================

def planner(task: str) -> dict:
    """规划智能体：接收任务，拆成执行步骤"""
    return {"task": task, "steps": ["解析需求", "匹配数据", "生成结果"]}


def executor(plan: dict) -> dict:
    """执行智能体：按计划执行（这里用规则模拟）"""
    return {"task": plan["task"], "executed_steps": plan["steps"], "data": "模拟数据结果"}


def reporter(result: dict) -> dict:
    """汇总智能体：把结果整理成报告"""
    return {
        "task": result["task"],
        "report": f"任务「{result['task']}」已完成，执行了 {len(result['executed_steps'])} 个步骤",
        "steps": result["executed_steps"],
    }


# ==========================================
# 编排（带持久化 + 状态机）
# ==========================================

def orchestrate(task: str) -> dict:
    conn = get_db()

    # 1. 创建任务记录，状态 = queued
    cursor = conn.execute(
        "INSERT INTO tasks (task, status, created_at) VALUES (?, ?, ?)",
        (task, "queued", time.strftime("%Y-%m-%d %H:%M:%S")),
    )
    run_id = cursor.lastrowid  # 拿到自增 id，这就是这次运行的唯一标识
    conn.commit()

    # 2. 状态流转：queued -> running
    conn.execute("UPDATE tasks SET status = ? WHERE id = ?", ("running", run_id))
    conn.commit()

    # 3. 依次执行智能体，每步存进 traces 表
    plan = planner(task)
    conn.execute(
        "INSERT INTO traces (run_id, agent, output) VALUES (?, ?, ?)",
        (run_id, "planner", json.dumps(plan, ensure_ascii=False)),
    )

    result = executor(plan)
    conn.execute(
        "INSERT INTO traces (run_id, agent, output) VALUES (?, ?, ?)",
        (run_id, "executor", json.dumps(result, ensure_ascii=False)),
    )

    report = reporter(result)
    conn.execute(
        "INSERT INTO traces (run_id, agent, output) VALUES (?, ?, ?)",
        (run_id, "reporter", json.dumps(report, ensure_ascii=False)),
    )
    conn.commit()

    # 4. 状态流转：running -> complete
    conn.execute("UPDATE tasks SET status = ? WHERE id = ?", ("complete", run_id))
    conn.commit()
    conn.close()

    return {"run_id": run_id, "task": task, "status": "complete", "final_report": report}


# ==========================================
# 接口
# ==========================================

@app.get("/")
def root():
    return {"message": "hello, backend"}


@app.get("/run")
def run(task: str = "分析杭州林业数据"):
    """触发一次编排，返回 run_id"""
    return orchestrate(task)


@app.get("/runs/{run_id}")
def get_run(run_id: int):
    """用 run_id 回查任务和它的完整 trace"""
    conn = get_db()
    task_row = conn.execute("SELECT * FROM tasks WHERE id = ?", (run_id,)).fetchone()
    traces = conn.execute("SELECT * FROM traces WHERE run_id = ?", (run_id,)).fetchall()
    conn.close()

    if task_row is None:
        return {"error": "run not found"}

    return {
        "run_id": run_id,
        "task": task_row["task"],
        "status": task_row["status"],
        "created_at": task_row["created_at"],
        "traces": [
            {"agent": t["agent"], "output": json.loads(t["output"])}
            for t in traces
        ],
    }
