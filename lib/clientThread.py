import threading
import socket
import queue
import os
import logging

# Import or define required classes and functions
from lib.protocol import Operation, create_ready_packet, parse_packet, MessageType, StartMessage

class ClientThread(threading.Thread):
    def __init__(self, client_addr, sock, storage_dir, q):
        super().__init__()
        self.client_addr = client_addr
        self.sock = sock
        self.running = True
        self.storage_dir = storage_dir
        self.message_queue = q
        self.logger = logging.getLogger(__name__)

    def run(self):
        while self.running:
            try:
                message = self.message_queue.get(timeout=1)
                self.logger.info(f"[{self.client_addr}] Message received: {message}")
                self._handle_msg(message)
                self.stop()
            except queue.Empty:
                continue
            except Exception as e:   
                self.logger.error(f"[{self.client_addr}] Exception: {e}", exc_info=True)
                continue

    def stop(self):
        self.running = False

    def _send_ready(self, start_msg):
        accepted_chunk = start_msg.chunk_size
        accepted_wnd = start_msg.wnd_size

        ready_packet = create_ready_packet(
            protocol = self.protocol,
            accepted_chunk = accepted_chunk,
            accepted_wnd = accepted_wnd,
            file_size = self.file_size
        )
        self.sock.sendto(ready_packet, self.client_addr)
        self.logger.info(f"[{self.client_addr}] READY packet sent")
    
    def _handle_msg(self, data):
        header, payload = parse_packet(data)
        if header.type == MessageType.START:
            self.logger.info(f"[{self.client_addr}] START message received")
            self._handle_start_msg(header, payload)
        elif header.type == MessageType.DATA:
            self._handle_data_msg(header, payload)
        elif header.type == MessageType.ACK:
            self._handle_ack_msg(header, payload)
        elif header.type == MessageType.ERROR:
            self._handle_error_msg(header, payload)
        else:
            self.logger.warning(f"[{self.client_addr}] Unknown message type: {header.type}")
            

    def _handle_start_msg(self, header, payload):
        start_msg = StartMessage.unpack(payload)
        self.operation = start_msg.operation
        self.protocol = header.protocol
        if start_msg.operation == Operation.UPLOAD:
            self.file_size = start_msg.file_size
        else:
            path = self.storage_dir + "/" + start_msg.filename.decode()
            if not os.path.exists(path):
                raise Exception("File not found")
            self.file_size = os.path.getsize(path)
        self._send_ready(start_msg)

    def _handle_data_msg(self, header, payload):
        pass  # TODO: Implement data message handling

    def _handle_ack_msg(self, header, payload):
        pass  # TODO: Implement ACK message handling

    def _handle_error_msg(self, header, payload):
        pass  # TODO: Implement ERROR message handling
