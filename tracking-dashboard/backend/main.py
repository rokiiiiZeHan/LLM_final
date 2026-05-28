from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware #浏览器跨域请求

app = FastAPI(title = "LLM Tracking Dashboard API")#创建FastAPI应用实例，并设置标题为"LLM Tracking Dashboard API"

# 允许跨域请求
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有来源
    allow_credentials=True,#允许携带cookie
    allow_methods=["*"],#允许所有HTTP方法
    allow_headers=["*"],#允许所有HTTP头

)

@app.get("/api/health")#定义一个GET请求的路由，路径为"/api/health"
def health_check():
    return{
        "status": "ok",
        "message": "LLM Tracking Dashboard API is running"
    }