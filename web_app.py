
import sqlite3
import os
import uuid

from werkzeug.utils import secure_filename
from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    send_from_directory
)

app = Flask(__name__)

UPLOAD_FOLDER = os.path.join(app.root_path, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024

DATABASE = os.path.join(app.root_path, "studymate_content.db")


def get_db_connection():
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db():
    connection = get_db_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS subjects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS resources (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            category TEXT NOT NULL,
            title TEXT NOT NULL,
            drive_url TEXT NOT NULL,
            FOREIGN KEY (subject_id)
                REFERENCES subjects(id)
                ON DELETE CASCADE
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS flashcards (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject_id INTEGER NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            FOREIGN KEY (subject_id)
                REFERENCES subjects(id)
                ON DELETE CASCADE
        )
    """)

    connection.execute("""
        CREATE TABLE IF NOT EXISTS schedule_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            subject TEXT NOT NULL,
            task_date TEXT NOT NULL,
            description TEXT,
            completed INTEGER DEFAULT 0
        )
    """)

    initialized = connection.execute(
        "SELECT value FROM settings WHERE key = 'default_subjects_added'"
    ).fetchone()

    if initialized is None:
        default_subjects = [
            "Biology", "Chemistry", "Physics",
            "Mathematics", "English", "ICT"
        ]

        for subject in default_subjects:
            connection.execute(
                "INSERT OR IGNORE INTO subjects (name) VALUES (?)",
                (subject,)
            )

        connection.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?)",
            ("default_subjects_added", "yes")
        )

    connection.commit()
    connection.close()


# HOME PAGE
@app.route("/")
def home():
    connection = get_db_connection()
    subjects = connection.execute(
        "SELECT * FROM subjects ORDER BY id"
    ).fetchall()
    connection.close()

    return render_template("index.html", subjects=subjects)


# ADD SUBJECT
@app.route("/add_subject", methods=["POST"])
def add_subject():
    name = request.form.get("subject_name", "").strip()

    if name:
        connection = get_db_connection()
        try:
            connection.execute(
                "INSERT INTO subjects (name) VALUES (?)",
                (name,)
            )
            connection.commit()
        except sqlite3.IntegrityError:
            pass
        finally:
            connection.close()

    return redirect(url_for("home"))


# DELETE SUBJECT
@app.route("/delete_subject/<int:subject_id>", methods=["POST"])
def delete_subject(subject_id):
    connection = get_db_connection()

    files = connection.execute(
        "SELECT drive_url FROM resources WHERE subject_id = ?",
        (subject_id,)
    ).fetchall()

    connection.execute(
        "DELETE FROM subjects WHERE id = ?",
        (subject_id,)
    )

    connection.commit()
    connection.close()

    for file in files:
        file_path = os.path.join(
            app.config["UPLOAD_FOLDER"],
            file["drive_url"]
        )
        if os.path.isfile(file_path):
            os.remove(file_path)

    return redirect(url_for("home"))


# SUBJECT PAGE
@app.route("/subject/<int:subject_id>")
def subject_page(subject_id):
    connection = get_db_connection()
    subject = connection.execute(
        "SELECT * FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()
    connection.close()

    if subject is None:
        return "Subject not found", 404

    return render_template(
        "subject.html",
        subject_name=subject["name"],
        subject_id=subject["id"]
    )


# LESSONS PAGE
@app.route("/lessons/<int:subject_id>")
def lessons_page(subject_id):
    connection = get_db_connection()

    subject = connection.execute(
        "SELECT * FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()

    if subject is None:
        connection.close()
        return "Subject not found", 404

    lessons = connection.execute(
        """
        SELECT * FROM resources
        WHERE subject_id = ? AND category = ?
        ORDER BY id DESC
        """,
        (subject_id, "lesson")
    ).fetchall()

    connection.close()

    return render_template(
        "lessons.html",
        subject=subject,
        lessons=lessons
    )


# ADD LESSONS
@app.route("/add_lesson/<int:subject_id>", methods=["POST"])
def add_lesson(subject_id):
    title = request.form.get("title", "").strip()
    uploaded_files = request.files.getlist("lesson_files")

    if not title or not uploaded_files:
        return "Please enter a title and choose files.", 400

    connection = get_db_connection()
    subject = connection.execute(
        "SELECT * FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()

    if subject is None:
        connection.close()
        return "Subject not found.", 404

    saved_files = []

    try:
        for uploaded_file in uploaded_files:
            if not uploaded_file or not uploaded_file.filename:
                continue

            original_name = secure_filename(uploaded_file.filename)
            if not original_name:
                continue

            saved_name = uuid.uuid4().hex + "_" + original_name
            file_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                saved_name
            )

            uploaded_file.save(file_path)
            saved_files.append(file_path)

            connection.execute(
                """
                INSERT INTO resources
                (subject_id, category, title, drive_url)
                VALUES (?, ?, ?, ?)
                """,
                (subject_id, "lesson", title, saved_name)
            )

        if not saved_files:
            connection.rollback()
            return "No valid files were selected.", 400

        connection.commit()

    except Exception:
        connection.rollback()
        for file_path in saved_files:
            if os.path.isfile(file_path):
                os.remove(file_path)
        raise

    finally:
        connection.close()

    return redirect(url_for("lessons_page", subject_id=subject_id))


# DELETE LESSON
@app.route("/delete_lesson/<int:lesson_id>", methods=["POST"])
def delete_lesson(lesson_id):
    connection = get_db_connection()

    lesson = connection.execute(
        """
        SELECT * FROM resources
        WHERE id = ? AND category = ?
        """,
        (lesson_id, "lesson")
    ).fetchone()

    if lesson is None:
        connection.close()
        return "Lesson not found.", 404

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        lesson["drive_url"]
    )

    connection.execute(
        "DELETE FROM resources WHERE id = ?",
        (lesson_id,)
    )
    connection.commit()
    connection.close()

    if os.path.isfile(file_path):
        os.remove(file_path)

    return redirect(
        url_for("lessons_page", subject_id=lesson["subject_id"])
    )


# TESTS PAGE
@app.route("/tests/<int:subject_id>")
def tests_page(subject_id):
    connection = get_db_connection()

    subject = connection.execute(
        "SELECT * FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()

    if subject is None:
        connection.close()
        return "Subject not found.", 404

    tests = connection.execute(
        """
        SELECT * FROM resources
        WHERE subject_id = ? AND category = ?
        ORDER BY id DESC
        """,
        (subject_id, "test")
    ).fetchall()

    connection.close()

    return render_template(
        "tests.html",
        subject=subject,
        tests=tests
    )


# ADD TESTS
@app.route("/add_test/<int:subject_id>", methods=["POST"])
def add_test(subject_id):
    title = request.form.get("title", "").strip()
    uploaded_files = request.files.getlist("test_files")

    if not title or not uploaded_files:
        return "Please enter a title and choose files.", 400

    connection = get_db_connection()
    subject = connection.execute(
        "SELECT * FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()

    if subject is None:
        connection.close()
        return "Subject not found.", 404

    saved_files = []

    try:
        for uploaded_file in uploaded_files:
            if not uploaded_file or not uploaded_file.filename:
                continue

            original_name = secure_filename(uploaded_file.filename)
            if not original_name:
                continue

            saved_name = uuid.uuid4().hex + "_" + original_name
            file_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                saved_name
            )

            uploaded_file.save(file_path)
            saved_files.append(file_path)

            connection.execute(
                """
                INSERT INTO resources
                (subject_id, category, title, drive_url)
                VALUES (?, ?, ?, ?)
                """,
                (subject_id, "test", title, saved_name)
            )

        if not saved_files:
            connection.rollback()
            return "No valid files were selected.", 400

        connection.commit()

    except Exception:
        connection.rollback()
        for file_path in saved_files:
            if os.path.isfile(file_path):
                os.remove(file_path)
        raise

    finally:
        connection.close()

    return redirect(url_for("tests_page", subject_id=subject_id))


# DELETE TEST
@app.route("/delete_test/<int:test_id>", methods=["POST"])
def delete_test(test_id):
    connection = get_db_connection()

    test = connection.execute(
        """
        SELECT * FROM resources
        WHERE id = ? AND category = ?
        """,
        (test_id, "test")
    ).fetchone()

    if test is None:
        connection.close()
        return "Test not found.", 404

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        test["drive_url"]
    )

    connection.execute(
        "DELETE FROM resources WHERE id = ?",
        (test_id,)
    )
    connection.commit()
    connection.close()

    if os.path.isfile(file_path):
        os.remove(file_path)

    return redirect(
        url_for("tests_page", subject_id=test["subject_id"])
    )


# FLASHCARDS PAGE
@app.route("/flashcards/<int:subject_id>")
def flashcards_page(subject_id):
    connection = get_db_connection()

    subject = connection.execute(
        "SELECT * FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()

    if subject is None:
        connection.close()
        return "Subject not found.", 404

    flashcards = connection.execute(
        """
        SELECT * FROM flashcards
        WHERE subject_id = ?
        ORDER BY id DESC
        """,
        (subject_id,)
    ).fetchall()

    connection.close()

    return render_template(
        "flashcards.html",
        subject=subject,
        flashcards=flashcards
    )


# ADD FLASHCARD
@app.route("/add_flashcard/<int:subject_id>", methods=["POST"])
def add_flashcard(subject_id):
    question = request.form.get("question", "").strip()
    answer = request.form.get("answer", "").strip()

    if not question or not answer:
        return "Please enter both a question and an answer.", 400

    connection = get_db_connection()
    subject = connection.execute(
        "SELECT id FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()

    if subject is None:
        connection.close()
        return "Subject not found.", 404

    connection.execute(
        """
        INSERT INTO flashcards (subject_id, question, answer)
        VALUES (?, ?, ?)
        """,
        (subject_id, question, answer)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("flashcards_page", subject_id=subject_id))


# DELETE FLASHCARD
@app.route("/delete_flashcard/<int:flashcard_id>", methods=["POST"])
def delete_flashcard(flashcard_id):
    connection = get_db_connection()

    flashcard = connection.execute(
        "SELECT * FROM flashcards WHERE id = ?",
        (flashcard_id,)
    ).fetchone()

    if flashcard is None:
        connection.close()
        return "Flashcard not found.", 404

    subject_id = flashcard["subject_id"]

    connection.execute(
        "DELETE FROM flashcards WHERE id = ?",
        (flashcard_id,)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("flashcards_page", subject_id=subject_id))


# PAST PAPERS PAGE
@app.route("/past_papers/<int:subject_id>")
def past_papers_page(subject_id):
    connection = get_db_connection()

    subject = connection.execute(
        "SELECT * FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()

    if subject is None:
        connection.close()
        return "Subject not found.", 404

    past_papers = connection.execute(
        """
        SELECT * FROM resources
        WHERE subject_id = ? AND category = ?
        ORDER BY id DESC
        """,
        (subject_id, "past_paper")
    ).fetchall()

    connection.close()

    return render_template(
        "past_papers.html",
        subject=subject,
        past_papers=past_papers
    )


# ADD PAST PAPERS
@app.route("/add_past_paper/<int:subject_id>", methods=["POST"])
def add_past_paper(subject_id):
    title = request.form.get("title", "").strip()
    uploaded_files = request.files.getlist("past_paper_files")

    if not title or not uploaded_files:
        return "Please enter a title and choose files.", 400

    connection = get_db_connection()
    subject = connection.execute(
        "SELECT * FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()

    if subject is None:
        connection.close()
        return "Subject not found.", 404

    saved_files = []

    try:
        for uploaded_file in uploaded_files:
            if not uploaded_file or not uploaded_file.filename:
                continue

            original_name = secure_filename(uploaded_file.filename)
            if not original_name:
                continue

            saved_name = uuid.uuid4().hex + "_" + original_name
            file_path = os.path.join(
                app.config["UPLOAD_FOLDER"],
                saved_name
            )

            uploaded_file.save(file_path)
            saved_files.append(file_path)

            connection.execute(
                """
                INSERT INTO resources
                (subject_id, category, title, drive_url)
                VALUES (?, ?, ?, ?)
                """,
                (subject_id, "past_paper", title, saved_name)
            )

        if not saved_files:
            connection.rollback()
            return "No valid files were selected.", 400

        connection.commit()

    except Exception:
        connection.rollback()
        for file_path in saved_files:
            if os.path.isfile(file_path):
                os.remove(file_path)
        raise

    finally:
        connection.close()

    return redirect(
        url_for("past_papers_page", subject_id=subject_id)
    )


# DELETE PAST PAPER
@app.route("/delete_past_paper/<int:past_paper_id>", methods=["POST"])
def delete_past_paper(past_paper_id):
    connection = get_db_connection()

    paper = connection.execute(
        """
        SELECT * FROM resources
        WHERE id = ? AND category = ?
        """,
        (past_paper_id, "past_paper")
    ).fetchone()

    if paper is None:
        connection.close()
        return "Past paper not found.", 404

    subject_id = paper["subject_id"]

    file_path = os.path.join(
        app.config["UPLOAD_FOLDER"],
        paper["drive_url"]
    )

    connection.execute(
        "DELETE FROM resources WHERE id = ?",
        (past_paper_id,)
    )

    connection.commit()
    connection.close()

    if os.path.isfile(file_path):
        os.remove(file_path)

    return redirect(
        url_for("past_papers_page", subject_id=subject_id)
    )


# STUDY SCHEDULE PAGE
@app.route("/schedule")
def schedule_page():
    connection = get_db_connection()

    subjects = connection.execute(
        "SELECT * FROM subjects ORDER BY name"
    ).fetchall()

    tasks = connection.execute(
        "SELECT * FROM schedule_tasks ORDER BY task_date ASC, id DESC"
    ).fetchall()

    connection.close()

    return render_template(
        "schedule.html",
        subjects=subjects,
        tasks=tasks
    )


# ADD SCHEDULE TASK
@app.route("/add_schedule_task", methods=["POST"])
def add_schedule_task():
    title = request.form.get("title", "").strip()
    subject = request.form.get("subject", "").strip()
    task_date = request.form.get("task_date", "").strip()
    description = request.form.get("description", "").strip()

    if not title or not subject or not task_date:
        return "Please enter a task title, subject and date.", 400

    connection = get_db_connection()

    existing_subject = connection.execute(
        "SELECT id FROM subjects WHERE name = ?",
        (subject,)
    ).fetchone()

    if existing_subject is None:
        connection.close()
        return "Please choose a valid subject.", 400

    connection.execute(
        """
        INSERT INTO schedule_tasks
        (title, subject, task_date, description)
        VALUES (?, ?, ?, ?)
        """,
        (title, subject, task_date, description)
    )

    connection.commit()
    connection.close()

    return redirect(url_for("schedule_page"))


# COMPLETE SCHEDULE TASK
@app.route("/complete_schedule_task/<int:task_id>", methods=["POST"])
def complete_schedule_task(task_id):
    connection = get_db_connection()
    connection.execute(
        "UPDATE schedule_tasks SET completed = 1 WHERE id = ?",
        (task_id,)
    )
    connection.commit()
    connection.close()

    return redirect(url_for("schedule_page"))


# DELETE SCHEDULE TASK
@app.route("/delete_schedule_task/<int:task_id>", methods=["POST"])
def delete_schedule_task(task_id):
    connection = get_db_connection()
    connection.execute(
        "DELETE FROM schedule_tasks WHERE id = ?",
        (task_id,)
    )
    connection.commit()
    connection.close()

    return redirect(url_for("schedule_page"))


# SEARCH ALL FOUR SUBJECT SECTIONS
@app.route("/search_subject/<int:subject_id>")
def search_subject(subject_id):
    query = request.args.get("q", "").strip()

    connection = get_db_connection()

    subject = connection.execute(
        "SELECT * FROM subjects WHERE id = ?",
        (subject_id,)
    ).fetchone()

    if subject is None:
        connection.close()
        return "Subject not found.", 404

    search_term = f"%{query}%"

    resources = connection.execute(
        """
        SELECT * FROM resources
        WHERE subject_id = ?
        AND title LIKE ?
        ORDER BY id DESC
        """,
        (subject_id, search_term)
    ).fetchall()

    flashcards = connection.execute(
        """
        SELECT * FROM flashcards
        WHERE subject_id = ?
        AND (question LIKE ? OR answer LIKE ?)
        ORDER BY id DESC
        """,
        (subject_id, search_term, search_term)
    ).fetchall()

    connection.close()

    return render_template(
        "search_results.html",
        subject=subject,
        query=query,
        resources=resources,
        flashcards=flashcards
    )


# OPEN OR DOWNLOAD UPLOADED FILE
@app.route("/uploads/<filename>")
def uploaded_file(filename):
    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        filename,
        as_attachment=True
    )


# TIMER
@app.route("/timer")
def timer_page():
    return render_template("timer.html")


# RUN STUDYMATE
if __name__ == "__main__":
    init_db()
    app.run(debug=True)
