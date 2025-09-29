import threading
import socket
import queue

class ClientThread(threading.Thread):
    def __init__(self, client_addr, message_queue, sock):
        super().__init__()
        self.client_addr = client_addr
        self.message_queue = message_queue
        self.sock = sock
        self.running = True

    def run(self):
        print(f"[{self.client_addr}] Hilo iniciado")
        while self.running:
            try:
                message = self.message_queue.get(timeout=1)
                
                # TODO: Falta logica de procesamiento de mensajes

                response = f"ACK from server: {message}"
                self.sock.sendto(response.encode(), self.client_addr)
                self.stop()

            except Exception:
                continue

    def stop(self):
        self.running = False