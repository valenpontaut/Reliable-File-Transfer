import threading
import time
import logging
from lib.protocol import create_data_packet
from lib.file_chunker import FileChunker

TIMEOUT_DURATION = 0.025


class GoBackNState:
    """Sliding window state for Go-Back-N"""

    def __init__(
            self,
            window_size,
            file_size,
            chunk_size,
            protocol_type,
            file_path
          ):
        self.base = 0
        self.next_seq_num = 0
        self.window_size = window_size
        self.file_size = file_size
        self.chunk_size = chunk_size
        self.protocol_type = protocol_type
        self.sent_packets = (
            []
        )  # list of timestamps starting from base
        self.packet_buffer = []  # buffered data packets to send
        self.file_chunker = FileChunker(file_path, chunk_size)
        self.lock = threading.Lock()
        self.work_available = threading.Event()
        self.timer_thread = None
        self.timer_stop_event = threading.Event()
        self.cancelled = False  # Flag for manual cancellation
        self.duplicate_ack_count = 0
        self.logger = logging.getLogger(__name__)

    def can_send(self):
        """Checks if more packets can be sent"""
        return (
            self.next_seq_num < self.base + self.window_size
            and self.has_more_data()
        )

    def has_more_data(self):
        """Checks if there's more data to send based on current position"""
        return self.next_seq_num * self.chunk_size < self.file_size

    def is_transfer_complete(self):
        """Checks if transfer is complete (all data sent and acknowledged)"""
        return (
            self.next_seq_num * self.chunk_size >= self.file_size
            and self.base == self.next_seq_num
        )

    def should_stop(self):
        """Checks if transfer should stop (completed or cancelled)"""
        return self.cancelled or self.is_transfer_complete()

    def cancel(self):
        """Cancel the transfer"""
        self.cancelled = True
        self.work_available.set()  # Wake up any waiting threads

    def send_and_register_packet(self, sock, dest_addr):
        """Sends and registers a sent packet"""
        with self.lock:
            if not self.can_send():
                return False
            self.fill_packet_buffer()
            buffer_index = self.next_seq_num - self.base
            self.logger.debug(
                f"Attempting to send packet: "
                f"seq_num={self.next_seq_num}, base={self.base}"
            )
            if buffer_index >= len(self.packet_buffer):
                return False
            data = self.packet_buffer[buffer_index]
            packet = create_data_packet(
                self.protocol_type,
                self.next_seq_num,
                data)
            self.logger.debug(
                f"Registering sent packet: seq_num={self.next_seq_num}, "
                f"base={self.base}, bytes: {len(data)} "
            )
            sock.sendto(packet, dest_addr)
            index = self.next_seq_num - self.base

            if index == len(self.sent_packets):
                self.sent_packets.append(time.time())

            self.next_seq_num += 1

            if len(self.sent_packets) == 1 and not self.timer_thread:
                self._start_timer()
            return self.can_send()

    def ack_received(self, ack_num):
        """Processes a received ACK"""
        with self.lock:
            if ack_num > self.base:
                self.logger.debug(f"ACK received: {ack_num}, "
                                  f"old base: {self.base}")
                packets_acked = ack_num - self.base
                self.sent_packets = self.sent_packets[packets_acked:]
                self.base = ack_num
                self.duplicate_ack_count = 0
                if self.base >= self.next_seq_num:
                    self.next_seq_num = self.base
                self._stop_timer()
                if self.sent_packets:
                    self._start_timer()

                del self.packet_buffer[:packets_acked]
                self.logger.debug(
                    f"Sliding window: removed {packets_acked} packets from "
                    f"buffer, new buffer size: {len(self.packet_buffer)}"
                )

                self.work_available.set()
                return True
            elif ack_num == self.base:
                self.duplicate_ack_count += 1
                self.logger.debug(f"Duplicate ACK {ack_num}, "
                                  f"count: {self.duplicate_ack_count}")
                if self.duplicate_ack_count >= 3:
                    self.logger.warning(
                        f"Fast retransmit triggered for base {self.base}"
                    )
                    self.reset_to_base()
                    self.work_available.set()
                    return True
        return False

    def fill_packet_buffer(self):
        if not self.has_more_data():
            return
        current_size = len(self.packet_buffer)
        self.logger.debug(
            f"Filling buffer if needed: "
            f"current_size={current_size}, window_size={self.window_size}"
        )
        if current_size < self.window_size:
            chunks_needed = self.window_size - current_size
            new_chunk_data = self.file_chunker.get_chunks(chunks_needed)
            self.packet_buffer.extend(new_chunk_data)
            self.logger.debug(f"Buffer filled: "
                              f"new_size={len(self.packet_buffer)}")

    def should_fast_retransmit(self):
        """Check if fast retransmit should be triggered"""
        with self.lock:
            return self.duplicate_ack_count >= 3

    def reset_to_base(self):
        """Reset state for retransmission - clear timestamps"""
        """and reset next_seq_num to base"""
        self.sent_packets.clear()
        self.next_seq_num = self.base
        self.duplicate_ack_count = 0
        self._stop_timer()

    def _start_timer(self):
        """Starts the timeout timer thread"""
        self._stop_timer()
        self.timer_stop_event.clear()
        self.timer_thread = threading.Thread(
            target=self._timer_loop,
            daemon=True
          )
        self.timer_thread.start()

    def close(self):
        """Clean up all resources and stop background threads"""
        self._stop_timer()
        self.file_chunker.close()

    def _stop_timer(self):
        """Stops the timeout timer thread"""
        if self.timer_thread:
            self.timer_stop_event.set()  # Signal thread to stop
            self.timer_thread = None

    def _timer_loop(self):
        """Timer thread loop - signals timeouts"""
        while not self.timer_stop_event.is_set():
            timeout_duration = self._get_next_timeout()

            if timeout_duration is None or self.timer_stop_event.is_set():
                break

            if timeout_duration <= 0:
                with self.lock:
                    self.reset_to_base()
                    self.work_available.set()
                    self.logger.warning(
                        f"Timeout detected, retransmitting "
                        f"from base {self.base}"
                    )
                    break

            if self.timer_stop_event.wait(timeout_duration):
                break

    def _get_next_timeout(self):
        """Gets the time until next timeout, or None if no packets pending"""
        with self.lock:
            if not self.sent_packets:
                return None

            oldest_time = self.sent_packets[0]
            return max(0, TIMEOUT_DURATION - (time.time() - oldest_time))
