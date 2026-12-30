"""PR 門檻測試樣本：觸發靜態掃描命令注入偵測，不會被執行。"""

import subprocess
from flask import Flask, request

app = Flask(__name__)


@app.route("/probe")
def probe() -> str:
    user_arg = request.args.get("arg", "")
    subprocess.run("echo " + user_arg, shell=True, check=False)
    return "ok"
