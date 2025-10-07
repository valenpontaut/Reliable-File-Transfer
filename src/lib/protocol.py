#!/usr/bin/env python3
"""
Protocol message structures and parsing utilities
"""
import struct
from enum import IntEnum


# Message types
class MessageType(IntEnum):
    START = 1
    READY = 2
    READY_ACK = 3
    ERROR = 4
    DATA = 5
    ACK = 6
    END = 7
    END_ACK = 8


# Protocol types
class Protocol(IntEnum):
    STOP_AND_WAIT = 0  # SW
    GO_BACK_N = 1  # GBN


# Operation types
class Operation(IntEnum):
    UPLOAD = 0
    DOWNLOAD = 1


# Error codes
class ErrorCode(IntEnum):
    INVALID_PARAMS = 1
    FILE_NOT_FOUND = 2
    UNSUPPORTED_PROT = 3
    INVALID_PACKET = 4


# Header format: type(1B) | proto(1B) | seq(4B) | ack(4B) | length(2B)
HEADER_FORMAT = "!BBIIH"
HEADER_SIZE = struct.calcsize(HEADER_FORMAT)


class Header:
    def __init__(self, msg_type, protocol, seq, ack, length):
        self.type = msg_type
        self.protocol = protocol
        self.seq = seq
        self.ack = ack
        self.length = length

    def pack(self):
        """Pack header into bytes using big-endian format"""
        return struct.pack(
            HEADER_FORMAT,
            self.type,
            self.protocol,
            self.seq,
            self.ack,
            self.length
        )

    @staticmethod
    def unpack(data):
        """Unpack header from bytes"""
        if len(data) < HEADER_SIZE:
            raise ValueError("Insufficient data for header")

        unpacked = struct.unpack(HEADER_FORMAT, data[:HEADER_SIZE])
        return Header(*unpacked)


class StartMessage:
    """START message payload: op(1B) | name_len(1B) | filename(name_len B) |
    file_size(8B) | chunk_size(2B) | wnd_size(2B)"""

    def __init__(self, operation, filename, file_size, chunk_size, wnd_size):
        self.operation = operation
        self.filename = (
            filename.encode("utf-8") if isinstance(filename, str) else filename
        )
        self.file_size = file_size
        self.chunk_size = chunk_size
        self.wnd_size = wnd_size

    def pack(self):
        """Pack START payload into bytes"""
        name_len = len(self.filename)
        format_str = f"!BB{name_len}sQHH"
        return struct.pack(
            format_str,
            self.operation,
            name_len,
            self.filename,
            self.file_size,
            self.chunk_size,
            self.wnd_size,
        )

    @staticmethod
    def unpack(data):
        """Unpack START payload from bytes"""
        if len(data) < 2:
            raise ValueError("Insufficient data for START message")

        operation, name_len = struct.unpack("!BB", data[:2])

        if len(data) < 2 + name_len + 8 + 2 + 2:
            raise ValueError("Insufficient data for complete START message")
        filename = data[2: 2 + name_len]
        remaining_data = data[2 + name_len:]

        file_size, chunk_size, wnd_size = struct.unpack(
            "!QHH",
            remaining_data[:12]
        )

        return StartMessage(
            operation,
            filename.decode("utf-8"),
            file_size,
            chunk_size,
            wnd_size
        )


class ReadyMessage:
    """READY message payload:"""
    """accepted_chunk(2B) | accepted_wnd(2B) | file_size(8B)"""

    def __init__(self, accepted_chunk, accepted_wnd, file_size):
        self.accepted_chunk = accepted_chunk
        self.accepted_wnd = accepted_wnd
        self.file_size = file_size

    def pack(self):
        """Pack READY payload into bytes"""
        return struct.pack(
            "!HHQ", self.accepted_chunk, self.accepted_wnd, self.file_size
        )

    @staticmethod
    def unpack(data):
        """Unpack READY payload from bytes"""
        if len(data) < 12:
            raise ValueError("Insufficient data for READY message")

        accepted_chunk, accepted_wnd, file_size = struct.unpack(
            "!HHQ",
            data[:12],
        )
        return ReadyMessage(accepted_chunk, accepted_wnd, file_size)


