| 库名                  | 简单作用                                                                |
| ------------------- | ------------------------------------------------------------------- |
| `fastapi`           | 后端 Web 框架，用来写接口，比如 `/login`、`/start_ride`、`/api/bikes`。             |
| `uvicorn`           | ASGI 服务器，用来把 FastAPI 项目真正跑起来。你执行的 `uvicorn main:app --reload` 就是用它。 |
| `starlette`         | FastAPI 底层依赖，负责路由、请求、响应、中间件等基础 Web 功能。FastAPI 是基于 Starlette 构建的。    |
| `pydantic`          | 数据校验和数据模型工具。比如检查前端传来的 `bike_id`、`user_id`、`password` 是否符合要求。        |
| `pydantic-core`     | Pydantic 的底层核心库，主要负责高性能数据校验。一般不用你直接操作。                              |
| `annotated-types`   | 给 Pydantic 提供更细的类型约束，比如数字范围、字符串长度等。                                 |
| `annotated-doc`     | 和类型注解、文档生成相关的小依赖，通常是 FastAPI/Pydantic 间接用到的。                        |
| `typing-extensions` | 提供新版 Python 类型提示功能的兼容包。比如有些类型语法在旧 Python 版本里需要它支持。                  |
| `typing-inspection` | 用来分析 Python 类型注解，通常被 Pydantic 间接使用。                                 |
| `anyio`             | 异步 I/O 兼容库。FastAPI 处理异步请求时会用到，比如 `async def` 接口。                    |
| `h11`               | HTTP/1.1 协议实现库，Uvicorn 处理 HTTP 请求时会用。                               |
| `click`             | 命令行工具库。Uvicorn 的命令行参数，比如 `--reload`、`--host`，底层会用它处理。               |
| `colorama`          | 让 Windows 终端支持彩色输出。比如运行日志里的颜色。                                      |
| `idna`              | 处理国际化域名编码。属于网络请求相关的底层依赖。通常不用你直接管。                                   |
| `python-dotenv`     | 读取 `.env` 配置文件，比如数据库地址、密钥、端口等环境变量。                                  |
