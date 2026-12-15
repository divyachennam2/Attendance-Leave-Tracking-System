
import os
from datetime import datetime, date, timedelta
from flask import Flask, request, jsonify, render_template
from db import get_db_connection

FRONTEND_FOLDER = os.path.join(os.path.dirname(__file__), "Frontend")
app = Flask(__name__, template_folder=FRONTEND_FOLDER)


# HOME AND DASHBOARDS
@app.route("/")
def home():
    return render_template("login.html")


@app.route("/admin-dashboard")
def admin_dashboard():
    return render_template("admin_dashboard.html")


@app.route("/trainer-dashboard")
def trainer_dashboard():
    return render_template("trainer_dashboard.html")


@app.route("/learner-dashboard")
def learner_dashboard():
    return render_template("learner_dashboard.html")


# DATABASE TEST
@app.route("/test-db")
def test_db():
    conn = get_db_connection()
    conn.close()
    return jsonify({"message": "Database Connected Successfully"})


# LOGIN
@app.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT user_id, full_name, email, password_hash, role
            FROM users
            WHERE email = %s AND account_status = 'Active'
        """, (email,))

        user = cursor.fetchone()

        if user and user["password_hash"] == password:
            return jsonify({
                "success": True,
                "user_id": user["user_id"],
                "name": user["full_name"],
                "role": user["role"]
            })

        return jsonify({
            "success": False,
            "error": "Invalid email or password"
        }), 401

    finally:
        cursor.close()
        conn.close()


# ADMIN STATISTICS
@app.route("/admin-stats")
def admin_stats():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT
                (SELECT COUNT(*) FROM learners) AS total_learners,
                (SELECT COUNT(*) FROM trainers) AS total_trainers,
                (SELECT COUNT(*) FROM batches) AS total_batches,
                (SELECT COUNT(*) FROM leave_applications
                 WHERE leave_status = 'Pending') AS pending_leaves
        """)
        return jsonify(cursor.fetchone())

    finally:
        cursor.close()
        conn.close()