class ErrorMessage:
    """ERROR message payload: err_code(2B) | msg_len(1B) | msg(msg_len B)"""

    def __init__(self, error_code, message):
        self.error_code = error_code
        self.message = (
            message.encode("utf-8")
            if isinstance(message, str)
            else message
        )

    def pack(self):
        """Pack ERROR payload into bytes"""
        msg_len = len(self.message)
        format_str = f"!HB{msg_len}s"
        return struct.pack(format_str, self.error_code, msg_len, self.message)

    @staticmethod
    def unpack(data):
        """Unpack ERROR payload from bytes"""
        if len(data) < 3:
            raise ValueError("Insufficient data for ERROR message")

        error_code, msg_len = struct.unpack("!HB", data[:3])

        if len(data) < 3 + msg_len:
            raise ValueError("Insufficient data for complete ERROR message")

        message = data[3: 3 + msg_len].decode("utf-8")
        return ErrorMessage(error_code, message)


def create_start_packet(
        protocol,
        filename,
        file_size,
        chunk_size,
        wnd_size,
        operation
      ):
    """Create a complete START packet (header + payload)"""
    start_msg = StartMessage(
        operation,
        filename,
        file_size,
        chunk_size,
        wnd_size
      )
    payload = start_msg.pack()

    header = Header(
        msg_type=MessageType.START,
        protocol=protocol,
        seq=0,
        ack=0,
        length=len(payload)
    )

    return header.pack() + payload


def create_ready_packet(protocol, accepted_chunk, accepted_wnd, file_size):
    """Create a complete READY packet (header + payload)"""
    ready_msg = ReadyMessage(accepted_chunk, accepted_wnd, file_size)
    payload = ready_msg.pack()

    header = Header(
        msg_type=MessageType.READY,
        protocol=protocol,
        seq=0,
        ack=0,
        length=len(payload)
    )

    return header.pack() + payload


def create_error_packet(protocol, error_code, message):
    """Create a complete ERROR packet (header + payload)"""
    error_msg = ErrorMessage(error_code, message)
    payload = error_msg.pack()

    header = Header(
        msg_type=MessageType.ERROR,
        protocol=protocol,
        seq=0,
        ack=0,
        length=len(payload)
    )

    return header.pack() + payload


def create_ack_packet(protocol, ack_num):
    """Create an ACK packet"""
    header = Header(
        msg_type=MessageType.ACK,
        protocol=protocol,
        seq=0,
        ack=ack_num,
        length=0
    )

    return header.pack()


def create_ready_ack_packet(protocol):
    """Create a READY ACK packet"""
    header = Header(
        msg_type=MessageType.READY_ACK,
        protocol=protocol,
        seq=0,
        ack=0,
        length=0
    )

    return header.pack()


def create_data_packet(protocol, seq_num, data):
    """Create a DATA packet"""
    header = Header(
        msg_type=MessageType.DATA,
        protocol=protocol,
        seq=seq_num,
        ack=0,
        length=len(data),
    )

    return header.pack() + data


def create_end_packet(protocol):
    """Create an END packet"""
    header = Header(
        msg_type=MessageType.END,
        protocol=protocol,
        seq=0,
        ack=0,
        length=0
    )

    return header.pack()


def create_end_ack_packet(protocol):
    """Create an END ACK packet"""
    header = Header(
        msg_type=MessageType.END_ACK, protocol=protocol, seq=0, ack=0, length=0
    )

    return header.pack()


def parse_packet(data):
    """Parse a complete packet into header and payload"""
    header = Header.unpack(data)
    payload = data[HEADER_SIZE: HEADER_SIZE + header.length]

    if len(payload) != header.length:
        raise ValueError("Payload length mismatch")

    return header, payload
