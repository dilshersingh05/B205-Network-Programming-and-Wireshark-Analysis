import socket
import threading
import json
import sys

with open("config.json") as f:
    CONFIG = json.load(f)

HOST = CONFIG["host"]
PORT = CONFIG["port"]


def receive_messages(conn):
    while True:
        try:
            data = conn.recv(4096).decode()
            if not data:
                print("\n[Disconnected from server]")
                break
            for line in data.strip().split("\n"):
                print(f"\r{line}\n> ", end="", flush=True)
        except:
            print("\n[Connection lost]")
            break


def main():
    conn = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        conn.connect((HOST, PORT))
    except ConnectionRefusedError:
        print(f"[Error]: Could not connect to server at {HOST}:{PORT}. Is the server running?")
        sys.exit(1)

    recv_thread = threading.Thread(target=receive_messages, args=(conn,), daemon=True)
    recv_thread.start()

    try:
        while True:
            msg = input("> ").strip()
            if not msg:
                continue
            conn.sendall(msg.encode())
            if msg == "/quit":
                break
    except (KeyboardInterrupt, EOFError):
        conn.sendall("/quit".encode())
    finally:
        conn.close()


if __name__ == "__main__":
    main()