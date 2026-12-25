
import tkinter as tk
from tkinter import messagebox
import socket
import threading
import json

HOST = "127.0.0.1"
PORT = 5000

client_socket = None
send_lock = threading.Lock()
connected = False
username = ""


def send_message(message):
    global connected

    if not connected:
        return False

    try:
        data = json.dumps(
            message,
            ensure_ascii=False
        ) + "\n"

        with send_lock:
            client_socket.sendall(data.encode("utf-8"))

        return True

    except OSError:
        connected = False
        root.after(0, connection_lost)
        return False


def show_message(text):
    chat_output.config(state="normal")
    chat_output.insert(tk.END, text + "\n")
    chat_output.see(tk.END)
    chat_output.config(state="disabled")


def update_users(users):
    user_list.delete(0, tk.END)

    for user in users:
        user_list.insert(tk.END, user)


def handle_message(message):
    message_type = message.get("type")

    if message_type == "welcome":
        show_message("[system] " + message["text"])

    elif message_type == "system":
        show_message("[system] " + message["text"])

    elif message_type == "error":
        show_message("[error] " + message["text"])

    elif message_type == "users":
        update_users(message["users"])

    elif message_type == "chat":
        show_message(
            f"[public] {message['sender']}: {message['text']}"
        )

    elif message_type == "private":
        show_message(
            f"[private] {message['sender']}: {message['text']}"
        )


def receive_messages():
    global connected

    buffer = b""

    try:
        while connected:
            data = client_socket.recv(4096)

            if not data:
                break

            buffer += data

            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)

                if not line:
                    continue

                try:
                    message = json.loads(line.decode("utf-8"))

                    root.after(
                        0,
                        handle_message,
                        message
                    )

                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue

    except OSError:
        pass

    finally:
        connected = False
        root.after(0, connection_lost)


def connection_lost():
    global connected

    if connected:
        return

    status_label.config(
        text="Status: connection lost",
        fg="red"
    )

    connect_button.config(state="normal")
    send_button.config(state="disabled")
    message_entry.config(state="disabled")
    target_entry.config(state="disabled")

    show_message("[system] Connection to the server was lost.")


def connect_server():
    global client_socket, connected, username

    if connected:
        return

    username = username_entry.get().strip()

    if not username or len(username) > 20:
        messagebox.showwarning(
            "Error",
            "Username must be between 1 and 20 characters."
        )
        return

    connect_button.config(state="disabled")
    status_label.config(
        text="Status: connecting...",
        fg="orange"
    )

    threading.Thread(
        target=connect_worker,
        daemon=True
    ).start()


def connect_worker():
    global client_socket, connected

    try:
        new_socket = socket.socket(
            socket.AF_INET,
            socket.SOCK_STREAM
        )

        new_socket.connect((HOST, PORT))

        data = json.dumps({
            "type": "join",
            "username": username
        }, ensure_ascii=False) + "\n"

        new_socket.sendall(data.encode("utf-8"))

        client_socket = new_socket
        connected = True

        root.after(0, connection_success)

        threading.Thread(
            target=receive_messages,
            daemon=True
        ).start()

    except OSError as error:
        connected = False

        try:
            new_socket.close()
        except (OSError, UnboundLocalError):
            pass

        root.after(0, connection_failed, str(error))


def connection_success():
    status_label.config(
        text="Status: connected to server",
        fg="green"
    )

    connect_button.config(state="disabled")
    username_entry.config(state="disabled")

    send_button.config(state="normal")
    message_entry.config(state="normal")
    target_entry.config(state="normal")

    show_message("[system] Connection request sent.")


def connection_failed(error):
    status_label.config(
        text="Status: connection failed",
        fg="red"
    )

    connect_button.config(state="normal")

    messagebox.showerror(
        "Connection error",
        "Could not connect to the server.\n" + error
    )