# ADMIN - VIEW LEARNERS
@app.route("/admin-learners", methods=["GET"])
def admin_learners():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT l.learner_id, u.full_name, u.email,
                   b.batch_name
            FROM learners l
            JOIN users u ON l.user_id = u.user_id
            LEFT JOIN learner_batches lb
                ON l.learner_id = lb.learner_id
                AND lb.assignment_status = 'Active'
            LEFT JOIN batches b ON lb.batch_id = b.batch_id
            ORDER BY l.learner_id
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# ADMIN - ADD LEARNER
@app.route("/admin-learners", methods=["POST"])
def add_learner():
    data = request.get_json(silent=True) or {}

    name = data.get("full_name")
    email = data.get("email")
    password = data.get("password")
    batch_id = data.get("batch_id")

    if not all([name, email, password, batch_id]):
        return jsonify({"error": "Please fill all learner details"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO users
            (full_name, email, password_hash, role, account_status)
            VALUES (%s, %s, %s, 'Learner', 'Active')
        """, (name, email, password))

        user_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO learners (user_id)
            VALUES (%s)
        """, (user_id,))

        learner_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO learner_batches
            (learner_id, batch_id, assigned_date, assignment_status)
            VALUES (%s, %s, CURDATE(), 'Active')
        """, (learner_id, batch_id))

        conn.commit()
        return jsonify({"message": "Learner added successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# ADMIN - VIEW TRAINERS
@app.route("/admin-trainers", methods=["GET"])
def admin_trainers():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT t.trainer_id, u.full_name, u.email
            FROM trainers t
            JOIN users u ON t.user_id = u.user_id
            ORDER BY t.trainer_id
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# ADMIN - ADD TRAINER
@app.route("/admin-trainers", methods=["POST"])
def add_trainer():
    data = request.get_json(silent=True) or {}

    name = data.get("full_name")
    email = data.get("email")
    password = data.get("password")

    if not all([name, email, password]):
        return jsonify({"error": "Please fill all trainer details"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO users
            (full_name, email, password_hash, role, account_status)
            VALUES (%s, %s, %s, 'Trainer', 'Active')
        """, (name, email, password))

        user_id = cursor.lastrowid

        cursor.execute("""
            INSERT INTO trainers (user_id)
            VALUES (%s)
        """, (user_id,))

        conn.commit()
        return jsonify({"message": "Trainer added successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# ADMIN - VIEW BATCHES
@app.route("/admin-all-batches", methods=["GET"])
def admin_all_batches():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT batch_id, batch_name, course_name,
                   DATE_FORMAT(start_date, '%Y-%m-%d') AS start_date,
                   DATE_FORMAT(end_date, '%Y-%m-%d') AS end_date
            FROM batches
            ORDER BY batch_id
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# ADMIN - ADD BATCH
@app.route("/admin-batches", methods=["POST"])
def add_batch():
    data = request.get_json(silent=True) or {}

    name = data.get("batch_name")
    course = data.get("course_name")
    start_date = data.get("start_date")
    end_date = data.get("end_date")

    if not all([name, course, start_date, end_date]):
        return jsonify({"error": "Please fill all batch details"}), 400

    if end_date < start_date:
        return jsonify({"error": "End date cannot be before start date"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO batches
            (batch_name, course_name, start_date, end_date, batch_status)
            VALUES (%s, %s, %s, %s, 'Active')
        """, (name, course, start_date, end_date))

        conn.commit()
        return jsonify({"message": "Batch added successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# ADMIN - ATTENDANCE REPORTS
@app.route("/admin-reports")
def admin_reports():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        today = date.today()

        # Monday, Tuesday, Wednesday, Friday, Saturday
        working_days = {0, 1, 2, 4, 5}

        cursor.execute("""
            SELECT
                lb.learner_id,
                lb.batch_id,
                lb.assigned_date,
                lb.end_date AS assignment_end_date,
                u.full_name AS learner_name,
                b.batch_name,
                b.start_date,
                b.end_date
            FROM learner_batches lb
            JOIN learners l ON lb.learner_id = l.learner_id
            JOIN users u ON l.user_id = u.user_id
            JOIN batches b ON lb.batch_id = b.batch_id
            WHERE lb.assignment_status = 'Active'
        """)

        assignments = cursor.fetchall()

        cursor.execute("SELECT holiday_date FROM holidays")
        holidays = {row["holiday_date"] for row in cursor.fetchall()}

        reports = []

        for item in assignments:
            start = max(item["start_date"], item["assigned_date"])
            end = min(item["end_date"], today)

            if item["assignment_end_date"]:
                end = min(end, item["assignment_end_date"])

            cursor.execute("""
                SELECT attendance_date, attendance_status
                FROM attendance
                WHERE learner_id = %s AND batch_id = %s
            """, (item["learner_id"], item["batch_id"]))

            records = {
                row["attendance_date"]: row["attendance_status"]
                for row in cursor.fetchall()
            }

            cursor.execute("""
                SELECT leave_type, from_date, to_date
                FROM leave_applications
                WHERE learner_id = %s
                  AND batch_id = %s
                  AND leave_status = 'Approved'
            """, (item["learner_id"], item["batch_id"]))

            approved_leaves = cursor.fetchall()

            present = 0
            absent = 0
            late = 0
            on_leave = 0
            total_records = 0
            countable_days = 0
            attended_days = 0

            current = start

            while current <= end:

                if current.weekday() in working_days and current not in holidays:

                    status = records.get(current)

                    if status is not None:
                        total_records += 1

                    leave_type = None

                    for leave in approved_leaves:
                        if leave["from_date"] <= current <= leave["to_date"]:
                            leave_type = leave["leave_type"]
                            break

                    if leave_type == "Full Day":
                        if status == "On Leave":
                            on_leave += 1

                        current += timedelta(days=1)
                        continue

                    day_weight = 0.5 if leave_type == "Half Day" else 1
                    countable_days += day_weight

                    if status == "Present":
                        present += 1
                        attended_days += day_weight

                    elif status == "Late":
                        late += 1
                        attended_days += day_weight

                    elif status == "Absent":
                        absent += 1

                    elif status == "On Leave":
                        on_leave += 1

                current += timedelta(days=1)

            percentage = (
                round((attended_days / countable_days) * 100, 2)
                if countable_days > 0 else 0
            )

            reports.append({
                "learner_name": item["learner_name"],
                "batch_name": item["batch_name"],
                "present": present,
                "absent": absent,
                "late": late,
                "on_leave": on_leave,
                "total_records": total_records,
                "countable_days": countable_days,
                "percentage": percentage
            })

        return jsonify(reports)

    finally:
        cursor.close()
        conn.close()


# ADMIN - ASSIGN TRAINER TO BATCH
@app.route("/admin-assign-trainer", methods=["POST"])
def admin_assign_trainer():
    data = request.get_json(silent=True) or {}
    trainer_id = data.get("trainer_id")
    batch_id = data.get("batch_id")

    if not trainer_id or not batch_id:
        return jsonify({"error": "Trainer and Batch are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT assignment_id FROM trainer_batches
            WHERE trainer_id = %s AND batch_id = %s
        """, (trainer_id, batch_id))

        if cursor.fetchone():
            return jsonify({"message": "Trainer already assigned to this batch"}), 409

        cursor.execute("""
            INSERT INTO trainer_batches
            (trainer_id, batch_id, assigned_date)
            VALUES (%s, %s, CURDATE())
        """, (trainer_id, batch_id))

        conn.commit()
        return jsonify({"message": "Trainer assigned successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# ADMIN - VIEW TRAINER ASSIGNMENTS
@app.route("/admin-trainer-assignments")
def admin_trainer_assignments():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT tb.assignment_id,
                   u.full_name AS trainer_name,
                   b.batch_name
            FROM trainer_batches tb
            JOIN trainers t ON tb.trainer_id = t.trainer_id
            JOIN users u ON t.user_id = u.user_id
            JOIN batches b ON tb.batch_id = b.batch_id
            ORDER BY tb.assignment_id DESC
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# ADMIN - VIEW ATTENDANCE
@app.route("/admin-attendance")
def admin_attendance():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT a.attendance_id,
                   u.full_name AS learner_name,
                   b.batch_name,
                   DATE_FORMAT(a.attendance_date, '%Y-%m-%d')
                       AS attendance_date,
                   a.attendance_status
            FROM attendance a
            JOIN learners l ON a.learner_id = l.learner_id
            JOIN users u ON l.user_id = u.user_id
            JOIN batches b ON a.batch_id = b.batch_id
            ORDER BY a.attendance_date DESC
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# ADMIN - ATTENDANCE CORRECTION
@app.route("/admin-correct-attendance", methods=["POST"])
def admin_correct_attendance():
    data = request.get_json(silent=True) or {}

    attendance_id = data.get("attendance_id")
    new_status = data.get("attendance_status")
    reason = data.get("reason", "")

    allowed = ["Present", "Absent", "Late", "On Leave"]

    if not attendance_id or new_status not in allowed:
        return jsonify({"error": "Valid attendance ID and status are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT attendance_status
            FROM attendance
            WHERE attendance_id = %s
        """, (attendance_id,))

        record = cursor.fetchone()

        if not record:
            return jsonify({"error": "Attendance record not found"}), 404

        old_status = record["attendance_status"]

        cursor.execute("""
            UPDATE attendance
            SET attendance_status = %s
            WHERE attendance_id = %s
        """, (new_status, attendance_id))

        cursor.execute("""
            INSERT INTO attendance_audit_logs
            (attendance_id, modified_by, old_status, new_status, change_reason)
            VALUES (%s, %s, %s, %s, %s)
        """, (attendance_id, 1, old_status, new_status, reason))

        conn.commit()
        return jsonify({"message": "Attendance corrected successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# ADMIN - VIEW LEAVE APPLICATIONS
@app.route("/admin-leave-applications")
def admin_leave_applications():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT la.leave_id,
                   u.full_name AS learner_name,
                   b.batch_name,
                   la.leave_type,
                   DATE_FORMAT(la.from_date, '%Y-%m-%d') AS from_date,
                   DATE_FORMAT(la.to_date, '%Y-%m-%d') AS to_date,
                   la.reason,
                   la.leave_status
            FROM leave_applications la
            JOIN learners l ON la.learner_id = l.learner_id
            JOIN users u ON l.user_id = u.user_id
            JOIN batches b ON la.batch_id = b.batch_id
            ORDER BY la.applied_at DESC
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# ADMIN - APPROVE OR REJECT LEAVE
@app.route("/admin-change-leave-status", methods=["POST"])
def admin_change_leave_status():
    data = request.get_json(silent=True) or {}

    leave_id = data.get("leave_id")
    status = data.get("status")

    if not leave_id or status not in ["Approved", "Rejected"]:
        return jsonify({"error": "Valid leave ID and status are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT learner_id, batch_id, leave_type,
                   from_date, to_date, leave_status
            FROM leave_applications
            WHERE leave_id = %s
        """, (leave_id,))

        leave = cursor.fetchone()

        if not leave:
            return jsonify({"error": "Leave application not found"}), 404

        if leave["leave_status"] != "Pending":
            return jsonify({"error": "This leave has already been processed"}), 400

        cursor.execute("""
            UPDATE leave_applications
            SET leave_status = %s
            WHERE leave_id = %s
        """, (status, leave_id))

        cursor.execute("""
            INSERT INTO leave_approvals
            (leave_id, approved_by, approval_status, remarks)
            VALUES (%s, %s, %s, %s)
        """, (leave_id, 1, status, "Processed by Admin"))

        if status == "Approved" and leave["leave_type"] == "Full Day":
            cursor.execute("""
                UPDATE attendance
                SET attendance_status = 'On Leave'
                WHERE learner_id = %s
                  AND batch_id = %s
                  AND attendance_date BETWEEN %s AND %s
            """, (
                leave["learner_id"],
                leave["batch_id"],
                leave["from_date"],
                leave["to_date"]
            ))

        conn.commit()
        return jsonify({"message": "Leave " + status.lower() + " successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# ADMIN - ADD HOLIDAY
@app.route("/admin-holidays", methods=["POST"])
def add_holiday():
    data = request.get_json(silent=True) or {}

    name = data.get("holiday_name")
    holiday_date = data.get("holiday_date")
    description = data.get("description", "")

    if not name or not holiday_date:
        return jsonify({"error": "Holiday name and date are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            INSERT INTO holidays (holiday_name, holiday_date, description)
            VALUES (%s, %s, %s)
        """, (name, holiday_date, description))

        conn.commit()
        return jsonify({"message": "Holiday added successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# ADMIN - VIEW HOLIDAYS
@app.route("/admin-holidays", methods=["GET"])
def get_holidays():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT holiday_id, holiday_name,
                   DATE_FORMAT(holiday_date, '%Y-%m-%d') AS holiday_date,
                   description
            FROM holidays
            ORDER BY holiday_date
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# TRAINER - ASSIGNED BATCHES
@app.route("/trainer-batches")
def trainer_batches():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT b.batch_id, b.batch_name, b.course_name,
                   b.start_date, b.end_date
            FROM trainer_batches tb
            JOIN batches b ON tb.batch_id = b.batch_id
            WHERE tb.trainer_id = 1
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# TRAINER - LEARNERS
@app.route("/trainer-learners")
def trainer_learners():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT l.learner_id, u.full_name, u.email,
                   lb.batch_id, b.batch_name
            FROM trainer_batches tb
            JOIN batches b ON tb.batch_id = b.batch_id
            JOIN learner_batches lb ON lb.batch_id = b.batch_id
            JOIN learners l ON l.learner_id = lb.learner_id
            JOIN users u ON u.user_id = l.user_id
            WHERE tb.trainer_id = 1
              AND lb.assignment_status = 'Active'
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# TRAINER - MARK ATTENDANCE
@app.route("/mark-attendance", methods=["POST"])
def mark_attendance():
    data = request.get_json(silent=True) or {}

    learner_id = data.get("learner_id")
    batch_id = data.get("batch_id")
    attendance_date = data.get("attendance_date")
    status = data.get("attendance_status")

    if not all([learner_id, batch_id, attendance_date, status]):
        return jsonify({"error": "Please provide all attendance details"}), 400

    if status not in ["Present", "Absent", "Late", "On Leave"]:
        return jsonify({"error": "Invalid attendance status"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT assignment_id
            FROM learner_batches
            WHERE learner_id = %s AND batch_id = %s
              AND assignment_status = 'Active'
        """, (learner_id, batch_id))

        if not cursor.fetchone():
            return jsonify({"error": "Learner is not assigned to this batch"}), 403

        cursor.execute("""
            INSERT INTO attendance
            (learner_id, batch_id, attendance_date, attendance_status, marked_by)
            VALUES (%s, %s, %s, %s, %s)
        """, (learner_id, batch_id, attendance_date, status, 2))

        conn.commit()
        return jsonify({"message": "Attendance marked successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# TRAINER - ATTENDANCE HISTORY
@app.route("/attendance-history")
def attendance_history():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT a.attendance_id, u.full_name, b.batch_name,
                   a.attendance_date, a.attendance_status, a.created_at
            FROM attendance a
            JOIN learners l ON a.learner_id = l.learner_id
            JOIN users u ON l.user_id = u.user_id
            JOIN batches b ON a.batch_id = b.batch_id
            JOIN trainer_batches tb ON tb.batch_id = a.batch_id
            WHERE tb.trainer_id = 1
            ORDER BY a.attendance_date DESC
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# TRAINER - VIEW LEAVES
@app.route("/trainer-leave-applications")
def trainer_leave_applications():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT la.leave_id, u.full_name AS learner_name,
                   b.batch_name, la.leave_type,
                   la.from_date, la.to_date, la.reason, la.leave_status
            FROM leave_applications la
            JOIN learners l ON la.learner_id = l.learner_id
            JOIN users u ON l.user_id = u.user_id
            JOIN batches b ON la.batch_id = b.batch_id
            JOIN trainer_batches tb ON tb.batch_id = la.batch_id
            WHERE tb.trainer_id = 1
            ORDER BY la.applied_at DESC
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


# TRAINER - UPDATE LEAVE STATUS
@app.route("/update-leave-status", methods=["POST"])
def update_leave_status():
    data = request.get_json(silent=True) or {}
    leave_id = data.get("leave_id")
    status = data.get("status")
    remarks = data.get("remarks", "")

    if not leave_id or status not in ["Approved", "Rejected"]:
        return jsonify({"error": "Valid leave ID and status are required"}), 400

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT learner_id, batch_id, leave_type,
                   from_date, to_date, leave_status
            FROM leave_applications
            WHERE leave_id = %s
        """, (leave_id,))

        leave = cursor.fetchone()

        if not leave or leave["leave_status"] != "Pending":
            return jsonify({"error": "Pending leave application not found"}), 404

        cursor.execute("""
            UPDATE leave_applications
            SET leave_status = %s
            WHERE leave_id = %s
        """, (status, leave_id))

        cursor.execute("""
            INSERT INTO leave_approvals
            (leave_id, approved_by, approval_status, remarks)
            VALUES (%s, %s, %s, %s)
        """, (leave_id, 2, status, remarks))

        if status == "Approved" and leave["leave_type"] == "Full Day":
            cursor.execute("""
                UPDATE attendance
                SET attendance_status = 'On Leave'
                WHERE learner_id = %s AND batch_id = %s
                  AND attendance_date BETWEEN %s AND %s
            """, (
                leave["learner_id"], leave["batch_id"],
                leave["from_date"], leave["to_date"]
            ))

        conn.commit()
        return jsonify({"message": "Leave " + status.lower() + " successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# LEARNER - ATTENDANCE
@app.route("/learner-attendance")
def learner_attendance():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT a.attendance_date, a.attendance_status, b.batch_name
            FROM attendance a
            JOIN batches b ON a.batch_id = b.batch_id
            WHERE a.learner_id = 1
            ORDER BY a.attendance_date DESC
        """)

        records = cursor.fetchall()
        countable = [r for r in records if r["attendance_status"] != "On Leave"]
        attended = sum(
            1 for r in countable
            if r["attendance_status"] in ["Present", "Late"]
        )
        total = len(countable)
        percentage = round(attended / total * 100, 2) if total else 0

        return jsonify({
            "percentage": percentage,
            "attended_days": attended,
            "total_days": total,
            "records": records
        })

    finally:
        cursor.close()
        conn.close()


# LEARNER - APPLY LEAVE
@app.route("/apply-leave", methods=["POST"])
def apply_leave():
    data = request.get_json(silent=True) or {}

    learner_id = 1
    batch_id = data.get("batch_id", 1)
    leave_type = data.get("leave_type")
    from_date = data.get("from_date")
    to_date = data.get("to_date")
    reason = data.get("reason")

    if not all([batch_id, leave_type, from_date, to_date, reason]):
        return jsonify({"error": "Please fill all leave details"}), 400

    if leave_type not in ["Full Day", "Half Day"]:
        return jsonify({"error": "Invalid leave type"}), 400

    try:
        start = datetime.strptime(from_date, "%Y-%m-%d").date()
        end = datetime.strptime(to_date, "%Y-%m-%d").date()

        if end < start:
            return jsonify({"error": "To Date cannot be before From Date"}), 400

        if leave_type == "Half Day" and start != end:
            return jsonify({"error": "Half Day leave must be for one date"}), 400

    except ValueError:
        return jsonify({"error": "Please enter valid dates"}), 400

    if not reason.strip():
        return jsonify({"error": "Please enter leave reason"}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    try:
        cursor.execute("""
            SELECT assignment_id FROM learner_batches
            WHERE learner_id = %s AND batch_id = %s
              AND assignment_status = 'Active'
        """, (learner_id, batch_id))

        if not cursor.fetchone():
            return jsonify({"error": "You are not assigned to this batch"}), 400

        cursor.execute("""
            SELECT leave_id FROM leave_applications
            WHERE learner_id = %s AND batch_id = %s
              AND leave_status IN ('Pending', 'Approved')
              AND from_date <= %s AND to_date >= %s
        """, (learner_id, batch_id, end, start))

        if cursor.fetchone():
            return jsonify({"error": "A pending or approved leave already exists"}), 409

        cursor.execute("""
            INSERT INTO leave_applications
            (learner_id, batch_id, leave_type, from_date, to_date, reason, leave_status)
            VALUES (%s, %s, %s, %s, %s, %s, 'Pending')
        """, (learner_id, batch_id, leave_type, start, end, reason.strip()))

        conn.commit()
        return jsonify({"message": "Leave application submitted successfully"})

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 500

    finally:
        cursor.close()
        conn.close()


# LEARNER - LEAVE HISTORY
@app.route("/learner-leaves")
def learner_leaves():
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute("""
            SELECT leave_id, leave_type, from_date, to_date,
                   reason, leave_status, applied_at
            FROM leave_applications
            WHERE learner_id = 1
            ORDER BY applied_at DESC
        """)
        return jsonify(cursor.fetchall())

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    app.run(debug=True)
