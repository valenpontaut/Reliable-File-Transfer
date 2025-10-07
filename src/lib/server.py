import socket
import logging
import os
import threading
from . import clientThread
import queue

PACKET_RECEIVE_SIZE = 2048
DEFAULT_HOST = "localhost"
DEFAULT_PORT = 8000
DEFAULT_DIR = "./storage"


class FileTransferServer:
    def __init__(
        self,
        host=DEFAULT_HOST,
        port=DEFAULT_PORT,
        storage_dir=DEFAULT_DIR,
    ):
        self.host = host
        self.port = port
        self.storage_dir = storage_dir
        self.socket = None
        self.running = False
        self.logger = logging.getLogger(__name__)

        os.makedirs(self.storage_dir, exist_ok=True)
        self.logger.debug(f"Storage directory"
                          f" created/verified: {self.storage_dir}")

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

            input_thread = threading.Thread(target=self._handle_user_input)
            input_thread.start()
            self.clients = {}

            while self.running:
                try:
                    data, client_address = self.socket.recvfrom(
                        PACKET_RECEIVE_SIZE
                    )

                    self.logger.info(
                        f"Message received from {client_address}: "
                        f"{data.decode('utf-8', errors='ignore')}"
                    )

                    self.logger.info(f"New client connected: {client_address}")
                    q = queue.Queue()
                    q.put(data)
                    new_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    client = clientThread.ClientThread(
                        client_address, new_sock, self.storage_dir, q
                    )
                    client.start()

                    if client_address in self.clients:
                        ex_client, _ = self.clients[client_address]
                        ex_client.stop()
                        ex_client.join()
                        del self.clients[client_address]

                    self.clients[client_address] = (client, q)

                    self.reap_dead_clients()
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

        for client, _ in self.clients.values():
            client.stop()
            client.join()

        if self.socket:
            try:
                self.socket.close()
                self.logger.info("Socket closed successfully")
                self.socket = None
                self.logger.info("Server shutdown complete")
            except Exception as e:
                self.logger.error(f"Error closing socket: {e}")

    def _handle_user_input(self):
        try:
            while self.running:
                user_input = input().strip().lower()
                if user_input == "q" or user_input == "quit":
                    self.logger.info("Graceful shutdown requested by user")
                    self.stop()
                    break
        except (EOFError, KeyboardInterrupt, OSError):
            pass

    def reap_dead_clients(self):
        for client_addr, (client, q) in list(self.clients.items()):
            if not client.is_alive():
                self.logger.info(f"Cleaning up dead client"
                                 f" thread for {client_addr}")
                client.stop()
                client.join()
                del self.clients[client_addr]


def create_server(host, port, storage_dir):
    return FileTransferServer(host, port, storage_dir)
