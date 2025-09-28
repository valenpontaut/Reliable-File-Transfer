from lib.client import FileTransferClient

def create_upload_client(host, port, src_path, filename, protocol):
    client = FileTransferClient(host, port, protocol)
    
    if not client.connect():
        return False
    
    success = client.upload_file(src_path, filename)
    client.disconnect()
    return success