import socket
import logging
import os
from lib.file_assembler import FileAssembler
from lib.go_back_n_sender import GoBackNSender
from lib.protocol import (
    ErrorCode,
    Operation,
    create_start_packet,
    create_ready_ack_packet,
    ReadyMessage,
    parse_packet,
    MessageType,
    ErrorMessage,
)
from lib.protocol import Protocol
from lib.packet_processor import PacketProcessor


PACKET_RECEIVE_SIZE = 2048
CHUNK_OFFER_SIZE = 1024
TIMEOUT = 0.025
WIND_GBN_OFFER = 5
WIND_SW_OFFER = 1
MAX_RETRIES_START = 10
MAX_COUNTER_TIMEOUT = 10


class ServerError(Exception):
    pass


class FileTransferClient:
    def __init__(
        self,
        server_host="localhost",
        server_port=8000,
        protocol="stop-and-wait"
    ):
        self.dest_addr = (server_host, server_port)
        self.serverHost = server_host
        self.serverPort = server_port
        self.protocol, self.wnd = (
            (Protocol.GO_BACK_N, WIND_GBN_OFFER)
            if protocol == "go-back-n"
            else (Protocol.STOP_AND_WAIT, WIND_SW_OFFER)
        )
        self.socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.socket.settimeout(TIMEOUT)
        self.logger = logging.getLogger(__name__)
        self.chunk = CHUNK_OFFER_SIZE
        self.received_end_ack = False

    def _connect(self, filename, operation):
        for _ in range(MAX_RETRIES_START):
            try:
                self._start_connection(filename, operation)
                ok = self._receive_ready()
                if not ok:
                    continue
                self.logger.info("Connection established with server")
                return True
            except socket.timeout:
                self.logger.warning("Timeout waiting for "
                                    "server response, retrying...")
            except ServerError as se:
                self.logger.error(f"Server error during connection: {se}")
                return False
            except Exception as e:
                self.logger.error(f"Unexpected error during connection: {e}")
                self._close_socket()
                return False

        self.logger.error(
            "Failed to receive response from server after multiple attempts"
        )
        self._close_socket()
        return False

    def upload_file(self, src_path, filename=None):
        """Sube un archivo al servidor"""
        # path = src_path + '/' + filename
        if filename is None:
            filename = os.path.basename(src_path)

        path = os.path.join(src_path, filename)

        if not os.path.exists(path):
            self.logger.error(f"File not found: {src_path}")
            return False

        self.logger.info(f"Starting upload: {src_path} -> {filename}")

        if not self._open_file(path):
            return False

        upload_message = f"UPLOAD:{filename}:{self.file_size}"
        self.logger.debug(f"Sending upload request: {upload_message}")

        if not self._connect(filename, Operation.UPLOAD):
            return False
        if not self._start_go_back_n_transfer(path, window_size=self.wnd):
            return False
        if not self._receive_packets():
            return False

        return True

    def _open_file(self, path):
        try:
            with open(path, "rb") as f:
                file_data = f.read()

            self.file_size = len(file_data)
            self.logger.info(f"File size: {self.file_size} bytes")
            return True
        except Exception as e:
            self.logger.error(f"Open file failed: {e}")
        return False

    def _start_go_back_n_transfer(self, file_path, window_size):
        """Starts the transfer using Go-Back-N"""
        try:
            # Create and start Go-Back-N sender
            self.gbn_sender = GoBackNSender(
                sock=self.socket,
                dest_addr=self.dest_addr,
                protocol_type=self.protocol,
                file_path=file_path,
                chunk_size=self.chunk,
                window_size=window_size,
                logger=self.logger,
            )

            self.gbn_sender.start_transfer()
            if (self.protocol == Protocol.GO_BACK_N):
                self.logger.info(f"Starting Go-Back-N transfer, "
                                 f"window_size={window_size}")
            else:
                self.logger.info("Starting Stop-and-Wait transfer")
            return True
        except Exception as e:
            self.logger.error(f"Error starting transfer: {e}")
            self._send_error(ErrorCode.INVALID_PARAMS, str(e))
        return False

    def download_file(self, filename, dst_path="."):
        self.logger.info(f"Starting download: {filename} -> {dst_path}")

        download_message = f"DOWNLOAD:{filename}"
        self.logger.debug(f"Sending download request: {download_message}")
        self.file_size = 0

        try:
            if not self._connect(filename, Operation.DOWNLOAD):
                return False

            self.logger.info(f"Expected file size: {self.file_size} bytes")

            processor = PacketProcessor(
                self.socket, self.dest_addr, self.protocol, True
            )
            assembler = FileAssembler(dst_path, filename, self.file_size)
            counter_timeout = 0

            while counter_timeout < MAX_COUNTER_TIMEOUT:
                try:
                    packet_data, _ = self.socket.recvfrom(PACKET_RECEIVE_SIZE)
                    counter_timeout = 0
                    if not assembler.file_completed():
                        chunks = processor.process_packet(packet_data)
                        for chunk in chunks:
                            logging.debug(
                                f"Processing chunk of size {len(chunk)} bytes"
                            )
                            assembler.add_chunk(chunk)
                        self.logger.debug(
                            f"Progress: "
                            f"{assembler.get_size()}/{self.file_size} bytes"
                        )
                    elif processor.handle_closure(packet_data):
                        self.logger.info("Received END ACK packet")
                        self.received_end_ack = True
                        break
                except socket.timeout:
                    counter_timeout += 1
                    processor.send_ack()
                    if counter_timeout == MAX_COUNTER_TIMEOUT:
                        self.logger.warning("Waiting too long "
                                            "for server response")
                        break
                except Exception as e:
                    self.logger.error(f"Error: {e}")
                    continue
                finally:
                    if (
                        assembler.file_completed()
                        and not self.received_end_ack
                    ):
                        processor.send_end()
                        self.logger.info("Send END to close")

            if counter_timeout == MAX_COUNTER_TIMEOUT:
                self.logger.warning("Inactive for too long. "
                                    "Closing client thread.")

            assembler.close()

            if assembler.file_completed():
                return True
            else:
                self.logger.warning(
                    f"Download incomplete: "
                    f"{assembler.get_size()}/{self.file_size} bytes"
                )
                return False

        except Exception as e:
            self.logger.error(f"Download failed: {e}")
            return False

    def disconnect(self):
        if self.socket:
            try:
                self.socket.close()
                self.logger.info("Disconnected from server")
            except socket.timeout:
                self.logger.warning("Timeout waiting for server "
                                    "response, retrying...")
            except Exception as e:
                self.logger.error(f"Error during disconnect: {e}")

    def _close_socket(self):
        if self.socket:
            self.socket.close()
            self.socket = None
            self.logger.info("Socket closed")

    def _start_connection(self, filename, operation):
        packet = create_start_packet(
            protocol=self.protocol,
            filename=filename,
            file_size=self.file_size,
            chunk_size=self.chunk,
            wnd_size=self.wnd,
            operation=operation,
        )
        self.socket.sendto(packet, (self.serverHost, self.serverPort))
        self.logger.debug(f"START packet sent to "
                          f"{self.serverHost}:{self.serverPort}")

    def _receive_ready(self):
        data, address = self.socket.recvfrom(PACKET_RECEIVE_SIZE)
        header, payload = parse_packet(data)
        if header.type == MessageType.READY:
            ready_msg = ReadyMessage.unpack(payload)
            self.chunk = ready_msg.accepted_chunk
            self.wnd = ready_msg.accepted_wnd
            self.file_size = ready_msg.file_size
            self.dest_addr = address
            self.serverHost, self.serverPort = address
            self.logger.debug(
                f"READY packet received: chunk={self.chunk}, wnd={self.wnd}, "
                f"file_size={self.file_size}"
            )
            ready_ack_packet = create_ready_ack_packet(header.protocol)
            self.socket.sendto(ready_ack_packet, address)
            self.logger.debug(f"READY_ACK sent to server {address}")
            return True
        elif header.type == MessageType.ERROR:
            error_msg = ErrorMessage.unpack(payload)
            self.logger.debug(f"ERROR packet received: {error_msg.message}")
            raise ServerError(error_msg.message)
        else:
            self.logger.warning(f"Expected READY or ERROR packet, "
                                f"got {header.type}")
        return False

    def _receive_packets(self):
        if not self.gbn_sender:
            return False
        counter_timeout = 0
        end_received = False
        try:
            while not end_received and counter_timeout < MAX_COUNTER_TIMEOUT:
                packet_data = self._receive_packet()
                if packet_data is None:
                    self.logger.warning(f"Timeout waiting for packet,"
                                        f"counter_timeout: {counter_timeout}")
                    counter_timeout += 1
                    continue
                end_received = self._parse_packet(packet_data)
                counter_timeout = 0
        except Exception as e:
            self.logger.error(f"Error Uploading: {e}")
        finally:
            self._close_gbn_sender()
            if end_received:
                return True
            return False

    def _receive_packet(self):
        try:
            packet_data, _ = self.socket.recvfrom(PACKET_RECEIVE_SIZE)
            return packet_data
        except socket.timeout:
            return None

    def _parse_packet(self, packet_data):
        """Procesa un paquete y acciona el GBN sender
        - True si END
        - False si ACK
        - None si paquete random
        """
        header, _ = parse_packet(packet_data)

        if header.type == MessageType.ACK:
            self.gbn_sender.handle_ack(header.ack)
            self.logger.info(f"ACK received: {header.ack}")
            return False
        elif header.type == MessageType.READY:
            self.logger.info("Received duplicate READY packet")
            ready_ack_packet = create_ready_ack_packet(header.protocol)
            self.socket.sendto(ready_ack_packet, self.dest_addr)
            self.logger.debug(f"READY_ACK sent to server {self.dest_addr}")
            return False
        elif header.type == MessageType.END:
            self.logger.info("Received END packet")
            self.gbn_sender.handle_end()
            self.logger.info("Send END ACK to close")

            return True
        else:
            self.logger.warning(f"Unexpected packet type "
                                f"received: {header.type}")
            return False

    def _close_gbn_sender(self):
        if self.gbn_sender:
            self.logger.debug("Close sender")
            self.gbn_sender.stop_transfer()
            self.gbn_sender = None
