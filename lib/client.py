import socket
import logging
import os
from lib.protocol import Operation, create_start_packet, ReadyMessage, parse_packet, MessageType

class FileTransferClient:
    def __init__(self, serverHost='localhost', serverPort=8000, protocol='stop-and-wait'):
        self.serverHost = serverHost
        self.serverPort = serverPort
        self.protocol = protocol
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.settimeout(5)
        self.logger = logging.getLogger(__name__)
        self.chunk = 1024
        self.wnd = 5
    
    def _connect(self, filename, operation):
        for _ in range(5):
            try:
                self._start_connection(filename, operation)
                self._receive_ready()
                self.logger.info("Connection established with server")
                break
            except socket.timeout:
                self.logger.warning("Timeout waiting for server response, retrying...")
        else:
            self.logger.error("Failed to receive response from server after multiple attempts")
            self._close_socket()
            return False
        return True

    def upload_file(self, src_path, filename=None):
        """Sube un archivo al servidor"""
        if not os.path.exists(src_path):
            self.logger.error(f"Source file not found: {src_path}")
            return False
        
        if not filename:
            filename = os.path.basename(src_path)
        
        self.logger.info(f"Starting upload: {src_path} -> {filename}")


        try:
            with open(src_path, 'rb') as f:
                file_data = f.read()
            
            self.file_size = len(file_data)
            self.logger.info(f"File size: {self.file_size} bytes")
            upload_message = f"UPLOAD:{filename}:{self.file_size}"
            self.logger.debug(f"Sending upload request: {upload_message}")
            if not self._connect(filename, Operation.UPLOAD):
                return False
            
            # TODO: Implementar envío de datos con protocolo

            self.logger.info("Upload completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Upload failed: {e}")
            return False
    
    def download_file(self, filename, dst_path='.'):
        self.logger.info(f"Starting download: {filename} -> {dst_path}")
        
        download_message = f"DOWNLOAD:{filename}"
        self.logger.debug(f"Sending download request: {download_message}")
        self.file_size = 0
        try:
            if not self._connect(filename, Operation.DOWNLOAD):
                return False

            # TODO: Implementar recepcion de datos con protocolo
            
            return True
            
        except Exception as e:
            self.logger.error(f"Download failed: {e}")
            return False
    
    def disconnect(self):
        if self.socket:
            try:
                self.socket.sendto("DISCONNECT".encode('utf-8'), (self.serverHost, self.serverPort))
                self.socket.close()
                self.logger.info("Disconnected from server")
            except Exception as e:
                self.logger.error(f"Error during disconnect: {e}")

    def _close_socket(self):
        if self.socket:
            self.socket.close()
            self.socket = None
            self.logger.info("Socket closed")

    def _start_connection(self, filename, operation):
        packet = create_start_packet(
            protocol = self.protocol,
            filename = filename,
            file_size = self.file_size,
            chunk_size = self.chunk,
            wnd_size = self.wnd,
            operation = operation
        )
        self.socket.sendto(packet, (self.serverHost, self.serverPort))

    def _receive_ready(self):
        data, _ = self.socket.recvfrom(1024)
        header, payload = parse_packet(data)
        if header.type == MessageType.READY:
            ready_msg = ReadyMessage.unpack(payload)
            if ready_msg.accepted_chunk <= self.chunk:
                self.logger.info(f"Server ready. Accepted chunk size: {ready_msg.accepted_chunk}")
                self.chunk = ready_msg.accepted_chunk
            else:
                self.logger.warning(f"Server accepted chunk size {ready_msg.accepted_chunk} exceeds client chunk size {self.chunk}. Using client chunk size.")
            if ready_msg.wnd_size <= self.wnd:
                self.wnd = ready_msg.wnd_size
                self.logger.info(f"Server window size set to: {self.wnd}")
            else:
                self.logger.warning(f"Server window size {ready_msg.wnd_size} exceeds client window size {self.wnd}. Using client window size.")
            self.file_size = ready_msg.file_size
        else:
            raise ValueError(f"Unexpected message type: {header.type}")
