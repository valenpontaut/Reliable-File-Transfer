import os
import logging


class FileAssembler:
    """Handles receiving chunks and assembling them into a file"""

    def __init__(self, dst_path, filename, file_size):
        if os.path.isdir(dst_path):
            file_path = os.path.join(dst_path, filename)
        else:
            os.makedirs(dst_path, exist_ok=True)
            file_path = os.path.join(dst_path, filename)

        self.file_handle = open(file_path, "wb")
        self.bytes_written = 0
        self.file_size = file_size
        self.logger = logging.getLogger(f"{__name__}.FileAssembler")

    def add_chunk(self, chunk):
        """
        Writes a list of chunks to the file.
        Each chunk should be a bytes-like object.
        """
        self.file_handle.write(chunk)
        self.file_handle.flush()
        self.bytes_written += len(chunk)
        self.logger.debug(f"Wrote chunk of size {len(chunk)} bytes")

    def close(self):
        """Close the file handle"""
        if self.file_handle:
            self.file_handle.close()
            self.file_handle = None

    def file_completed(self):
        """Returns the current size of the written file"""
        return self.bytes_written >= self.file_size

    def get_size(self):
        """Returns bytes size"""
        return self.bytes_written
