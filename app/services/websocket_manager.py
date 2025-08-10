"""
WebSocket Connection Manager
Manages real-time WebSocket connections and broadcasting
"""

import asyncio
import json
import logging
from datetime import datetime
from typing import Dict, List, Set, Any, Optional
from fastapi import WebSocket, WebSocketDisconnect
from collections import defaultdict

logger = logging.getLogger("longorshort.websocket")

class WebSocketManager:
    """
    Manages WebSocket connections and message broadcasting
    """
    
    def __init__(self):
        # Dictionary mapping channel_id -> List[WebSocket]
        self.connections: Dict[str, List[WebSocket]] = defaultdict(list)
        
        # Set of all active connections for quick cleanup
        self.active_connections: Set[WebSocket] = set()
        
        # Connection metadata
        self.connection_metadata: Dict[WebSocket, Dict[str, Any]] = {}
        
        # Message queue for reliable delivery
        self.message_queue: Dict[str, List[Dict]] = defaultdict(list)
        
        # Statistics
        self.stats = {
            "total_connections": 0,
            "active_connections": 0,
            "messages_sent": 0,
            "messages_failed": 0,
            "channels": 0
        }
    
    async def connect(self, websocket: WebSocket, channel_id: str, metadata: Optional[Dict] = None):
        """
        Accept WebSocket connection and add to channel
        """
        try:
            await websocket.accept()
            
            # Add to channel
            self.connections[channel_id].append(websocket)
            self.active_connections.add(websocket)
            
            # Store metadata
            self.connection_metadata[websocket] = {
                "channel_id": channel_id,
                "connected_at": datetime.utcnow(),
                "metadata": metadata or {}
            }
            
            # Update statistics
            self.stats["total_connections"] += 1
            self.stats["active_connections"] = len(self.active_connections)
            self.stats["channels"] = len(self.connections)
            
            logger.info(f"🔌 WebSocket connected to channel '{channel_id}'. Total active: {self.stats['active_connections']}")
            
            # Send welcome message
            await self.send_to_connection(websocket, {
                "type": "connection",
                "status": "connected",
                "channel": channel_id,
                "timestamp": datetime.utcnow().isoformat(),
                "message": f"Connected to {channel_id}"
            })
            
        except Exception as e:
            logger.error(f"❌ WebSocket connection failed: {e}")
            raise
    
    async def disconnect(self, websocket: WebSocket, channel_id: str):
        """
        Remove WebSocket connection from channel
        """
        try:
            # Remove from channel
            if channel_id in self.connections:
                if websocket in self.connections[channel_id]:
                    self.connections[channel_id].remove(websocket)
                
                # Clean up empty channels
                if not self.connections[channel_id]:
                    del self.connections[channel_id]
            
            # Remove from active connections
            self.active_connections.discard(websocket)
            
            # Remove metadata
            self.connection_metadata.pop(websocket, None)
            
            # Update statistics
            self.stats["active_connections"] = len(self.active_connections)
            self.stats["channels"] = len(self.connections)
            
            logger.info(f"📤 WebSocket disconnected from channel '{channel_id}'. Total active: {self.stats['active_connections']}")
            
        except Exception as e:
            logger.error(f"❌ WebSocket disconnect error: {e}")
    
    async def disconnect_all(self):
        """
        Disconnect all WebSocket connections
        """
        logger.info("🛑 Disconnecting all WebSocket connections...")
        
        disconnection_tasks = []
        for websocket in list(self.active_connections):
            try:
                await websocket.close()
            except:
                pass  # Connection might already be closed
        
        # Clear all data structures
        self.connections.clear()
        self.active_connections.clear()
        self.connection_metadata.clear()
        self.message_queue.clear()
        
        # Reset statistics
        self.stats["active_connections"] = 0
        self.stats["channels"] = 0
        
        logger.info("✅ All WebSocket connections disconnected")
    
    async def send_to_connection(self, websocket: WebSocket, message: Dict):
        """
        Send message to a specific WebSocket connection
        """
        try:
            if websocket in self.active_connections:
                message_json = json.dumps(message, default=str)
                await websocket.send_text(message_json)
                self.stats["messages_sent"] += 1
                return True
            else:
                logger.warning("⚠️ Attempted to send to inactive connection")
                return False
                
        except WebSocketDisconnect:
            logger.info("📤 WebSocket disconnected during send")
            await self._handle_disconnect(websocket)
            return False
        except Exception as e:
            logger.error(f"❌ Failed to send WebSocket message: {e}")
            self.stats["messages_failed"] += 1
            await self._handle_disconnect(websocket)
            return False
    
    async def broadcast_to_channel(self, channel_id: str, message: Dict):
        """
        Broadcast message to all connections in a channel
        """
        if channel_id not in self.connections:
            logger.warning(f"⚠️ Attempted to broadcast to non-existent channel: {channel_id}")
            return 0
        
        connections = self.connections[channel_id].copy()  # Copy to avoid modification during iteration
        successful_sends = 0
        failed_connections = []
        
        # Add timestamp to message
        message["timestamp"] = datetime.utcnow().isoformat()
        
        # Send to all connections in parallel
        send_tasks = []
        for websocket in connections:
            send_tasks.append(self.send_to_connection(websocket, message))
        
        # Wait for all sends to complete
        results = await asyncio.gather(*send_tasks, return_exceptions=True)
        
        # Count successful sends
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                failed_connections.append(connections[i])
                logger.error(f"❌ Failed to send to connection: {result}")
            elif result:
                successful_sends += 1
        
        # Clean up failed connections
        for websocket in failed_connections:
            await self._handle_disconnect(websocket)
        
        if successful_sends > 0:
            logger.debug(f"📡 Broadcast to {channel_id}: {successful_sends}/{len(connections)} successful")
        
        return successful_sends
    
    async def broadcast_to_all(self, message: Dict):
        """
        Broadcast message to all active connections
        """
        total_sent = 0
        for channel_id in list(self.connections.keys()):
            sent = await self.broadcast_to_channel(channel_id, message.copy())
            total_sent += sent
        
        logger.debug(f"📡 Global broadcast: {total_sent} messages sent")
        return total_sent
    
    async def _handle_disconnect(self, websocket: WebSocket):
        """
        Handle disconnected WebSocket (internal method)
        """
        # Find and remove from all channels
        for channel_id, connections in list(self.connections.items()):
            if websocket in connections:
                await self.disconnect(websocket, channel_id)
                break
    
    def get_connection_count(self) -> int:
        """
        Get total number of active connections
        """
        return len(self.active_connections)
    
    def get_channel_count(self) -> int:
        """
        Get number of active channels
        """
        return len(self.connections)
    
    def get_connections_by_channel(self, channel_id: str) -> int:
        """
        Get number of connections in a specific channel
        """
        return len(self.connections.get(channel_id, []))
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get WebSocket statistics
        """
        channel_stats = {}
        for channel_id, connections in self.connections.items():
            channel_stats[channel_id] = len(connections)
        
        return {
            **self.stats,
            "channel_connections": channel_stats,
            "timestamp": datetime.utcnow().isoformat()
        }
    
    async def send_heartbeat(self):
        """
        Send heartbeat to all connections to keep them alive
        """
        heartbeat_message = {
            "type": "heartbeat",
            "timestamp": datetime.utcnow().isoformat(),
            "server_time": datetime.utcnow().timestamp()
        }
        
        total_sent = await self.broadcast_to_all(heartbeat_message)
        logger.debug(f"💓 Heartbeat sent to {total_sent} connections")
        
        return total_sent
    
    async def start_heartbeat_task(self, interval: int = 30):
        """
        Start periodic heartbeat task
        """
        async def heartbeat_loop():
            while True:
                try:
                    await asyncio.sleep(interval)
                    await self.send_heartbeat()
                except asyncio.CancelledError:
                    logger.info("❤️ Heartbeat task cancelled")
                    break
                except Exception as e:
                    logger.error(f"❌ Heartbeat error: {e}")
        
        # Start heartbeat task
        heartbeat_task = asyncio.create_task(heartbeat_loop())
        logger.info(f"❤️ WebSocket heartbeat started (interval: {interval}s)")
        
        return heartbeat_task
