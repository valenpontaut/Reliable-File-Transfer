import socket
import threading
import queue
import os
import logging

from lib.file_assembler import FileAssembler
from lib.packet_processor import PacketProcessor
from .go_back_n_sender import GoBackNSender
from .protocol import (
    Header,
    MessageType,
    parse_packet,
    Operation,
    StartMessage,
    ErrorCode,
    create_ready_packet,
    create_error_packet,
    Protocol,
)

TIMEOUT_DURATION = 0.025
CHUNK_SIZE = 1024
PACKET_RECEIVE_SIZE = 2048
MAX_TIMEOUTS = 10


class ClientThread(threading.Thread):
    """Handles communication with a single client"""
    """using UDP and a reliable transfer protocol."""

    def __init__(self, client_addr, sock, storage_dir, q):
        super().__init__()
        self.client_addr = client_addr
        self.sock = sock
        self.sock.settimeout(TIMEOUT_DURATION)
        self.running = True
        self.protocol_type = None
        self.logger = logging.getLogger(
            f"{__name__}.{client_addr[0]}:{client_addr[1]}"
          )

        self.operation = None
        self.filename = None
        self.file_size = 0
        self.chunk_size = CHUNK_SIZE
        self.wnd_size = 5

        self.gbn_sender = None
        self.storage_dir = storage_dir
        self.message_queue = q
        self.logger = logging.getLogger(__name__)
        self.processor = None
        self.assembler = None

    def run(self):
        """Main loop executed in a separate thread for each client"""
        timeout_count = 0

        try:
            # Wait for the first message from the server queue (START expected)
            try:
                first_message = self.message_queue.get(
                    timeout=TIMEOUT_DURATION
                  )
            except queue.Empty:
                self.logger.warning(f"[{self.client_addr}] "
                                    f"No initial message received")
                return

            try:
                header, payload = parse_packet(first_message)
                if header.type != MessageType.START:
                    self.logger.warning(
                        f"[{self.client_addr}] First packet was not START, "
                        f"waiting for START"
                    )
                    return
                self._handle_start_msg(header, payload)
            except Exception as e:
                self._send_error(
                    ErrorCode.INVALID_PACKET, f"Malformed first packet: {e}."
                )
                return

            while self.running:
                try:
                    data, _ = self.sock.recvfrom(PACKET_RECEIVE_SIZE)
                    self._handle_msg(data)
                    timeout_count = 0
                except socket.timeout:
                    timeout_count += 1
                    self._send_end_when_timeout()
                    if timeout_count > MAX_TIMEOUTS:
                        self.logger.warning(
                            f"[{self.client_addr}] Inactive for too long. "
                            f"Closing thread."
                        )
                        break
                except Exception as e:
                    self.logger.error(
                        f"[{self.client_addr}] Exception: {e}", exc_info=True
                    )
        finally:
            self.stop()
            self.logger.info(f"[{self.client_addr}] "
                             f"Client thread stopped cleanly.")

    # Message Handling
    def _handle_msg(self, data):
        self.logger.debug(f"Received data of length {len(data)} bytes")
        try:
            header, payload = parse_packet(data)
        except Exception:
            self.logger.warning(
                f"[{self.client_addr}] Received malformed packet, ignoring."
            )
            return

        msg_type = header.type

        if msg_type == MessageType.START:
            self._handle_start_msg(header, payload)
        elif msg_type == MessageType.DATA:
            self._handle_data_msg(header, payload)
        elif msg_type == MessageType.ACK:
            self._handle_ack_msg(header)
        elif msg_type == MessageType.READY_ACK:
            self._handle_ready_ack()
        elif msg_type == MessageType.END:
            self._handle_end_msg()
        elif msg_type == MessageType.END_ACK:
            self._handle_end_ack_msg()
        elif msg_type == MessageType.ERROR:
            self.logger.error(
                f"[{self.client_addr}] ERROR message received: "
                f"{payload.decode()}"
            )
        else:
            self.logger.warning(
                f"[{self.client_addr}] Unexpected message type: {msg_type}"
            )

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
                logger=self.logger,
            )

            self.gbn_sender.start_transfer()
            if (self.protocol_type == Protocol.GO_BACK_N):
                self.logger.info(f"Starting Go-Back-N transfer, "
                                 f"window_size={window_size}")
            else:
                self.logger.info("Starting Stop-and-Wait transfer")

        except Exception as e:
            self.logger.error(f"Error starting transfer: {e}")
            self._send_error(ErrorCode.INVALID_PARAMS, str(e))

    def _handle_ack_msg(self, header):
        """Processes a received ACK"""
        if not self.gbn_sender:
            self.logger.debug(f"ACK received with "
                              f"gbn_sender off: {header.ack}")
            return
        self.logger.info(f"[{self.client_addr}] ACK received: {header.ack}")
        self.gbn_sender.handle_ack(header.ack)

    def _send_error(self, error_code, message):
        """Sends an error message"""
        try:
            error_packet = create_error_packet(
                self.protocol_type,
                error_code,
                message
              )
            self.sock.sendto(error_packet, self.client_addr)
            self.logger.info(f"Error sent: {message}")
        except Exception as e:
            self.logger.error(f"Error sending error message: {e}")

    def stop(self):
        self.running = False
        if self.gbn_sender:
            self.gbn_sender.stop_transfer()

    def _send_ready(self):
        ready_packet = create_ready_packet(
            protocol=self.protocol_type,
            accepted_chunk=self.chunk_size,
            accepted_wnd=self.wnd_size,
            file_size=self.file_size,
        )
        self.sock.sendto(ready_packet, self.client_addr)
        self.logger.debug(f"[{self.client_addr}] READY packet sent to client")

    def _handle_start_msg(self, header, payload):
        """Handles the START message initiating an upload or download."""
        start_msg = StartMessage.unpack(payload)
        self.operation = start_msg.operation
        self.protocol_type = header.protocol
        self.filename = start_msg.filename.decode()
        self.chunk_size = start_msg.chunk_size
        self.wnd_size = start_msg.wnd_size

        self.logger.debug(f"[{self.client_addr}] START received from client")

        if start_msg.operation == Operation.UPLOAD:
            self.file_size = start_msg.file_size
            self.processor = PacketProcessor(
                self.sock, self.client_addr, self.protocol_type
            )
            self.assembler = FileAssembler(
                self.storage_dir, self.filename, self.file_size
            )
            self._await_ready_ack_with_retries()

        elif start_msg.operation == Operation.DOWNLOAD:
            path = self.storage_dir + "/" + self.filename
            if not os.path.exists(path):
                raise Exception("Requested file not found")
            self.file_size = os.path.getsize(path)
            self._await_ready_ack_with_retries()

        else:
            self.logger.error(f"Unknown operation: {start_msg.operation}")
            return

    def _await_ready_ack_with_retries(self):
        """Sends READY and waits for READY_ACK, retrying up to a limit."""
        retries = 0
        max_retries = 10
        ack_received = False

        ready_packet = create_ready_packet(
            protocol=self.protocol_type,
            accepted_chunk=self.chunk_size,
            accepted_wnd=self.wnd_size,
            file_size=self.file_size,
        )

        while retries < max_retries and not ack_received:
            self.sock.sendto(ready_packet, self.client_addr)
            self.logger.debug(f"[{self.client_addr}] READY "
                              f"sent (attempt {retries + 1})")

            try:
                data, _ = self.sock.recvfrom(PACKET_RECEIVE_SIZE)
                header, _ = parse_packet(data)
                if header.type == MessageType.READY_ACK:
                    self.logger.info(f"[{self.client_addr}] READY_ACK "
                                     f"received after {retries + 1} attempts")
                    ack_received = True
                    break
            except socket.timeout:
                retries += 1
                self.logger.debug(f"[{self.client_addr}] Timeout "
                                  f"waiting for READY_ACK (retry {retries})")

        if not ack_received:
            self.logger.error(f"[{self.client_addr}] No READY_ACK after "
                              f"{max_retries} retries. Aborting download.")
            self._send_error(ErrorCode.TIMEOUT, "No READY_ACK received.")
            self.stop()
        elif self.operation == Operation.DOWNLOAD:
            path = os.path.join(self.storage_dir, self.filename)
            self._start_go_back_n_transfer(path, self.wnd_size)

    def _handle_ready_ack(self):
        self.logger.info(f"[{self.client_addr}] READY ACK "
                         f"received from client")
        if self.operation == Operation.DOWNLOAD:
            path = os.path.join(self.storage_dir, self.filename)
            self.logger.info(f"[{self.client_addr}] Starting "
                             f"Go-Back-N transfer after READY_ACK")
            self._start_go_back_n_transfer(path, self.wnd_size)

    def _handle_data_msg(self, header: Header, payload):
        self.logger.info(f"[{self.client_addr}] Data received {header.seq}")

        if not self.assembler.file_completed():
            chunks = self.processor.process_packet(header.pack() + payload)
            for chunk in chunks:
                logging.debug(f"Processing chunk of size {len(chunk)} bytes")
                self.assembler.add_chunk(chunk)
            self.logger.debug(f"Progress: {self.assembler.get_size()} bytes")

        if self.assembler.file_completed():
            self.logger.info(
                f"[{self.client_addr}] File {self.filename} "
                f"received successfully"
            )
            self.assembler.close()
            self.processor.send_end()
            self.logger.info(f"[{self.client_addr}] Send END to close ")

    def _send_end_when_timeout(self):
        if self.operation == Operation.UPLOAD:
            if self.assembler.file_completed():
                self.logger.warning(
                    f"[{self.client_addr}] Upload closing, "
                    f"sending END to client"
                )
                self.processor.send_end()
                self.logger.info(f"[{self.client_addr}] Send END to close ")

    def _handle_end_ack_msg(self):
        self.logger.info(f"[{self.client_addr}] Received END ACK packet")
        self.stop()

    def _handle_end_msg(self):
        """Processes a received END"""
        self.logger.info(f"[{self.client_addr}] Received END packet")
        if not self.gbn_sender:
            return
        self.gbn_sender.handle_end()
        self.logger.info(f"[{self.client_addr}] Send END ACK to close")
        self.stop()
