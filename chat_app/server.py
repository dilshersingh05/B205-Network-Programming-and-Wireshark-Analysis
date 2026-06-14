
import socket
import threading
import json
import os
import datetime

with open("config.json") as f:
    CONFIG = json.load(f)

HOST = CONFIG["host"]
PORT = CONFIG["port"]
LOG_FILE = CONFIG["log_file"]
DEFAULT_ROOMS = CONFIG["default_rooms"]

os.makedirs("logs", exist_ok=True)

clients = {}
rooms = {room: [] for room in DEFAULT_ROOMS}
lock = threading.RLock()


def log(message):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"{timestamp} {message}"
    print(line)
    with open(LOG_FILE, "a") as f:
        f.write(line + "\n")


def send_msg(conn, message):
    try:
        conn.sendall((message + "\n").encode())
    except:
        pass


def broadcast_room(room, message, exclude=None):
    with lock:
        members = rooms.get(room, [])
        for username in members:
            if username == exclude:
                continue
            if username in clients:
                send_msg(clients[username]["conn"], message)


def get_user_room(username):
    for room, members in rooms.items():
        if username in members:
            return room
    return None


def leave_room(username):
    for room in rooms:
        if username in rooms[room]:
            rooms[room].remove(username)
            broadcast_room(room, f"[Server]: {username} left {room}.", exclude=username)
            log(f"{username} left {room}")
            break


def handle_client(conn, addr):
    username = None
    try:
        send_msg(conn, "Welcome! Enter your username:")
        while True:
            data = conn.recv(1024).decode().strip()
            if not data:
                break
            with lock:
                if data in clients:
                    send_msg(conn, "Username already exists. Choose another username.")
                else:
                    username = data
                    clients[username] = {"conn": conn, "addr": addr}
                    break

        if not username:
            conn.close()
            return

        log(f"{username} connected from {addr}")
        send_msg(conn, f"Hello {username}! Type /help for commands.")

        with lock:
            rooms["General"].append(username)
        send_msg(conn, f"You joined General.")
        broadcast_room("General", f"[Server]: {username} joined General.", exclude=username)
        log(f"{username} joined General")

        while True:
            try:
                data = conn.recv(4096).decode().strip()
            except:
                break
            if not data:
                break

            if data == "/help":
                help_text = (
                    "/rooms - list rooms\n"
                    "/users - list users in your room\n"
                    "/create <room> - create a room\n"
                    "/join <room> - join a room\n"
                    "/invite <user> <room> - invite user to room\n"
                    "/quit - disconnect"
                )
                send_msg(conn, help_text)

            elif data == "/rooms":
                with lock:
                    room_list = ", ".join(rooms.keys())
                send_msg(conn, f"Rooms: {room_list}")

            elif data == "/users":
                current_room = get_user_room(username)
                if current_room:
                    with lock:
                        user_list = ", ".join(rooms[current_room])
                    send_msg(conn, f"Users in {current_room}: {user_list}")
                else:
                    send_msg(conn, "You are not in any room.")

            elif data.startswith("/create "):
                room_name = data[8:].strip()
                if not room_name:
                    send_msg(conn, "Usage: /create <room>")
                else:
                    with lock:
                        if room_name in rooms:
                            send_msg(conn, f"Room '{room_name}' already exists.")
                        else:
                            rooms[room_name] = []
                            send_msg(conn, f"Room '{room_name}' created.")
                            log(f"{username} created room {room_name}")

            elif data.startswith("/join "):
                room_name = data[6:].strip()
                with lock:
                    if room_name not in rooms:
                        send_msg(conn, f"Room '{room_name}' does not exist.")
                    else:
                        leave_room(username)
                        rooms[room_name].append(username)
                        send_msg(conn, f"You joined {room_name}.")
                        broadcast_room(room_name, f"[Server]: {username} joined {room_name}.", exclude=username)
                        log(f"{username} joined {room_name}")

            elif data.startswith("/invite "):
                parts = data.split()
                if len(parts) != 3:
                    send_msg(conn, "Usage: /invite <user> <room>")
                else:
                    target_user = parts[1]
                    target_room = parts[2]
                    with lock:
                        if target_user not in clients:
                            send_msg(conn, f"User '{target_user}' not found.")
                        elif target_room not in rooms:
                            send_msg(conn, f"Room '{target_room}' does not exist.")
                        else:
                            send_msg(clients[target_user]["conn"], f"[Server]: {username} invited you to {target_room}. Use /join {target_room} to accept.")
                            send_msg(conn, f"Invitation sent to {target_user}.")
                            log(f"{username} invited {target_user} to {target_room}")

            elif data == "/quit":
                send_msg(conn, "Goodbye!")
                break

            else:
                current_room = get_user_room(username)
                if current_room:
                    broadcast_room(current_room, f"[{username}]: {data}", exclude=username)
                    log(f"{username} in {current_room}: {data}")
                else:
                    send_msg(conn, "You are not in any room. Use /join <room>.")

    finally:
        if username:
            with lock:
                leave_room(username)
                clients.pop(username, None)
            log(f"{username} disconnected")
        conn.close()


def main():
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind((HOST, PORT))
    server.listen()
    log(f"Server started on {HOST}:{PORT}")

    try:
        while True:
            conn, addr = server.accept()
            thread = threading.Thread(target=handle_client, args=(conn, addr), daemon=True)
            thread.start()
    except KeyboardInterrupt:
        log("Server shutting down.")
    finally:
        server.close()


if __name__ == "__main__":
    main()