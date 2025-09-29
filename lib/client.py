import socket
import logging
import os
from protocol import Operation, create_start_packet

class FileTransferClient:
    def __init__(self, serverHost='localhost', serverPort=8000, protocol='stop-and-wait'):
        self.serverHost = serverHost
        self.serverPort = serverPort
        self.protocol = protocol
        self.socket = None
        self.logger = logging.getLogger(__name__)
    
    def connect(self):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            
            test_message = "PING"
            self.socket.settimeout(5.0)
            
            self.logger.info(f"Connecting to server at {self.serverHost}:{self.serverPort}")
            self.socket.sendto(test_message.encode('utf-8'), (self.serverHost, self.serverPort))
            
            response, server_address = self.socket.recvfrom(2048)
            self.logger.info(f"Connection successful. Server response: {response.decode('utf-8', errors='ignore')}")
            
            return True
            
        except socket.timeout:
            self.logger.error("Connection timeout (server might be down)")
            self._close_socket()
            return False
        except socket.error as e:
            self.logger.error(f"Connection failed: {e}")
            self._close_socket()
            return False
        except Exception as e:
            self.logger.error(f"Unexpected error during connection: {e}")
            self._close_socket()
            return False
    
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
            
            file_size = len(file_data)
            self.logger.info(f"File size: {file_size} bytes")
            
            upload_message = f"UPLOAD:{filename}:{file_size}"
            
            self.logger.debug(f"Sending upload request: {upload_message}")
            packet = create_start_packet(
                protocol=self.protocol,
                filename=filename,
                file_size=file_size,
                chunk_size=1024,
                wnd_size=5,
                operation=Operation.DOWNLOAD
            )

            self.socket.sendto(packet, (self.serverHost, self.serverPort))
            
            response, _ = self.socket.recvfrom(1024)
            self.logger.info(f"Server response: {response.decode('utf-8', errors='ignore')}")
            
            # TODO: Implementar envío real de datos con protocolo

            self.logger.info("Upload completed successfully")
            return True
            
        except Exception as e:
            self.logger.error(f"Upload failed: {e}")
            return False
    
    def download_file(self, filename, dst_path='.'):
        self.logger.info(f"Starting download: {filename} -> {dst_path}")
        
        try:
            packet = create_start_packet(
                protocol=self.protocol,
                filename=filename,
                file_size=0,
                chunk_size=1024,
                wnd_size=5,
                operation=Operation.DOWNLOAD
            )

            self.socket.sendto(packet, (self.serverHost, self.serverPort))

            return True
            
        except Exception as e:
            self.logger.error(f"Download failed: {e}")
            return False
    
    def disconnect(self):
        if self.socket:
            try:
                self.socket.sendto("DISCONNECT".encode('utf-8'), (self.host, self.port))
                self.socket.close()
                self.logger.info("Disconnected from server")
            except Exception as e:
                self.logger.error(f"Error during disconnect: {e}")

    def _close_socket(self):
        if self.socket:
            self.socket.close()
            self.socket = None
            self.logger.info("Socket closed")