"""
Async TCP Server Module (Task 3)

This module implements the asynchronous TCP server for KV-Cache.

Students must implement:
- handle_client(): Handle a single client connection
- start(): Start the server and accept connections

Key asyncio concepts needed:
- asyncio.start_server(): Create a TCP server
- StreamReader.readline(): Read a line from client
- StreamWriter.write() / drain(): Send data to client
- Proper connection cleanup with writer.close() / wait_closed()
"""
import os

import asyncio
import logging
from asyncio import StreamReader, StreamWriter
from typing import Optional
import hashlib

from ..cache.store import KVStore
from ..config.settings import settings
from ..protocol.commands import CommandType, Response
from ..protocol.parser import ProtocolParser
from ..protocol.commands import ResponseStatus

# Configure logging
logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


NUM_SHARDS = 3
# shard -> primary node
SHARD_TO_PRIMARY = {
    0: 0,
    1: 1,
    2: 2,
}

# shard -> replica node
SHARD_TO_REPLICA = {
    0: 2,
    1: 0,
    2: 1,
}

# Node ID -> (host, port)
CLUSTER_NODES = {
    0: ("node1", 7171),
    1: ("node2", 7171),
    2: ("node3", 7171),
}

class KVServer:
    """
    Asynchronous TCP server for the KV-Cache service.

    This server handles multiple concurrent clients using asyncio.
    Each client connection is handled in a separate coroutine,
    allowing for high concurrency without threading.

    Features:
    - Non-blocking I/O with asyncio
    - Persistent connections (multiple commands per connection)
    - Graceful error handling and connection cleanup
    - Shared KVStore across all connections

    Usage:
        server = KVServer(host='0.0.0.0', port=7171)
        await server.start()  # Runs forever

    Attributes:
        host: Server bind address (e.g., '0.0.0.0')
        port: Server port number (e.g., 7171)
        store: The KVStore instance shared by all connections
        parser: The ProtocolParser for parsing commands
        node_id:
    """

    def __init__(
            self,
            host: str = None,
            port: int = None,
            store: KVStore = None,
            node_id: int = None
    ):
        """
        Initialize the server.

        Args:
            host: Bind address (default from settings)
            port: Port number (default from settings)
            store: KVStore instance (creates new one if not provided)
        """
        self.host = host if host is not None else settings.HOST
        self.port = port if port is not None else settings.PORT
        self.store = store if store is not None else KVStore()
        self.parser = ProtocolParser()
        if node_id is not None:
            self.node_id = int(node_id)  # Force to int
        else:
            self.node_id = int(os.getenv("NODE_ID", 0))
        logger.info(f"KVServer initialized: node_id={self.node_id} (type: {type(self.node_id)})")

        # Server state
        self._server: Optional[asyncio.Server] = None
        self._running = False
        self._connection_count = 0
        self._total_requests = 0

    def _get_shard(self, key: str) -> int:
        """
        Determine which shard a key belongs to.
        """
        digest = hashlib.md5(key.encode()).hexdigest()
        return int(digest, 16) % NUM_SHARDS

    async def _forward_request(self, raw_command: str, target_node: int) -> str:
        host, port = CLUSTER_NODES[target_node]

        try:
            # Add timeout to prevent hanging forever
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port),
                timeout=2.0
            )

            writer.write((raw_command + "\n").encode())
            await writer.drain()

            # Add timeout to readline too
            response = await asyncio.wait_for(reader.readline(), timeout=2.0)
            return response.decode()

        except asyncio.TimeoutError:
            logger.error(f"Forwarding to node {target_node} timed out")
            return "ERR timeout\n"
        except OSError as e:
            logger.error(f"Forwarding failed to node {target_node}: {e}")
            return "ERR node unreachable\n"
        except Exception as e:
            logger.error(f"Unexpected error forwarding to node {target_node}: {e}")
            return "ERR internal error\n"
        finally:
            try:
                writer.close()
                await writer.wait_closed()
            except Exception as e:
                logger.debug(f"Error closing forwarding connection: {e}")

    async def _replicate_write(self, raw_command: str, shard_id: int):
        """Replicate write to replica node."""
        replica_node = SHARD_TO_REPLICA[shard_id]

        if replica_node == self.node_id:
            logger.debug(f"Skipping self-replication for shard {shard_id}")
            return

        # ensure we don't double-mark replica writes
        if "__replica__" in raw_command:
            replica_command = raw_command
        else:
            replica_command = f"{raw_command} __replica__"

        logger.debug(f"Replicating to node {replica_node}: {raw_command}")
        
        try:
            response = await self._forward_request(replica_command, replica_node)
            
            #check for successful responses (be more lenient)
            if response.startswith("OK") or response.startswith("STORED") or response.startswith("DELETED"):
                logger.debug(f"Successfully replicated to node {replica_node}")
            else:
                logger.error(
                    f"Replication to node {replica_node} failed for shard {shard_id}. "
                    f"Response: {response.strip()}"
                )
        except Exception as e:
            # don't let replication failures block the client response
            logger.error(f"Replication exception for node {replica_node}: {e}")

    async def handle_client(
            self,
            reader: StreamReader,
            writer: StreamWriter
    ) -> None:
        """
        Handle a single client connection.

        This coroutine is called for each new client connection.
        It reads commands from the client, processes them, and sends
        responses until the client disconnects or sends QUIT.

        Args:
            reader: StreamReader for reading from the client
            writer: StreamWriter for writing to the client

        Protocol flow:
            1. Read a line (command) from the client
            2. Parse the command using ProtocolParser
            3. Execute the command on the KVStore
            4. Format and send the response
            5. Repeat until QUIT or client disconnects

        Implementation requirements:
        - Get client address for logging (writer.get_extra_info('peername'))
        - Loop reading lines until empty data (disconnect) or QUIT
        - Handle decode errors gracefully
        - Always close the writer in a finally block
        - Handle ConnectionResetError and other exceptions
        """
        # === TODO START: Implement handle_client ===
        # raise NotImplementedError("TODO: Implement this method")\

        # get client address (for logging)
        addr = writer.get_extra_info('peername')
        logger.info(f"Client connected: {addr}")
        self._connection_count += 1

        try:
            while True:
                # read one line from client
                data = await reader.readline()

                #if there is no data, client disconnected
                if not data:
                    break
                try:
                    text = data.decode().strip()
                except Exception as e:
                    logger.warning(f"Failed to decode data from {addr}: {e}")
                    continue

                # Check for replica marker AFTER successful decode
                is_replica_write = "__replica__" in text

                # parse the command and 
                # remove internal marker before parsing
                clean_text = text.replace("__replica__", "").strip()
                command = self.parser.parse_request(clean_text)

                # replica writes bypass routing completely
                if is_replica_write:
                    # Verify this node is actually the replica for this shard
                    if command.key:
                        shard_id = self._get_shard(command.key)
                        expected_replica = SHARD_TO_REPLICA[shard_id]
                        
                        if expected_replica != self.node_id:
                            logger.warning(f"Received replica write for shard {shard_id} but this node is not the replica")
                            response = Response.error("wrong replica node")
                        else:
                            response = self._execute_command(command)
                    else:
                        response = self._execute_command(command)
                    
                    result = self.parser.format_response(response)
                    writer.write(result.encode())
                    await writer.drain()
                    continue


                # if the commadn is QUIT , 
                if command.type == CommandType.QUIT:
                    break
                
                # Commands without keys (safety)
                if not command.key:
                    response = self._execute_command(command)
                    result = self.parser.format_response(response)
                    writer.write(result.encode())
                    await writer.drain()
                    continue
                # shardign logic
                
                shard_id = self._get_shard(command.key)
                primary_node = SHARD_TO_PRIMARY[shard_id]
                logger.info(f"DEBUG: self.node_id={self.node_id} (type: {type(self.node_id)})")
                logger.info(f"DEBUG: primary_node={primary_node} (type: {type(primary_node)})")
                logger.info(f"DEBUG: Comparison: {primary_node} != {self.node_id} = {primary_node != self.node_id}")


                logger.info(f"Key '{command.key}' -> shard {shard_id} -> primary node {primary_node}")

                # if this node does NOT own the shard, forward request
                if primary_node != self.node_id:
                    logger.info(f"FORWARDING to node {primary_node}")
                    forwarded_response = await self._forward_request(clean_text, primary_node)
                    writer.write(forwarded_response.encode())
                    await writer.drain()
                    continue

                else:
                    logger.info(f"EXECUTING locally (I am primary for shard {shard_id})")

                    # this is primary execution
                    response = self._execute_command(command)

                    #create replica
                    if (
                        command.type in (CommandType.PUT, CommandType.DELETE)
                        and not is_replica_write
                    ):
                        try:
                            await self._replicate_write(clean_text, shard_id)
                        except Exception as e:
                            # Log but don't fail - primary write succeeded
                            logger.error(f"Replication failed (primary write succeeded): {e}")

                    # format and then send response
                    result = self.parser.format_response(response)
                    writer.write(result.encode()) #put data into buffer
                    await writer.drain() #wait until buffer is flushed (i.e actually sent)


                    self._total_requests += 1

        except ConnectionResetError:
            logger.info(f"Client disconnected: {addr}")

        finally:
            # close the connection
            writer.close()
            await writer.wait_closed()
            logger.info(f"Connection closed: {addr}")

        # === TODO END ===

    def _execute_command(self, command) -> Response:
        """
        Execute a parsed command on the store.

        This is a helper method that routes commands to the appropriate
        KVStore method and returns the formatted response.

        Args:
            command: The Command object to execute

        Returns:
            Response object with the result
        """
        # === TODO START: Implement _execute_command ===
        # raise NotImplementedError("TODO: Implement this method")
 

        #checking , cause may have invalid commands 
        if not command.is_valid:
            return Response.error("invalid command")

        # Execute each command using the store functions made in Task 1
        # PUT
        if command.type == CommandType.PUT:
            self.store.put(command.key, command.value, command.ttl)
            return Response.stored()
    
        # GET
        if command.type == CommandType.GET:
            value = self.store.get(command.key)
            if value is None:
                return Response.key_not_found()
            return Response.value_response(value)

        #  DELETE
        if command.type == CommandType.DELETE:
            success = self.store.delete(command.key)
            if not success:
                return Response.key_not_found()
            return Response.deleted()



        #  EXISTS
        if command.type == CommandType.EXISTS:
            exists = self.store.exists(command.key)
            return Response.exists_response(exists)

        # for any unknown command
        return Response.error("invalid command")
    
        # === TODO END ===

    async def start(self) -> None:
        """
        Start the server and begin accepting connections.

        This method creates the asyncio server and runs forever
        (or until cancelled). It should be called from asyncio.run()
        or within an existing event loop.

        Implementation:
        - Use asyncio.start_server() with self.handle_client as callback
        - Log the server address when started
        - Use server.serve_forever() to run indefinitely

        Example:
            server = KVServer(port=7171)
            asyncio.run(server.start())
        """
        # === TODO START: Implement start ===
        # raise NotImplementedError("TODO: Implement this method")
        # Create the TCP server
        self._server = await asyncio.start_server(self.handle_client,self.host,self.port)

        self._running = True
        addr = self._server.sockets[0].getsockname()
        logger.info(f"Server started on {addr}") # log

        # Run forever
        async with self._server:
            await self._server.serve_forever()

        # === TODO END ===

    async def stop(self) -> None:
        """
        Stop the server gracefully.

        Closes the server and waits for it to fully shut down.
        """
        # === TODO START: Implement stop ===
        # raise NotImplementedError("TODO: Implement this method")
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
            self._running = False
            logger.info("Server stopped")
        # === TODO END ===

    def is_running(self) -> bool:
        """Check if the server is currently running."""
        return self._running

    def get_stats(self) -> dict:
        """
        Get server statistics.

        Returns:
            Dictionary with server stats including connection counts,
            request counts, and store statistics.
        """
        return {
            "running": self._running,
            "host": self.host,
            "port": self.port,
            "total_connections": self._connection_count,
            "total_requests": self._total_requests,
            "store_stats": self.store.get_stats(),
        }


async def run_server(host: str = None, port: int = None) -> None:
    """
    Convenience function to create and run the server.

    Args:
        host: Bind address (default from settings)
        port: Port number (default from settings)

    Usage:
        asyncio.run(run_server(port=7171))
    """
    server = KVServer(host=host, port=port)

    try:
        await server.start()
    except asyncio.CancelledError:
        logger.info("Server shutdown requested")
    finally:
        await server.stop()
