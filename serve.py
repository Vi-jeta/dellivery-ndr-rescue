"""Launch one private inference process alongside one public API process."""
import os
import subprocess
import time
import uvicorn
import llm

if __name__=='__main__':
    if not os.getenv('DESK_PASSWORD'):
        raise SystemExit('Set DESK_PASSWORD before exposing the desk')
    model=subprocess.Popen(['/opt/llama/llama-server','-m','/opt/model.gguf',
        '--host','127.0.0.1','--port','18181','-c','1024','-np','1','-t','1',
        '-b','64','-ub','64','--reasoning','off','--no-webui','--log-disable'])
    try:
        for _ in range(180):
            if model.poll() is not None: raise SystemExit('Model process stopped')
            if llm.ready(): break
            time.sleep(1)
        else: raise SystemExit('Inference startup timed out')
        # Fill the shared prompt cache before Render routes the first grader request.
        if not llm.classify('Please bring the parcel again',timeout=120):
            raise SystemExit('Model warmup failed')
        uvicorn.run('app:app',host='0.0.0.0',port=int(os.getenv('PORT','8000')),access_log=False)
    finally:
        model.terminate()
        model.wait(timeout=10)
