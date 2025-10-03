import threading
import time
import logging

TIMEOUT_DURATION = 1.0

class GoBackNState:
    """Sliding window state for Go-Back-N"""
    def __init__(self, window_size, file_size, chunk_size):
        self.base = 0  
        self.next_seq_num = 0 
        self.window_size = window_size
        self.file_size = file_size
        self.chunk_size = chunk_size
        self.sent_packets = []  # list of timestamps starting from base (paquetes que todavía no tienen ack)
        self.lock = threading.Lock()
        self.work_available = threading.Event()
        self.timer_thread = None
        self.timeout = False
        self.cancelled = False  # Flag for manual cancellation
        self.duplicate_ack_count = 0 
        self.logger = logging.getLogger(__name__)
        
    def can_send(self):
        """Checks if more packets can be sent"""
        return (self.next_seq_num < self.base + self.window_size and 
                self.has_more_data())
    
    def has_more_data(self):
        """Checks if there's more data to send based on current position"""
        return self.next_seq_num * self.chunk_size < self.file_size
        
    def is_transfer_complete(self):
        """Checks if transfer is complete (all data sent and acknowledged)"""
        return self.next_seq_num * self.chunk_size >= self.file_size and self.base == self.next_seq_num
    
    def should_stop(self):
        """Checks if transfer should stop (completed or cancelled)"""
        return self.cancelled or self.is_transfer_complete()
    
    def cancel(self):
        """Cancel the transfer"""
        self.cancelled = True
        self.work_available.set()  # Wake up any waiting threads
        
    def register_sent_packet(self, seq_num):
        """Registers a sent packet"""
        with self.lock:
            index = seq_num - self.base
            
            if index == len(self.sent_packets):
                self.sent_packets.append(time.time())
            elif index < len(self.sent_packets): # podriamos borrarlo 
                self.sent_packets[index] = time.time()
            else:
                raise ValueError(f"Invalid seq_num {seq_num}, expected <= {self.base + len(self.sent_packets)}")

            self.next_seq_num = max(self.next_seq_num, seq_num + 1) # If it's a retransmission, don't move back the next_seq_num

            if len(self.sent_packets) == 1 and not self.timer_thread:
                self._start_timer()
            
    def ack_received(self, ack_num, packet_buffer):
        """Processes a received ACK"""
        with self.lock:
            if ack_num > self.base:
                packets_acked = ack_num - self.base
                self.sent_packets = self.sent_packets[packets_acked:]
                self.base = ack_num
                self.duplicate_ack_count = 0
                self._stop_timer()
                if self.sent_packets:
                    self._start_timer()
                
                del packet_buffer[:packets_acked]
                self.logger.debug(f"Sliding window: removed {packets_acked} packets from buffer, "
                                f"new buffer size: {len(packet_buffer)}")

                self.work_available.set()
                return True
            elif ack_num == self.base:
                self.duplicate_ack_count += 1
                if self.duplicate_ack_count >= 3:
                    self.work_available.set()
        return False
    
    def should_fast_retransmit(self):
        """Check if fast retransmit should be triggered"""
        with self.lock:
            return self.duplicate_ack_count >= 3
    
    def reset_to_base(self):
        """Reset state for retransmission - clear timestamps and reset next_seq_num to base"""
        with self.lock:
            self.sent_packets.clear()
            self.next_seq_num = self.base
            self.duplicate_ack_count = 0
            self.timeout = False
            self._stop_timer()
    
    def _start_timer(self):
        """Starts the timeout timer thread"""
        self.timer_thread = threading.Thread(target=self._timer_loop, daemon=True)
        self.timer_thread.start()
    
    def close(self):
        """Clean up all resources and stop background threads"""
        self._stop_timer()
        
    def _stop_timer(self):
        """Stops the timeout timer thread"""
        if self.timer_thread:
            self.timer_thread = None  # Signal daemon thread to stop
            self.timeout = False
    
    def _timer_loop(self):
        """Timer thread loop - signals timeouts"""
        while self.timer_thread is not None:
            timeout_duration = self._get_next_timeout()
            
            if timeout_duration is None or self.timer_thread is None:
                break
                
            if timeout_duration <= 0:
                self.work_available.set()
                self.timeout = True
                break
            
            time.sleep(timeout_duration)

    def _get_next_timeout(self):
        """Gets the time until next timeout, or None if no packets pending"""
        with self.lock:
            if not self.sent_packets:
                return None
            
            oldest_time = self.sent_packets[0]
            return max(0, TIMEOUT_DURATION - (time.time() - oldest_time))