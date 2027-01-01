"""python -m cac.api  ->  http://127.0.0.1:8080"""
import uvicorn

if __name__ == "__main__":
    uvicorn.run("cac.api.main:app", host="127.0.0.1", port=8080, log_level="info")
