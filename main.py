import customtkinter as ctk
import sqlite3
import os
import shutil
import time
from tkinter import filedialog, messagebox

# -----------------------------
# WINDOW SETTINGS
# -----------------------------

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

app = ctk.CTk()
app.title("StudyMate - Learning App")
# -----------------------------
# BIOLOGY LESSON DATABASE
# -----------------------------

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

DB_PATH = os.path.join(BASE_DIR, "studymate.db")

IMAGE_FOLDER = os.path.join(BASE_DIR, "lesson_images")

os.makedirs(IMAGE_FOLDER, exist_ok=True)


def create_database():

    connection = sqlite3.connect(DB_PATH)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS lessons (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            image_path TEXT
        )
    """)

    connection.commit()
    connection.close()


create_database()
app.minsize(900, 600)

# -----------------------------
# COLORS
# -----------------------------

BG_COLOR = "#101827"
SIDEBAR_COLOR = "#172338"
CARD_COLOR = "#1D2B42"
BLUE_COLOR = "#3685F5"
TEXT_COLOR = "#FFFFFF"
MUTED_COLOR = "#AAB8CC"

app.configure(fg_color=BG_COLOR)

# FUNCTIONS

def show_message(message):
    status_label.configure(text=message)


def choose_lesson_image():
    file_path = filedialog.askopenfilename(
        title="Choose Lesson Image",
        filetypes=[
            ("Image Files", "*.png *.jpg *.jpeg *.gif *.bmp")
        ]
    )
    return file_path


def read_lesson(lesson):
    lesson_window = ctk.CTkToplevel(app)
    lesson_window.title(lesson[2])
    lesson_window.geometry("750x600")

    heading = ctk.CTkLabel(
        lesson_window,
        text=lesson[2],
        font=("Arial", 25, "bold")
    )
    heading.pack(pady=15)

    content_box = ctk.CTkTextbox(
        lesson_window,
        width=680,
        height=400
    )
    content_box.pack(padx=20, pady=10, fill="both", expand=True)
    content_box.insert("1.0", lesson[3])
    content_box.configure(state="disabled")

    if lesson[4]:
        def open_image():
            if os.path.exists(lesson[4]):
                os.startfile(lesson[4])
            else:
                messagebox.showerror("Error", "Image not found.")

        image_button = ctk.CTkButton(
            lesson_window,
            text="Open Lesson Image",
            command=open_image
        )
        image_button.pack(pady=10)


def delete_lesson(lesson_id):
    confirm = messagebox.askyesno(
        "Delete Lesson",
        "Are you sure you want to delete this lesson?"
    )

    if confirm:
        connection = sqlite3.connect(DB_PATH)
        connection.execute(
            "DELETE FROM lessons WHERE id = ?",
            (lesson_id,)
        )
        connection.commit()
        connection.close()


def open_subject(subject):
    subject_window = ctk.CTkToplevel(app)
    subject_window.title(subject + " - StudyMate")
    subject_window.geometry("850x650")

    heading = ctk.CTkLabel(
        subject_window,
        text=subject,
        font=("Arial", 28, "bold")
    )
    heading.pack(pady=20)

    tabs = ctk.CTkTabview(subject_window)
    tabs.pack(fill="both", expand=True, padx=20, pady=10)

    tabs.add("My Lessons")
    tabs.add("Add Lesson")

    lessons_tab = tabs.tab("My Lessons")
    add_tab = tabs.tab("Add Lesson")

    lesson_list = ctk.CTkScrollableFrame(lessons_tab)
    lesson_list.pack(fill="both", expand=True, padx=10, pady=10)

    def refresh_lessons():
        for widget in lesson_list.winfo_children():
            widget.destroy()

        connection = sqlite3.connect(DB_PATH)
        lessons = connection.execute(
            "SELECT id, subject, title, content, image_path "
            "FROM lessons WHERE subject = ? ORDER BY id DESC",
            (subject,)
        ).fetchall()
        connection.close()

        if not lessons:
            empty_label = ctk.CTkLabel(
                lesson_list,
                text="No lessons yet. Add your first lesson!"
            )
            empty_label.pack(pady=20)
            return

        for lesson in lessons:
            lesson_frame = ctk.CTkFrame(lesson_list)
            lesson_frame.pack(fill="x", padx=10, pady=8)

            title_label = ctk.CTkLabel(
                lesson_frame,
                text=lesson[2],
                font=("Arial", 17, "bold")
            )
            title_label.pack(side="left", padx=15, pady=12)

            read_button = ctk.CTkButton(
                lesson_frame,
                text="Read",
                width=80,
                command=lambda item=lesson: read_lesson(item)
            )
            read_button.pack(side="right", padx=5, pady=10)

            delete_button = ctk.CTkButton(
                lesson_frame,
                text="Delete",
                width=80,
                fg_color="#B83232",
                hover_color="#8B2020",
                command=lambda lesson_id=lesson[0]: (
                    delete_lesson(lesson_id),
                    refresh_lessons()
                )
            )
            delete_button.pack(side="right", padx=5, pady=10)

    title_label = ctk.CTkLabel(
        add_tab,
        text="Lesson Title"
    )
    title_label.pack(anchor="w", padx=20, pady=(20, 5))

    title_entry = ctk.CTkEntry(
        add_tab,
        placeholder_text="Enter your lesson title",
        width=600
    )
    title_entry.pack(padx=20, pady=5)

    content_label = ctk.CTkLabel(
        add_tab,
        text="Lesson Notes"
    )
    content_label.pack(anchor="w", padx=20, pady=(15, 5))

    content_text = ctk.CTkTextbox(
        add_tab,
        height=250
    )
    content_text.pack(fill="both", expand=True, padx=20, pady=5)

    selected_image = {"path": None}

    def attach_image():
        image_path = choose_lesson_image()

        if image_path:
            selected_image["path"] = image_path
            image_status.configure(text=os.path.basename(image_path))

    image_button = ctk.CTkButton(
        add_tab,
        text="Attach Image",
        command=attach_image
    )
    image_button.pack(pady=8)

    image_status = ctk.CTkLabel(
        add_tab,
        text="No image selected"
    )
    image_status.pack()

    def save_lesson():
        title = title_entry.get().strip()
        content = content_text.get("1.0", "end").strip()

        if not title or not content:
            messagebox.showwarning(
                "Missing Information",
                "Please enter both a lesson title and notes."
            )
            return

        image_path = None

        if selected_image["path"]:
            original_path = selected_image["path"]
            extension = os.path.splitext(original_path)[1]
            image_name = str(time.time_ns()) + extension
            image_path = os.path.join(IMAGE_FOLDER, image_name)

            shutil.copy(original_path, image_path)

        connection = sqlite3.connect(DB_PATH)
        connection.execute(
            "INSERT INTO lessons "
            "(subject, title, content, image_path) "
            "VALUES (?, ?, ?, ?)",
            (subject, title, content, image_path)
        )
        connection.commit()
        connection.close()

        messagebox.showinfo(
            "Saved",
            "Your lesson has been saved successfully!"
        )

        title_entry.delete(0, "end")
        content_text.delete("1.0", "end")
        selected_image["path"] = None
        image_status.configure(text="No image selected")

        refresh_lessons()
        tabs.set("My Lessons")

    save_button = ctk.CTkButton(
        add_tab,
        text="Save Lesson",
        command=save_lesson
    )
    save_button.pack(pady=15)

    refresh_lessons()



# -----------------------------
# SIDEBAR
# -----------------------------

sidebar = ctk.CTkFrame(
    app,
    width=220,
    corner_radius=0,
    fg_color=SIDEBAR_COLOR
)
sidebar.pack(side="left", fill="y")
sidebar.pack_propagate(False)

logo = ctk.CTkLabel(
    sidebar,
    text="📚 StudyMate",
    font=("Arial", 25, "bold"),
    text_color=TEXT_COLOR
)
logo.pack(pady=(35, 45))

# Navigation buttons

navigation = [
    "🏠  Dashboard",
    "📖  My Subjects",
    "🧠  Flashcards",
    "✏️  Quizzes",
    "📝  My Notes",
    "⏱️  Study Timer"
]

for item in navigation:
    button = ctk.CTkButton(
        sidebar,
        text=item,
        height=45,
        corner_radius=10,
        anchor="w",
        fg_color="transparent",
        hover_color="#2B3C56",
        text_color=TEXT_COLOR,
        font=("Arial", 14),
        command=lambda name=item: show_message(
            name + " selected"
        )
    )
    button.pack(fill="x", padx=15, pady=5)

# Sidebar footer

footer = ctk.CTkLabel(
    sidebar,
    text="Your journey to success!",
    text_color=MUTED_COLOR,
    font=("Arial", 12)
)
footer.pack(side="bottom", pady=25)


# -----------------------------
# MAIN CONTENT
# -----------------------------

main_frame = ctk.CTkFrame(
    app,
    fg_color=BG_COLOR,
    corner_radius=0
)
main_frame.pack(
    side="left",
    fill="both",
    expand=True,
    padx=30,
    pady=25
)

# Welcome heading

welcome = ctk.CTkLabel(
    main_frame,
    text="Welcome back! 👋",
    font=("Arial", 30, "bold"),
    text_color=TEXT_COLOR
)
welcome.pack(anchor="w", pady=(10, 5))

subtitle = ctk.CTkLabel(
    main_frame,
    text="Ready to learn something new today?",
    font=("Arial", 15),
    text_color=MUTED_COLOR
)
subtitle.pack(anchor="w", pady=(0, 25))


# -----------------------------
# STATISTICS
# -----------------------------

stats_frame = ctk.CTkFrame(
    main_frame,
    fg_color="transparent"
)
stats_frame.pack(fill="x", pady=10)

stats = [
    ("📚", "6", "Subjects"),
    ("🧠", "0", "Quizzes completed"),
    ("⏱️", "0 hrs", "Study time")
]

for icon, number, description in stats:
    card = ctk.CTkFrame(
        stats_frame,
        fg_color=CARD_COLOR,
        corner_radius=15
    )
    card.pack(
        side="left",
        fill="both",
        expand=True,
        padx=7
    )

    ctk.CTkLabel(
        card,
        text=icon,
        font=("Arial", 25)
    ).pack(pady=(15, 5))

    ctk.CTkLabel(
        card,
        text=number,
        font=("Arial", 25, "bold"),
        text_color=TEXT_COLOR
    ).pack()

    ctk.CTkLabel(
        card,
        text=description,
        font=("Arial", 12),
        text_color=MUTED_COLOR
    ).pack(pady=(5, 15))


# -----------------------------
# SUBJECT SECTION
# -----------------------------

subject_title = ctk.CTkLabel(
    main_frame,
    text="My Subjects",
    font=("Arial", 23, "bold"),
    text_color=TEXT_COLOR
)
subject_title.pack(anchor="w", pady=(30, 15))

subjects_frame = ctk.CTkFrame(
    main_frame,
    fg_color="transparent"
)
subjects_frame.pack(fill="x")

subjects = [
    ("🧬", "Biology"),
    ("⚗️", "Chemistry"),
    ("⚡", "Physics"),
    ("📐", "Mathematics"),
    ("📚", "English"),
    ("💻", "ICT")
]

for index, (icon, subject) in enumerate(subjects):

    row = index // 3
    column = index % 3

    subject_card = ctk.CTkFrame(
        subjects_frame,
        fg_color=CARD_COLOR,
        corner_radius=15
    )

    subject_card.grid(
        row=row,
        column=column,
        padx=7,
        pady=7,
        sticky="nsew"
    )

    ctk.CTkLabel(
        subject_card,
        text=icon,
        font=("Arial", 30)
    ).pack(pady=(15, 5))

    ctk.CTkLabel(
        subject_card,
        text=subject,
        font=("Arial", 16, "bold"),
        text_color=TEXT_COLOR
    ).pack(pady=5)

    ctk.CTkButton(
        subject_card,
        text="Open Subject",
        height=32,
        fg_color=BLUE_COLOR,
        hover_color="#2468C5",
        command=lambda s=subject: open_subject(s)
    ).pack(padx=15, pady=(5, 15))

for column in range(3):
    subjects_frame.grid_columnconfigure(
        column,
        weight=1
    )


# -----------------------------
# STATUS MESSAGE
# -----------------------------

status_label = ctk.CTkLabel(
    main_frame,
    text="Choose a subject to begin learning!",
    font=("Arial", 14),
    text_color=MUTED_COLOR
)
status_label.pack(anchor="w", pady=20)


# -----------------------------
# START APPLICATION
# -----------------------------

app.mainloop()
