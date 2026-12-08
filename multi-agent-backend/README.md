# 多智能体任务编排后端系统

基于 FastAPI 的多智能体任务编排后端。接收任务后，经规划、执行、汇总三个智能体顺序处理，全程记录执行轨迹（trace），任务状态用状态机管理，持久化到 SQLite，支持 run_id 级证据链回溯。

## 技术栈

- Python 3.11
- FastAPI（接口框架 + 自动类型校验 + OpenAPI 文档）
- uvicorn（ASGI 服务器）
- SQLite（持久化，Python 内置 sqlite3）

## 架构

```
浏览器 → uvicorn → FastAPI 接口层 → orchestrate 编排（状态机）→ 三个智能体顺序链 → SQLite
```

三个智能体（顺序执行，前一步输出是后一步输入）：
- **planner 规划**：接收任务，拆成执行步骤
- **executor 执行**：按计划执行（规则模拟，为接入大模型预留扩展点）
- **reporter 汇总**：整理成报告

状态机：`queued → running → complete`

数据表：
- `tasks`：id, task, status, created_at
- `traces`：id, run_id, agent, output

## 运行

```bash
# 1. 创建并激活 conda 环境
conda create -n multi-agent python=3.11
conda activate multi-agent

# 2. 安装依赖
pip install fastapi "uvicorn[standard]"

# 3. 启动服务
uvicorn main:app --reload
```

## 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/` | 根路径，返回 hello |
| GET | `/run?task=分析杭州林业数据` | 触发一次编排，返回 run_id 和报告 |
| GET | `/runs/{run_id}` | 用 run_id 回查任务状态和完整 trace |
| GET | `/docs` | FastAPI 自动生成的接口文档 |

## 示例

触发一次编排：
```
GET http://localhost:8000/run?task=分析杭州草地数据
```
返回：
```json
{
  "run_id": 1,
  "task": "分析杭州草地数据",
  "status": "complete",
  "final_report": {"task": "分析杭州草地数据", "report": "...", "steps": [...]}
}
```

回查执行轨迹：
```
GET http://localhost:8000/runs/1
```
返回任务状态、创建时间和三步智能体的完整 trace。

## 设计要点

- **顺序编排**：智能体有数据依赖，顺序执行简单可控
- **trace 全程留痕**：每步存入数据库，run_id 串起证据链
- **状态机可观测**：任务状态随时可查，异常可见
- **为接大模型预留**：智能体是独立函数，可替换为调大模型 API，其他不用改