def send_chat():
    text = message_entry.get().strip()
    target = target_entry.get().strip()

    if not text:
        return

    if not connected:
        return

    if target:
        success = send_message({
            "type": "private",
            "target": target,
            "text": text
        })

        if success:
            show_message(
                f"[you -> {target}] {text}"
            )

    else:
        success = send_message({
            "type": "chat",
            "text": text
        })

        if success:
            show_message(
                f"[you - public] {text}"
            )

    message_entry.delete(0, tk.END)


def request_users():
    send_message({"type": "list"})


def disconnect():
    global connected

    if connected:
        send_message({"type": "quit"})
        connected = False

        try:
            client_socket.close()
        except OSError:
            pass

    root.destroy()


# main window
root = tk.Tk()
root.title("TCP Chat Client")
root.geometry("750x520")
root.minsize(340, 300)
root.configure(bg="#eeeeee")

title = tk.Label(
    root,
    text="Multi-Client Chat",
    font=("Arial", 12, "bold"),
    bg="#eeeeee"
)
title.pack(pady=6)

# connection section
connection_frame = tk.Frame(root, bg="#eeeeee")
connection_frame.pack(fill=tk.X, padx=10, pady=5)
connection_frame.columnconfigure(3, weight=1)

tk.Label(
    connection_frame,
    text="Username:",
    bg="#eeeeee"
).grid(row=0, column=0, padx=5, sticky="w")

username_entry = tk.Entry(
    connection_frame,
    width=18
)
username_entry.grid(row=0, column=1, padx=5, sticky="ew")

connect_button = tk.Button(
    connection_frame,
    text="Connect",
    command=connect_server
)
connect_button.grid(row=0, column=2, padx=5, sticky="w")

status_label = tk.Label(
    connection_frame,
    text="Status: not connected",
    fg="red",
    bg="#eeeeee"
)
status_label.grid(row=0, column=4, padx=10, sticky="e")

# send section (packed early, pinned to the bottom, so it never disappears)
send_frame = tk.Frame(root, bg="#eeeeee")
send_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=10)
send_frame.columnconfigure(2, weight=1)

tk.Label(
    send_frame,
    text="To:",
    bg="#eeeeee"
).grid(row=0, column=0, padx=5, sticky="w")

target_entry = tk.Entry(
    send_frame,
    width=10,
    state="disabled"
)
target_entry.grid(row=0, column=1, padx=5, sticky="ew")

message_entry = tk.Entry(
    send_frame,
    state="disabled"
)
message_entry.grid(
    row=0,
    column=2,
    padx=5,
    sticky="ew"
)

send_button = tk.Button(
    send_frame,
    text="Send",
    command=send_chat,
    state="disabled"
)
send_button.grid(row=0, column=3, padx=5, sticky="e")

# main section (flexible middle area; absorbs all shrinking)
main_frame = tk.Frame(root, bg="#eeeeee")
main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

# users list (packed before the chat area so it keeps its space when narrow)
users_frame = tk.Frame(main_frame, bg="#eeeeee")
users_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=False, padx=(10, 0))

tk.Label(
    users_frame,
    text="Users",
    bg="#eeeeee",
    font=("Arial", 10, "bold")
).pack(pady=2)

user_list = tk.Listbox(
    users_frame,
    width=12,
    height=6,
    font=("Arial", 9)
)
user_list.pack(fill=tk.BOTH, expand=True)

refresh_button = tk.Button(
    users_frame,
    text="Refresh",
    command=request_users
)
refresh_button.pack(pady=2)

# messages box (the flexible part; shrinks instead of pushing others out)
chat_frame = tk.Frame(main_frame, bg="#eeeeee")
chat_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

tk.Label(
    chat_frame,
    text="Messages",
    bg="#eeeeee",
    font=("Arial", 10, "bold")
).pack(pady=2)

chat_output = tk.Text(
    chat_frame,
    width=24,
    height=6,
    bg="white",
    font=("Arial", 10),
    state="disabled"
)
chat_output.pack(fill=tk.BOTH, expand=True)

message_entry.bind(
    "<Return>",
    lambda event: send_chat()
)

# exit
root.protocol("WM_DELETE_WINDOW", disconnect)
root.mainloop()
