
import tkinter as tk
from tkinter import messagebox
import socket
import threading
import json

HOST = "0.0.0.0"
PORT = 5000

clients = {}
clients_lock = threading.Lock()

server_socket = None
server_running = False


def log_message(text):
    root.after(0, add_log, text)


def add_log(text):
    output.config(state="normal")
    output.insert(tk.END, text + "\n")
    output.see(tk.END)
    output.config(state="disabled")


def send_message(client, message):
    try:
        data = json.dumps(message, ensure_ascii=False) + "\n"

        with client["send_lock"]:
            client["socket"].sendall(data.encode("utf-8"))

        return True

    except OSError:
        return False


def update_users():
    with clients_lock:
        users = list(clients.keys())

    root.after(0, show_users, users)


def show_users(users):
    user_list.delete(0, tk.END)

    for username in users:
        user_list.insert(tk.END, username)

    online_label.config(text=f"Online users: {len(users)}")


def broadcast(message, sender=None):
    with clients_lock:
        recipients = list(clients.items())

    for username, client in recipients:
        if username != sender:
            if not send_message(client, message):
                remove_client(username, client)


def remove_client(username, client):
    removed = False

    with clients_lock:
        if clients.get(username) is client:
            del clients[username]
            removed = True

    try:
        client["socket"].close()
    except OSError:
        pass

    if removed:
        log_message(f"{username} left the messenger.")

        broadcast({
            "type": "system",
            "text": f"{username} left the program."
        })

        update_users()

        with clients_lock:
            users = list(clients.keys())

        broadcast({
            "type": "users",
            "users": users
        })


def handle_client(sock, address):
    client = {
        "socket": sock,
        "send_lock": threading.Lock()
    }

    username = None

    try:
        file = sock.makefile("r", encoding="utf-8")

        first_line = file.readline()

        if not first_line:
            return

        request = json.loads(first_line)

        if request.get("type") != "join":
            return

        username = request.get("username", "").strip()

        if not username or len(username) > 20:
            send_message(client, {
                "type": "error",
                "text": "Invalid username."
            })
            return

        with clients_lock:
            if username in clients:
                accepted = False
            else:
                clients[username] = client
                accepted = True

        if not accepted:
            send_message(client, {
                "type": "error",
                "text": "This username is already taken."
            })
            return

        log_message(f"{username} connected.")

        send_message(client, {
            "type": "welcome",
            "text": f"Welcome {username}!"
        })

        broadcast({
            "type": "system",
            "text": f"{username} joined the messenger."
        }, sender=username)

        update_users()

        with clients_lock:
            users = list(clients.keys())

        broadcast({
            "type": "users",
            "users": users
        })

        for line in file:
            if not line:
                break

            try:
                message = json.loads(line)
            except json.JSONDecodeError:
                continue

            message_type = message.get("type")

            if message_type == "quit":
                break

            elif message_type == "list":
                with clients_lock:
                    users = list(clients.keys())

                send_message(client, {
                    "type": "users",
                    "users": users
                })

            elif message_type == "chat":
                text = str(message.get("text", ""))

                if not text.strip() or len(text) > 10000:
                    continue

                log_message(f"[public] {username}: {text}")

                broadcast({
                    "type": "chat",
                    "sender": username,
                    "text": text
                }, sender=username)

            elif message_type == "private":
                target = message.get("target")
                text = str(message.get("text", ""))

                if not text.strip() or len(text) > 10000:
                    continue

                with clients_lock:
                    target_client = clients.get(target)

                if target_client is None:
                    send_message(client, {
                        "type": "error",
                        "text": "The target user is not online."
                    })
                else:
                    success = send_message(target_client, {
                        "type": "private",
                        "sender": username,
                        "text": text
                    })

                    if success:
                        send_message(client, {
                            "type": "system",
                            "text": f"Private message delivered to {target}."
                        })
                    else:
                        send_message(client, {
                            "type": "error",
                            "text": "Sending the message failed."
                        })

    except (OSError, ConnectionError, json.JSONDecodeError):
        pass

    finally:
        if username is not None:
            remove_client(username, client)
        else:
            try:
                sock.close()
            except OSError:
                pass


def accept_clients():
    global server_running

    while server_running:
        try:
            client_socket, address = server_socket.accept()

        except socket.timeout:
            continue

        except OSError:
            break

        thread = threading.Thread(
            target=handle_client,
            args=(client_socket, address),
            daemon=True
        )

        thread.start()


def start_server():
    global server_socket, server_running

    if server_running:
        return

    try:
        server_socket = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):   # Windows
            server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        else:
            server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        server_socket.bind((HOST, PORT))
        server_socket.listen()
        server_socket.settimeout(1)

        server_running = True

        status_label.config(
            text=f"Status: server running | Port: {PORT}",
            fg="green"
        )

        start_button.config(state="disabled")
        stop_button.config(state="normal")

        add_log("Server started.")
        add_log("Waiting for clients...")

        threading.Thread(
            target=accept_clients,
            daemon=True
        ).start()

    except OSError as error:
        server_running = False
        messagebox.showerror("Error", str(error))


def stop_server():
    global server_running

    server_running = False

    if server_socket:
        try:
            server_socket.close()
        except OSError:
            pass

    with clients_lock:
        connected = list(clients.values())
        clients.clear()

    for client in connected:
        try:
            client["socket"].close()
        except OSError:
            pass

    show_users([])

    status_label.config(
        text="Status: server stopped",
        fg="red"
    )

    start_button.config(state="normal")
    stop_button.config(state="disabled")

    add_log("Server stopped.")


def close_window():
    stop_server()
    root.destroy()


# main window
root = tk.Tk()
root.title("TCP Chat Server")
root.geometry("750x500")
root.configure(bg="#eeeeee")

title = tk.Label(
    root,
    text="Multi-Client Chat Server",
    font=("Arial", 18, "bold"),
    bg="#eeeeee"
)
title.pack(pady=10)

status_label = tk.Label(
    root,
    text="Status: server stopped",
    fg="red",
    bg="#eeeeee",
    font=("Arial", 11)
)
status_label.pack(pady=5)

button_frame = tk.Frame(root, bg="#eeeeee")
button_frame.pack(pady=8)

start_button = tk.Button(
    button_frame,
    text="Start Server",
    width=15,
    command=start_server
)
start_button.pack(side=tk.LEFT, padx=5)

stop_button = tk.Button(
    button_frame,
    text="Stop Server",
    width=15,
    command=stop_server,
    state="disabled"
)
stop_button.pack(side=tk.LEFT, padx=5)

main_frame = tk.Frame(root, bg="#eeeeee")
main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

left_frame = tk.Frame(main_frame, bg="#eeeeee")
left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

tk.Label(
    left_frame,
    text="Server Activity Log",
    bg="#eeeeee",
    font=("Arial", 11, "bold")
).pack(pady=5)

output = tk.Text(
    left_frame,
    height=18,
    bg="white",
    font=("Arial", 10),
    state="disabled"
)
output.pack(fill=tk.BOTH, expand=True)

right_frame = tk.Frame(main_frame, bg="#eeeeee")
right_frame.pack(side=tk.RIGHT, fill=tk.Y, padx=10)

online_label = tk.Label(
    right_frame,
    text="Online users: 0",
    bg="#eeeeee",
    font=("Arial", 11, "bold")
)
online_label.pack(pady=5)

user_list = tk.Listbox(
    right_frame,
    width=20,
    height=18,
    font=("Arial", 10)
)
user_list.pack(fill=tk.Y, expand=True)

root.protocol("WM_DELETE_WINDOW", close_window)
root.mainloop()
