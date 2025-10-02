import threading
import queue
import os
import logging
from .go_back_n_sender import GoBackNSender
from .protocol import (MessageType, parse_packet, Protocol, Operation,
                      StartMessage, ErrorCode,
                      create_ready_packet, create_error_packet)

TIMEOUT_DURATION = 1.0
CHUNK_SIZE = 1024

class ClientThread(threading.Thread):
    def __init__(self, client_addr, sock, storage_dir, q):
        super().__init__()
        self.client_addr = client_addr
        self.sock = sock
        self.running = True
        self.protocol_type = None
        self.logger = logging.getLogger(f"{__name__}.{client_addr[0]}:{client_addr[1]}")
        
        self.operation = None
        self.filename = None
        self.file_size = 0
        self.chunk_size = CHUNK_SIZE
        
        # Go-Back-N sender for file transfers
        self.gbn_sender = None
        self.storage_dir = storage_dir
        self.message_queue = q
        self.logger = logging.getLogger(__name__)
        

    def run(self):
        while self.running:
            try:
                message = self.message_queue.get(timeout=TIMEOUT_DURATION)
                self.logger.info(f"[{self.client_addr}] Message received: {message}")
                self._handle_msg(message)
            except queue.Empty:
                continue
            except Exception as e:   
                self.logger.error(f"[{self.client_addr}] Exception: {e}", exc_info=True)
                continue

    def _start_go_back_n_transfer(self, file_path, window_size):
        """Starts the transfer using Go-Back-N"""
        try:
            # Create and start Go-Back-N sender
            self.gbn_sender = GoBackNSender(
                sock=self.sock,
                dest_addr=self.client_addr,
                protocol_type=self.protocol_type,
                file_path=file_path,
                chunk_size=self.chunk_size,
                window_size=window_size,
                logger=self.logger
            )
            
            self.gbn_sender.start_transfer()
            self.logger.info(f"Starting Go-Back-N transfer, window_size={window_size}")
            
        except Exception as e:
            self.logger.error(f"Error starting transfer: {e}")
            self._send_error(ErrorCode.INVALID_PARAMS, str(e))

    def _handle_ack_msg(self, header):
        """Processes a received ACK"""
        if not self.gbn_sender:
            return
            
        self.gbn_sender.handle_ack(header.ack)


    def _send_error(self, error_code, message):
        """Sends an error message"""
        try:
            error_packet = create_error_packet(self.protocol_type, error_code, message)
            self.sock.sendto(error_packet, self.client_addr)
            self.logger.info(f"Error sent: {message}")
        except Exception as e:
            self.logger.error(f"Error sending error message: {e}")


    def stop(self):
        self.running = False
        if self.gbn_sender:
            self.gbn_sender.stop_transfer()


    def _send_ready(self, start_msg):
        accepted_chunk = start_msg.chunk_size
        accepted_wnd = start_msg.wnd_size

        ready_packet = create_ready_packet(
            protocol = self.protocol_type,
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
            self._handle_ack_msg(header)
        elif header.type == MessageType.ERROR:
            self._handle_error_msg(header, payload)
        else:
            self.logger.warning(f"[{self.client_addr}] Unknown message type: {header.type}")
            

    def _handle_start_msg(self, header, payload):
        start_msg = StartMessage.unpack(payload)
        self.operation = start_msg.operation
        self.protocol_type = header.protocol
        if start_msg.operation == Operation.UPLOAD:
            self.file_size = start_msg.file_size
            self._send_ready(start_msg)
        elif start_msg.operation == Operation.DOWNLOAD:
            path = self.storage_dir + "/" + start_msg.filename.decode()
            if not os.path.exists(path):
                
                raise Exception("File not found")
            self.file_size = os.path.getsize(path)
            self._send_ready(start_msg)
            if self.protocol_type == Protocol.GO_BACK_N:
                self.logger.info("Starting Go-Back-N transfer")
                self._start_go_back_n_transfer(path, start_msg.wnd_size)
        else:
            self.logger.error(f"Unknown operation: {start_msg.operation}")
            return
        

    def _handle_data_msg(self, header, payload):
        pass  # TODO: Implement data message handling

