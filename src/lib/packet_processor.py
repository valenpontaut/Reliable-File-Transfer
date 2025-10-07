#!/usr/bin/env python3
"""
Unified packet processor for both Go-Back-N and Stop-and-Wait protocols
Handles incoming packets, manages ACKs automatically, and returns ordered data


falta agregar limite de buffer
"""
import logging
from .protocol import (
  MessageType,
  Header,
  parse_packet,
  Protocol,
  ReadyMessage,
  create_ready_ack_packet
)


class PacketProcessor:
    """
    Unified packet processor that handles ACK logic and returns ordered data
    Supports both Go-Back-N and Stop-and-Wait protocols
    """

    def __init__(self, socket_conn, dest_addr, protocol_type, log=False):
        self.dest_addr = dest_addr
        self.socket = socket_conn
        self.protocol_type = protocol_type
        self.logger = logging.getLogger(f"{__name__}.{protocol_type}")
        self.log = log
        self.expected_seq_num = 0
        self.received_buffer = {}  # seq_num -> data (for out-of-order packets)

    def process_packet(self, packet):
        """
        Process a received packet and return a list of completed data chunks
        """
        try:
            header, payload = parse_packet(packet)
            if header.type == MessageType.READY:
                ready_msg = ReadyMessage.unpack(payload)
                self.chunk = ready_msg.accepted_chunk
                self.wnd = ready_msg.accepted_wnd
                self.file_size = ready_msg.file_size

                self.logger.debug(
                    f"READY retransmission received: chunk={self.chunk}, "
                    f"wnd={self.wnd}, file_size={self.file_size}"
                )

                ready_ack_packet = create_ready_ack_packet(header.protocol)
                self.socket.sendto(ready_ack_packet, self.dest_addr)
                self.logger.debug(f"READY_ACK re-sent to "
                                  f"server {self.dest_addr}")
                return []
            elif header.type != MessageType.DATA:
                self.logger.debug(f"Ignoring packet: type={header.type}")
                return []

            seq_num = header.seq
            self.logger.debug(
                f"Processing DATA packet seq={seq_num}, "
                f"expected={self.expected_seq_num}"
            )
            if self.log:
                self.logger.info(f"Data received seq={seq_num}")

            if seq_num == self.expected_seq_num:
                return self._handle_in_order_packet(payload)

            elif seq_num > self.expected_seq_num:
                if self.protocol_type == Protocol.GO_BACK_N:
                    self._handle_out_of_order_packet(seq_num, payload)
                self._send_ack(self.expected_seq_num)
                return []

            else:
                self.logger.debug(f"Received duplicate/old "
                                  f"packet seq={seq_num}")
                self._send_ack(self.expected_seq_num)
                return []

        except Exception as e:
            self.logger.error(f"Error processing packet: {e}")
            return []

    def _handle_in_order_packet(self, payload):
        ready_data = []

        ready_data.append(payload)
        self.expected_seq_num += 1

        while self.expected_seq_num in self.received_buffer:
            buffered_payload = self.received_buffer.pop(self.expected_seq_num)
            ready_data.append(buffered_payload)
            self.expected_seq_num += 1

        self._send_ack(self.expected_seq_num)

        self.logger.debug(
            f"Processed {len(ready_data)} packets, "
            f"new expected_seq={self.expected_seq_num}"
        )
        return ready_data

    def _handle_out_of_order_packet(self, seq_num, payload):
        """Buffer out-of-order packet (only used in Go-Back-N)"""
        if seq_num not in self.received_buffer:
            self.received_buffer[seq_num] = payload
            self.logger.debug(f"Buffered out-of-order packet seq={seq_num}")
        else:
            self.logger.debug(f"Duplicate out-of-order packet seq={seq_num}")

    def _send_ack(self, ack_num):
        try:
            header = Header(
                msg_type=MessageType.ACK,
                protocol=self.protocol_type,
                seq=0,
                ack=ack_num,
                length=0,
            )

            ack_packet = header.pack()
            self.socket.sendto(ack_packet, self.dest_addr)
            self.logger.debug(f"Sent ACK for seq={ack_num}")

        except Exception as e:
            self.logger.error(f"Error sending ACK: {e}")

    def send_end(self):
        try:
            header = Header(
                msg_type=MessageType.END,
                protocol=self.protocol_type,
                seq=0,
                ack=0,
                length=0,
            )

            end_packet = header.pack()
            self.socket.sendto(end_packet, self.dest_addr)
            self.logger.debug("Sent END packet")

        except Exception as e:
            self.logger.error(f"Error sending END: {e}")

    def handle_closure(self, packet):
        header, _ = parse_packet(packet)
        if header.type != MessageType.END_ACK:
            self.logger.debug(
                f"Ignoring packet after completion of file: type={header.type}"
            )
            return False
        else:
            self.logger.debug(f"Received END ACK for "
                              f"closure from {self.dest_addr}")
            return True
