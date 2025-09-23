import socket
import logging
import os
import threading

class FileTransferServer:
    def __init__(self, host='localhost', port=8080, storage_dir='./storage'):
        self.host = host
        self.port = port
        self.storage_dir = storage_dir
        self.socket = None
        self.running = False
        self.logger = logging.getLogger(__name__)
        
        os.makedirs(self.storage_dir, exist_ok=True)
        self.logger.debug(f"Storage directory created/verified: {self.storage_dir}")
    
    def start(self):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            self.socket.settimeout(1.0)
            self.socket.bind((self.host, self.port))
            self.running = True

            self.logger.info(f"Server started on {self.host}:{self.port}")
            self.logger.info(f"Storage directory: {self.storage_dir}")
            self.logger.info("Server ready to accept connections")
            self.logger.info("Type 'q' and press Enter to quit gracefully")
      
            input_thread = threading.Thread(target=self._handle_user_input, daemon=True)
            input_thread.start()

            while self.running:
                try:
                    data, client_address = self.socket.recvfrom(2048)
                    self.logger.info(f"Message received from {client_address}: {data.decode('utf-8', errors='ignore')}")

                    # TODO: Implement actual file transfer logic here

                    response = "ACK: message received"
                    self.socket.sendto(response.encode('utf-8'), client_address)
                    self.logger.debug(f"Response '{response}' sent to {client_address}")
                except socket.timeout:
                    continue
                except socket.error as e:
                    if self.running:
                        self.logger.error(f"Socket error: {e}")
                        break
                except KeyboardInterrupt:
                    self.logger.info("Server interrupted by user (Ctrl+C)")
                    break
                except Exception as e:
                    self.logger.error(f"Unexpected error: {e}")
                    break
        except Exception as e:
            self.logger.error(f"Failed to start server: {e}")
        finally:
            self.stop()
    
    def stop(self):
        if self.running:
            self.logger.info("Shutting down server...")
            self.running = False
        
        if self.socket:
            try:
                self.socket.close()
                self.logger.info("Socket closed successfully")
            except Exception as e:
                self.logger.error(f"Error closing socket: {e}")
        
        self.logger.info("Server shutdown complete")

    def _handle_user_input(self):
        try:
            while self.running:
                user_input = input().strip().lower()
                if user_input == 'q' or user_input == 'quit':
                    self.logger.info("Graceful shutdown requested by user")
                    self.stop()
                    break
        except (EOFError, KeyboardInterrupt, OSError):
            pass

def create_server(host, port, storage_dir):
    return FileTransferServer(host=host, port=port, storage_dir=storage_dir)