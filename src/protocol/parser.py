"""
Protocol Parser Module (Task 2)

This module handles parsing of raw protocol commands and formatting of responses.

Students must implement:
- parse_request(): Parse a raw command string into a Command object
- format_response(): Format a Response object into a protocol string
"""

from .commands import Command, CommandType, Response
from ..config.settings import settings


class ProtocolParser:
    """
    Parser for the KV-Cache text protocol.

    Protocol Format:
        Request:  <COMMAND> [ARGS...]\n
        Response: <STATUS> [DATA]\n

    Commands:
        PUT <key> <value> [ttl]  -> OK stored
        GET <key>                -> OK <value> | ERROR key not found
        DELETE <key>             -> OK deleted | ERROR key not found
        EXISTS <key>             -> OK 1 | OK 0
        QUIT                     -> (connection closed)

    Constraints:
        - Keys: max 256 characters, no whitespace
        - Values: max 256 characters, no whitespace
        - TTL: non-negative integer (0 = no expiration)
    """

    def __init__(self):
        """Initialize the parser with constraints from settings."""
        self.max_key_length = settings.MAX_KEY_LENGTH
        self.max_value_length = settings.MAX_VALUE_LENGTH

    def parse_request(self, data: str) -> Command:
        """
        Parse a raw request string into a Command object.

        Args:
            data: Raw request string (may include trailing newline)

        Returns:
            Command object representing the parsed request.
            Returns Command with type=UNKNOWN for invalid/malformed requests.

        Examples:
            >>> parser = ProtocolParser()
            >>> cmd = parser.parse_request("PUT mykey myvalue 60")
            >>> cmd.type == CommandType.PUT
            True
            >>> cmd.key
            'mykey'
            >>> cmd.value
            'myvalue'
            >>> cmd.ttl
            60

        Implementation hints:
            - Strip whitespace and split the input
            - Identify the command type (case-insensitive)
            - Extract arguments based on command type
            - Validate key/value length constraints
            - Handle errors gracefully (return UNKNOWN command)
        """
        # === TODO START: Implement parse_request ===
        # raise NotImplementedError("TODO: Implement this method")

        raw = data.strip()

        if not raw:
            return Command(type=CommandType.UNKNOWN, raw=data)

        parts = raw.split()
        cmd = parts[0].upper()

        if cmd == "PUT":
            return self._parse_put(parts, raw)

        if cmd == "GET":
            return self._parse_get(parts, raw)
        if cmd == "DELETE":
            return self._parse_delete(parts, raw)

        if cmd == "EXISTS":
            return self._parse_exists(parts, raw)
        if cmd == "QUIT":
            return Command(type=CommandType.QUIT, raw=raw)

        return Command(type=CommandType.UNKNOWN, raw=raw)
    

    def _parse_put(self, parts: list, raw: str) -> Command:
        """
        Parse a PUT command.

        Format: PUT <key> <value> [ttl]

        Args:
            parts: List of command parts (already split)
            raw: Original raw command string

        Returns:
            Command object for PUT, or UNKNOWN if invalid
        """
        # === TODO START: Implement _parse_put ===
        # raise NotImplementedError("TODO: Implement this method")
         # PUT key value [ttl]
        if len(parts) != 3 and len(parts) != 4:
            return Command(type=CommandType.UNKNOWN, raw=raw)



        key = parts[1]
        value = parts[2]

        # length validation
        if len(key) > self.max_key_length:
            return Command(type=CommandType.UNKNOWN, raw=raw)
        if len(value) > self.max_value_length:
            return Command(type=CommandType.UNKNOWN, raw=raw)

        ttl = 0 # default TTL =no expiration
        if len(parts)==4:
            try:
                ttl =int(parts[3])
            except:
                return Command(type=CommandType.UNKNOWN, raw=raw)
            if ttl<0:
                return Command(type=CommandType.UNKNOWN, raw=raw)
            
        return Command(type=CommandType.PUT,key=key,value=value,ttl=ttl,raw=raw)
    
        # === TODO END ===

    def _parse_get(self, parts: list, raw: str) -> Command:
        """
        Parse a GET command.

        Format: GET <key>
        """
        # === TODO START: Implement _parse_get ===
        # raise NotImplementedError("TODO: Implement this method")

        # GET key

        if len(parts) != 2:
            return Command(type=CommandType.UNKNOWN, raw=raw)
        key =parts[1]
        if len(key)>self.max_key_length:
            return Command(type=CommandType.UNKNOWN, raw=raw)

        return Command(type=CommandType.GET, key=key, raw=raw)
        # === TODO END ===

    def _parse_delete(self, parts: list, raw: str) -> Command:
        """
        Parse a DELETE command.

        Format: DELETE <key>
        """
        # === TODO START: Implement _parse_delete ===
        # raise NotImplementedError("TODO: Implement this method")

        # DELETE must have exactly 2 parts,so lets check it first 
        if len(parts)!=2:
            return Command(type=CommandType.UNKNOWN, raw=raw)

        key=parts[1]
        if len(key)>self.max_key_length:
            return Command(type=CommandType.UNKNOWN, raw=raw)

        return Command(type=CommandType.DELETE, key=key, raw=raw)
    
        # === TODO END ===

    def _parse_exists(self, parts: list, raw: str) -> Command:
        """
        Parse an EXISTS command.

        Format: EXISTS <key>
        """
        # === TODO START: Implement _parse_exists ===
        # raise NotImplementedError("TODO: Implement this method")

        if len(parts) != 2:
            return Command(type=CommandType.UNKNOWN, raw=raw)
        key = parts[1]

        if len(key) > self.max_key_length:
            return Command(type=CommandType.UNKNOWN, raw=raw)
        return Command(type=CommandType.EXISTS, key=key, raw=raw)
        # === TODO END ===

    def format_response(self, response: Response) -> str:
        """
        Format a Response object into a protocol string.

        Args:
            response: Response object to format

        Returns:
            Formatted response string WITH trailing newline.

        Examples:
            >>> parser = ProtocolParser()
            >>> parser.format_response(Response.stored())
            'OK stored\\n'
            >>> parser.format_response(Response.value_response("hello"))
            'OK hello\\n'
            >>> parser.format_response(Response.error("key not found"))
            'ERROR key not found\\n'

        Implementation hints:
            - Format based on response status (OK or ERROR)
            - For GET responses, include the value
            - For other responses, include the message
            - Always end with newline character
        """
        # === TODO START: Implement format_response ===
        # raise NotImplementedError("TODO: Implement this method")

        if response.status == response.status.OK:
            #for GET
            if response.value is not None:
                return "OK " +response.value+"\n"
            #for others , with resposne message.
            if response.message:
                return "OK "+ response.message+"\n"
            
            return "OK\n"
        return "ERROR " +response.message+"\n"        
    
        # === TODO END ===
