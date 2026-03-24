# -*- coding: utf-8 -*-
"""
企业微信日程助手 - Vercel Serverless 版本
接收用户发送的日程消息，更新日程文件并发送确认
"""

from flask import Flask, request, Response
import hashlib
import requests
import os

app = Flask(__name__)

# ============ 企业微信配置 ============
CORP_ID = "wwa3b3f65345ab00ce"
AGENT_ID = 1000004
SECRET = "CyBFLqv3suMiMnmFhT27t1y3A3VM8Ya5NUYGkI-MEmA"
TOKEN = "schedule_token_2026"

# 日程文件路径（Vercel 环境使用临时存储，实际使用需配合外部存储）
# 这里使用一个简单的方案：通过 Webhook 发送确认，日程存储在本地文件
WEBHOOK_URL = "https://qyapi.weixin.qq.com/cgi-bin/webhook/send?key=87c33d1e-7776-42c6-a2af-57db1ef93e16"

# ============ 辅助函数 ============

def get_access_token():
    """获取企业微信访问令牌"""
    url = f"https://qyapi.weixin.qq.com/cgi-bin/gettoken?corpid={CORP_ID}&corpsecret={SECRET}"
    try:
        response = requests.get(url, timeout=5)
        data = response.json()
        if data.get("errcode") == 0:
            return data["access_token"]
        else:
            print(f"获取 Token 失败：{data}")
            return None
    except Exception as e:
        print(f"请求失败：{e}")
        return None

def send_wechat_message(content):
    """发送消息到企业微信"""
    access_token = get_access_token()
    if not access_token:
        return False

    url = f"https://qyapi.weixin.qq.com/cgi-bin/message/send?access_token={access_token}"

    data = {
        "touser": "@all",
        "msgtype": "text",
        "agentid": AGENT_ID,
        "text": {
            "content": content
        },
        "safe": 0
    }

    try:
        response = requests.post(url, json=data, timeout=5)
        result = response.json()
        return result.get("errcode") == 0
    except Exception as e:
        print(f"发送消息失败：{e}")
        return False

def send_webhook_message(content):
    """通过 Webhook 发送消息（用于测试）"""
    data = {
        "msgtype": "text",
        "text": {
            "content": content
        }
    }
    try:
        response = requests.post(WEBHOOK_URL, json=data, timeout=5)
        result = response.json()
        return result.get("errcode") == 0
    except Exception as e:
        print(f"Webhook 发送失败：{e}")
        return False

def verify_signature(timestamp, nonce, echostr, signature):
    """验证企业微信签名"""
    tmp_list = [TOKEN, timestamp, nonce]
    tmp_list.sort()
    sha1 = hashlib.sha1("".join(tmp_list).encode()).hexdigest()
    return sha1 == signature

def parse_schedule_message(message):
    """解析用户发送的日程消息"""
    items = []
    lines = message.strip().split("\n")

    for line in lines:
        line = line.strip()
        if line and not line.startswith("=====") and not line.startswith("日期："):
            items.append(line)

    return items

# ============ 路由处理 ============

@app.route("/wechat/schedule", methods=["GET", "POST"])
def wechat_callback():
    """企业微信回调接口"""

    if request.method == "GET":
        # 验证配置
        timestamp = request.args.get("timestamp", "")
        nonce = request.args.get("nonce", "")
        echostr = request.args.get("echostr", "")
        signature = request.args.get("msg_signature", "")

        if verify_signature(timestamp, nonce, echostr, signature):
            print(f"验证成功：{echostr}")
            return Response(echostr, mimetype="text/plain")
        else:
            print("验证失败")
            return Response("Invalid signature", status=403, mimetype="text/plain")

    elif request.method == "POST":
        # 接收消息
        xml_data = request.data
        print(f"收到消息：{xml_data}")

        try:
            # 解析 XML
            import xml.etree.ElementTree as ET
            root = ET.fromstring(xml_data)

            msg_type = root.find("MsgType").text if root.find("MsgType") is not None else ""
            content = root.find("Content").text if root.find("Content") is not None else ""
            from_user = root.find("FromUserName").text if root.find("FromUserName") is not None else ""

            print(f"收到来自 {from_user} 的消息：{content}")

            # 解析日程内容
            items = parse_schedule_message(content)

            if items:
                # 发送确认消息（通过 Webhook 到群聊）
                reply = f"✅ 已收到日程：\n\n" + "\n".join(items[:5])
                if len(items) > 5:
                    reply += f"\n... 还有 {len(items) - 5} 项"

                send_webhook_message(reply)
            else:
                send_webhook_message("收到消息，但未识别到日程内容。\n格式示例：明天 9 点开会")

        except Exception as e:
            print(f"处理消息失败：{e}")
            send_webhook_message("处理消息失败，请稍后重试")

        return Response("success", mimetype="text/plain")

@app.route("/health", methods=["GET"])
def health_check():
    """健康检查接口"""
    return Response("OK", mimetype="text/plain")

@app.route("/", methods=["GET"])
def index():
    """首页"""
    return Response("企业微信日程助手运行中", mimetype="text/plain")

# Vercel 入口
handler = app
