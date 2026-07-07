"""
WebSocket实时推送
"""
import asyncio
import json
from datetime import datetime
from fastapi import WebSocket, WebSocketDisconnect, APIRouter
from typing import Dict, Set

router = APIRouter()


class ConnectionManager:
    """WebSocket连接管理器"""

    def __init__(self):
        self.active_connections: Dict[str, Set[WebSocket]] = {
            "dashboard": set(),
            "bargains": set(),
            "lotteries": set(),
            "items": set(),
        }

    async def connect(self, websocket: WebSocket, channel: str = "dashboard"):
        await websocket.accept()
        if channel in self.active_connections:
            self.active_connections[channel].add(websocket)

    def disconnect(self, websocket: WebSocket, channel: str = "dashboard"):
        if channel in self.active_connections:
            self.active_connections[channel].discard(websocket)

    async def broadcast(self, channel: str, data: dict):
        """向指定频道广播消息"""
        if channel not in self.active_connections:
            return
        dead_connections = set()
        for connection in self.active_connections[channel]:
            try:
                await connection.send_json({
                    "channel": channel,
                    "timestamp": datetime.utcnow().isoformat(),
                    "data": data,
                })
            except Exception:
                dead_connections.add(connection)
        self.active_connections[channel] -= dead_connections

    async def broadcast_all(self, data: dict):
        """向所有频道广播"""
        for channel in self.active_connections:
            await self.broadcast(channel, data)


manager = ConnectionManager()


@router.websocket("/ws/{channel}")
async def websocket_endpoint(websocket: WebSocket, channel: str = "dashboard"):
    """WebSocket实时数据推送"""
    await manager.connect(websocket, channel)
    try:
        # 发送连接确认
        await websocket.send_json({
            "type": "connected",
            "channel": channel,
            "message": f"已连接到 {channel} 频道",
            "timestamp": datetime.utcnow().isoformat(),
        })

        while True:
            # 保持连接并处理客户端消息
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                msg = json.loads(data)
                # 处理ping/pong心跳
                if msg.get("type") == "ping":
                    await websocket.send_json({"type": "pong", "timestamp": datetime.utcnow().isoformat()})
            except asyncio.TimeoutError:
                # 发送心跳
                try:
                    await websocket.send_json({"type": "heartbeat", "timestamp": datetime.utcnow().isoformat()})
                except Exception:
                    break
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket, channel)


async def push_bargain_update(data: dict):
    """推送还价更新"""
    await manager.broadcast("bargains", data)
    await manager.broadcast("dashboard", data)


async def push_lottery_update(data: dict):
    """推送抽签更新"""
    await manager.broadcast("lotteries", data)
    await manager.broadcast("dashboard", data)


async def push_item_update(data: dict):
    """推送物品更新"""
    await manager.broadcast("items", data)
    await manager.broadcast("dashboard", data)


async def push_collection_update(data: dict):
    """推送采集更新"""
    await manager.broadcast("dashboard", {"type": "collection_update", **data})