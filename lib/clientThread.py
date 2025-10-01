import threading
import socket
import queue
import time
import os
import logging
from .go_back_n_sender import GoBackNSender
from .protocol import (MessageType, Header, parse_packet, Protocol, Operation,
                      StartMessage, ReadyMessage, ErrorMessage, ErrorCode,
                      create_ready_packet, create_error_packet)

TIMEOUT_DURATION = 1.0

class ClientThread(threading.Thread):
    def __init__(self, client_addr, message_queue, sock):
        super().__init__()
        self.client_addr = client_addr
        self.message_queue = message_queue
        self.sock = sock
        self.running = True
        self.session_id = None
        self.protocol_type = None
        self.logger = logging.getLogger(f"{__name__}.{client_addr[0]}:{client_addr[1]}")
        
        self.operation = None
        self.filename = None
        self.file_size = 0
        self.chunk_size = 512
        
        # Go-Back-N sender for file transfers
        self.gbn_sender = None

    def run(self):
        self.logger.info("Client thread started")
        try:
            while self.running:
                try:
                    message = self.message_queue.get(timeout=TIMEOUT_DURATION)
                    self._process_message(message)
                except queue.Empty:
                    continue
                except Exception as e:
                    self.logger.error(f"Error processing message: {e}")
                    break
        finally:
            self._cleanup()

    def _process_message(self, message):
        """Processes messages received from the client"""
        try:
            header, payload = parse_packet(message)
            
            if header.type == MessageType.START:
                self._handle_start_message(header, payload)
            elif header.type == MessageType.ACK:
                self._handle_ack_message(header)
            else:
                self.logger.warning(f"Unsupported message type: {header.type}")
                
        except Exception as e:
            self.logger.error(f"Error parsing message: {e}")
            self._send_error(ErrorCode.INVALID_PARAMS, "Invalid packet format")

    def _handle_start_message(self, header, payload):
        """Handles the START message from the client"""
        try:
            start_msg = StartMessage.unpack(payload)
            self.session_id = header.session_id
            self.protocol_type = Protocol(header.protocol)
            self.operation = start_msg.operation
            self.filename = start_msg.filename
            self.file_size = start_msg.file_size
            self.chunk_size = start_msg.chunk_size
            
            self.logger.info(f"START received: {self.filename}, protocol={self.protocol_type.name}")

            if self.operation == Operation.DOWNLOAD:
                self._handle_download_request(start_msg)
            else:                                           #Falta implementar upload
                self._send_error(ErrorCode.INVALID_PARAMS, "Upload not implemented")
                
        except Exception as e:
            self.logger.error(f"Error handling START message: {e}")
            self._send_error(ErrorCode.INVALID_PARAMS, str(e))

    def _handle_download_request(self, start_msg):
        """Handles download request"""
        file_path = os.path.join("./storage", self.filename)
        
        if not os.path.exists(file_path):
            self._send_error(ErrorCode.FILE_NOT_FOUND, f"File {self.filename} not found")
            return
            
        actual_file_size = os.path.getsize(file_path)
        
        ready_packet = create_ready_packet(
            self.protocol_type, self.session_id, 
            self.chunk_size, start_msg.wnd_size, actual_file_size
        )
        self.sock.sendto(ready_packet, self.client_addr)
        
        if self.protocol_type == Protocol.GO_BACK_N:
            self._start_go_back_n_transfer(file_path, start_msg.wnd_size)
        else:                                               #Falta implementar Stop-and-Wait
            self._send_error(ErrorCode.UNSUPPORTED_PROT, "Only Go-Back-N supported")

    def _start_go_back_n_transfer(self, file_path, window_size):
        """Starts the transfer using Go-Back-N"""
        try:
            # Create and start Go-Back-N sender
            self.gbn_sender = GoBackNSender(
                sock=self.sock,
                dest_addr=self.client_addr,
                protocol_type=self.protocol_type,
                session_id=self.session_id,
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

    def _handle_ack_message(self, header):
        """Processes a received ACK"""
        if not self.gbn_sender:
            return
            
        self.gbn_sender.handle_ack(header.ack)

    def _send_error(self, error_code, message):
        """Sends an error message"""
        try:
            if self.session_id is not None and self.protocol_type is not None:
                error_packet = create_error_packet(self.protocol_type, self.session_id, error_code, message)
                self.sock.sendto(error_packet, self.client_addr)
                self.logger.info(f"Error sent: {message}")
        except Exception as e:
            self.logger.error(f"Error sending error message: {e}")

    def _cleanup(self):
        """Cleans up resources when terminating"""
        self.logger.info("Starting cleanup...")
        
        # Stop Go-Back-N sender if active
        if self.gbn_sender:
            try:
                self.gbn_sender.cleanup()
                self.logger.debug("Go-Back-N sender cleaned up")
            except Exception as e:
                self.logger.error(f"Error cleaning up sender: {e}")
            
        self.logger.info("Cleanup completed")

    def stop(self):
        self.running = False
        
        # Stop Go-Back-N sender if active
        if self.gbn_sender:
            self.gbn_sender.stop_transfer()