import os
import mysql.connector
from dotenv import load_dotenv
from mysql.connector import cursor

load_dotenv()

def get_db_connection():
    required = {
        "DB_HOST": os.getenv("DB_HOST"),
        "DB_USER": os.getenv("DB_USER"),
        "DB_PASSWORD": os.getenv("DB_PASSWORD"),
        "DB_NAME": os.getenv("DB_NAME"),
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise RuntimeError(
            "Missing required MySQL environment variable(s): " + ", ".join(missing)
        )

    return mysql.connector.connect(
        host=required["DB_HOST"],
        user=required["DB_USER"],
        password=required["DB_PASSWORD"],
        database=required["DB_NAME"]
    )

def check_admin(username):
    connection = get_db_connection()
    cursor =connection.cursor(dictionary=True)
    cursor.execute("select * from admin where username=%s",(username,))
    datas=cursor.fetchone()
    cursor.close()
    connection.close()
    return datas

def check_db(username):
    connection=get_db_connection()
    cursor=connection.cursor(dictionary=True)
    cursor.execute("select * from users where username=%s",(username,))
    datas=cursor.fetchone()
    cursor.close()
    connection.close()
    return datas

def store_user(username,name,password):
    connection=get_db_connection()
    cursor=connection.cursor()
    cursor.execute("select * from users where username=%s",(username,))
    datas=cursor.fetchone()
    if datas:
        cursor.close()
        connection.close()
        return True
    query="insert into users (name,username,password) values (%s,%s,%s)"
    values=name,username,password
    cursor.execute(query,values)
    connection.commit()
    cursor.close()
    connection.close()
    return False
def store_items(user_id,name,description,verification_description,location,date,number,status,img_location=None):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor()
        query="insert into items (user_id, item_name, item_description, verification_description, location, date, image_location, mobile_number, status) values(%s,%s,%s,%s,%s,%s,%s,%s,%s)"
        values=user_id,name,description,verification_description,location,date,img_location,number,status
        cursor.execute(query,values)
        connection.commit()
    finally:
        if cursor:
            cursor.close()
        connection.close()
    return True
def get_all_item():
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        query="""
            SELECT * FROM items
            WHERE approval_status=%s
              AND lifecycle_status='active'
              AND status NOT IN ('claimed','clamied')
              AND NOT EXISTS (
                  SELECT 1 FROM founders f
                  WHERE f.item_id=items.id AND f.status IN ('matched','returned','approved')
              )
            ORDER BY created_at DESC
        """
        cursor.execute(query,("approved",))
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()
def search_items(keyword=None,status=None):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        query="""
            SELECT * FROM items
            WHERE approval_status=%s
              AND lifecycle_status='active'
              AND status NOT IN ('claimed','clamied')
              AND NOT EXISTS (
                  SELECT 1 FROM founders f
                  WHERE f.item_id=items.id AND f.status IN ('matched','returned','approved')
              )
        """
        values=["approved"]
        if keyword:
            query+=""" AND (
                item_name LIKE %s
                OR item_description LIKE %s
                OR location LIKE %s
            )"""
            values.extend([f"%{keyword}%",f"%{keyword}%",f"%{keyword}%"])
        if status in ("lost","found"):
            query+=" AND status=%s"
            values.append(status)
        elif status in ("claimed","clamied"):
            query+=" AND 1=0"
        query+=" ORDER BY created_at DESC"
        cursor.execute(query,values)
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()
def store_proof(item_id,proof,user_id,proof_file=None):
    connection=get_db_connection()
    cursor=None
    try:
        connection.start_transaction()
        cursor=connection.cursor(dictionary=True)
        cursor.execute(
            "SELECT id,user_id,status,approval_status,lifecycle_status FROM items WHERE id=%s FOR UPDATE",
            (item_id,)
        )
        item=cursor.fetchone()

        if not item:
            connection.rollback()
            return "missing"
        if item["approval_status"] != "approved":
            connection.rollback()
            return "unapproved"
        if item["lifecycle_status"] != "active":
            connection.rollback()
            return "unavailable"
        if item["status"] in ("claimed","clamied"):
            connection.rollback()
            return "claimed"
        if item["status"] != "found":
            connection.rollback()
            return "unavailable"
        if str(item["user_id"]) == str(user_id):
            connection.rollback()
            return "own_item"

        cursor.execute(
            "SELECT id FROM claims WHERE item_id=%s AND status IN ('approved','claimed') LIMIT 1",
            (item_id,)
        )
        if cursor.fetchone():
            connection.rollback()
            return "claimed"
        cursor.execute(
            "SELECT id FROM claims WHERE item_id=%s AND claimant_id=%s AND status='pending' LIMIT 1",
            (item_id,user_id)
        )
        if cursor.fetchone():
            connection.rollback()
            return "duplicate"

        cursor.execute(
            "INSERT INTO claims (item_id,claimant_id,proof_description,proof_file,status) "
            "VALUES (%s,%s,%s,%s,'pending')",
            (item_id,user_id,proof,proof_file)
        )
        connection.commit()
        return "created"
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        connection.close()

def get_user_claims(user_id):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT c.id AS claim_id,c.status AS claim_status,c.created_at,
                i.id AS item_id,i.item_name,i.location AS item_location,i.status AS item_status
            FROM claims c
            JOIN items i ON i.id=c.item_id
            WHERE c.claimant_id=%s
            ORDER BY c.created_at DESC,c.id DESC
        """,(user_id,))
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()

def get_claim_proof_file(claim_id):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor()
        cursor.execute("SELECT proof_file FROM claims WHERE id=%s",(claim_id,))
        row=cursor.fetchone()
        return row[0] if row else None
    finally:
        if cursor:
            cursor.close()
        connection.close()

def update_claim_status(claim_id,new_status):
    if new_status not in ("approved","rejected"):
        raise ValueError("Invalid claim status")

    connection=get_db_connection()
    cursor=None
    try:
        connection.start_transaction()
        cursor=connection.cursor(dictionary=True)
        cursor.execute("SELECT item_id FROM claims WHERE id=%s",(claim_id,))
        initial=cursor.fetchone()
        if not initial:
            connection.rollback()
            return "missing"

        item_id=initial["item_id"]
        # Serializes all reviews for an item and matches the submission lock order.
        cursor.execute(
            "SELECT id,status,approval_status,lifecycle_status FROM items WHERE id=%s FOR UPDATE",
            (item_id,)
        )
        item=cursor.fetchone()
        cursor.execute("SELECT status FROM claims WHERE id=%s FOR UPDATE",(claim_id,))
        claim=cursor.fetchone()
        if not claim:
            connection.rollback()
            return "missing"
        if claim["status"] != "pending":
            connection.rollback()
            return "not_pending"

        if new_status == "approved":
            if (not item or item["approval_status"] != "approved" or item["status"] != "found"
                    or item["lifecycle_status"] != "active"):

                connection.rollback()
                return "unavailable"
            cursor.execute(
                "SELECT id FROM claims WHERE item_id=%s AND id<>%s "
                "AND status IN ('approved','claimed') LIMIT 1",
                (item_id,claim_id)
            )
            if cursor.fetchone():
                connection.rollback()
                return "already_claimed"

            cursor.execute(
                "UPDATE claims SET status='approved' WHERE id=%s AND status='pending'",
                (claim_id,)
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return "not_pending"
            cursor.execute(
                "UPDATE items SET status='clamied' "
                "WHERE id=%s AND approval_status='approved' AND status='found'",
                (item_id,)
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return "unavailable"
        else:
            cursor.execute(
                "UPDATE claims SET status='rejected' WHERE id=%s AND status='pending'",
                (claim_id,)
            )
            if cursor.rowcount != 1:
                connection.rollback()
                return "not_pending"

        connection.commit()
        return "updated"
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        connection.close()
def store_founder(user_id,item_id,number,location,description):
    connection=get_db_connection()
    cursor=None
    try:
        connection.start_transaction()
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id,user_id,status,approval_status,lifecycle_status
            FROM items
            WHERE id=%s
            FOR UPDATE
        """,(item_id,))
        item=cursor.fetchone()
        if not item:
            connection.rollback()
            return "missing"
        if item["user_id"] == user_id:
            connection.rollback()
            return "own_item"
        if item["status"] != "lost" or item["approval_status"] != "approved" or item["lifecycle_status"] != "active":
            connection.rollback()
            return "unavailable"

        cursor.execute("""
            SELECT id,status FROM founders
            WHERE item_id=%s AND founder_id=%s
            ORDER BY id DESC
            LIMIT 1
        """,(item_id,user_id))
        previous=cursor.fetchone()
        if previous:
            if previous["status"] in ("reported","pending","matched","returned","approved"):
                connection.rollback()
                return "duplicate"

        cursor.execute("""
            INSERT INTO founders
                (item_id,founder_id,mobile_number,location,proof_description,status)
            VALUES (%s,%s,%s,%s,%s,'reported')
        """,(item_id,user_id,number,location,description))
        connection.commit()
        return "created"
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        connection.close()

def get_founder_submissions(founder_status=""):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        query="""
            SELECT f.id AS founder_id,f.item_id,f.founder_id AS submitting_user_id,f.mobile_number,
                f.location,f.proof_description,f.status,f.created_at,
                i.item_name,i.item_description,i.location AS item_location,i.date AS item_date,
                i.status AS item_status,i.approval_status AS item_approval_status,
                u.name AS founder_name,u.username AS founder_username
            FROM founders f
            JOIN items i ON i.id=f.item_id
            JOIN users u ON u.id=f.founder_id
            WHERE 1=1
        """
        values=[]
        if founder_status:
            if founder_status=="pending":
                query+=" AND f.status IN ('reported','pending')"
            elif founder_status=="approved":
                query+=" AND f.status IN ('matched','returned','approved')"
            elif founder_status=="rejected":
                query+=" AND f.status='rejected'"
        query+=" ORDER BY CASE WHEN f.status IN ('reported','pending') THEN 0 ELSE 1 END,f.created_at DESC,f.id DESC"
        cursor.execute(query,values)
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()

def get_user_founders(user_id):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT f.id AS founder_id,f.item_id,f.status,f.created_at,f.location,
                i.item_name,i.status AS item_status
            FROM founders f
            JOIN items i ON i.id=f.item_id
            WHERE f.founder_id=%s
            ORDER BY f.created_at DESC,f.id DESC
        """,(user_id,))
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()

def review_founder_submission(founder_id,action):
    if action not in ("approve","reject"):
        raise ValueError("Invalid founder review action")
    connection=get_db_connection()
    cursor=None
    try:
        connection.start_transaction()
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id,status FROM founders
            WHERE id=%s
            FOR UPDATE
        """,(founder_id,))
        submission=cursor.fetchone()
        if not submission:
            connection.rollback()
            return "missing"
        if submission["status"] not in ("reported","pending"):
            connection.rollback()
            return "not_pending"
        new_status="matched" if action=="approve" else "rejected"
        cursor.execute("""
            UPDATE founders SET status=%s
            WHERE id=%s AND status IN ('reported','pending')
        """,(new_status,founder_id))
        if cursor.rowcount!=1:
            connection.rollback()
            return "not_pending"
        connection.commit()
        return "updated"
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        connection.close()

def get_user_reports(user_id):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id AS report_id,item_name,item_description,verification_description,status,
                approval_status,lifecycle_status,removal_request_status,removal_request_reason,
                location,date,mobile_number,image_location,created_at,
                EXISTS (
                    SELECT 1 FROM founders f
                    WHERE f.item_id=items.id AND f.status IN ('matched','returned','approved')
                ) AS found_completion
            FROM items
            WHERE user_id=%s
            ORDER BY created_at DESC,id DESC
        """,(user_id,))
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()

def request_report_removal(report_id,user_id,reason):
    reason=reason.strip() if reason else ""
    if not reason:
        return "invalid"
    if len(reason)>2000:
        return "invalid"
    connection=get_db_connection()
    cursor=None
    try:
        connection.start_transaction()
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id,user_id,lifecycle_status,removal_request_status
            FROM items
            WHERE id=%s AND user_id=%s
            FOR UPDATE
        """,(report_id,user_id))
        report=cursor.fetchone()
        if not report:
            connection.rollback()
            return "missing"
        if report["lifecycle_status"] != "active":
            connection.rollback()
            return "not_active"
        if report["removal_request_status"] == "pending":
            connection.rollback()
            return "already_pending"
        cursor.execute("""
            UPDATE items
            SET removal_request_status='pending',removal_request_reason=%s
            WHERE id=%s AND user_id=%s AND lifecycle_status='active'
        """,(reason,report_id,user_id))
        if cursor.rowcount != 1:
            connection.rollback()
            return "not_active"
        connection.commit()
        return "requested"
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        connection.close()

def get_removal_requests():
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT i.id AS report_id,i.item_name,i.item_description,i.status,i.approval_status,
                i.lifecycle_status,i.removal_request_status,i.removal_request_reason,
                i.location,i.date,i.image_location,i.created_at,
                u.id AS requester_id,u.name AS requester_name,u.username AS requester_username
            FROM items i
            JOIN users u ON u.id=i.user_id
            WHERE i.removal_request_status='pending'
            ORDER BY i.created_at DESC,i.id DESC
        """)
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()

def review_removal_request(report_id,action):
    if action not in ("approve","reject"):
        raise ValueError("Invalid removal action")
    connection=get_db_connection()
    cursor=None
    try:
        connection.start_transaction()
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id,removal_request_status,lifecycle_status
            FROM items
            WHERE id=%s
            FOR UPDATE
        """,(report_id,))
        report=cursor.fetchone()
        if not report:
            connection.rollback()
            return "missing"
        if report["removal_request_status"] != "pending":
            connection.rollback()
            return "not_pending"
        if action=="approve":
            cursor.execute("""
                UPDATE items
                SET removal_request_status='approved',lifecycle_status='removed'
                WHERE id=%s AND removal_request_status='pending'
            """,(report_id,))
        else:
            cursor.execute("""
                UPDATE items
                SET removal_request_status='rejected',removal_request_reason=NULL,
                    lifecycle_status='active'
                WHERE id=%s AND removal_request_status='pending'
            """,(report_id,))
        if cursor.rowcount != 1:
            connection.rollback()
            return "not_pending"
        connection.commit()
        return "updated"
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        connection.close()
def get_user_reports(user_id):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id AS report_id,item_name,item_description,verification_description,status,
                approval_status,lifecycle_status,removal_request_status,removal_request_reason,
                location,date,mobile_number,image_location,created_at,
                EXISTS (
                    SELECT 1 FROM founders f
                    WHERE f.item_id=items.id AND f.status IN ('matched','returned','approved')
                ) AS found_completion
            FROM items
            WHERE user_id=%s
            ORDER BY created_at DESC,id DESC
        """,(user_id,))
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()

def request_report_removal(report_id,user_id,reason):
    reason=reason.strip() if reason else ""
    if not reason:
        return "invalid"
    if len(reason)>2000:
        return "invalid"
    connection=get_db_connection()
    cursor=None
    try:
        connection.start_transaction()
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id,user_id,lifecycle_status,removal_request_status
            FROM items
            WHERE id=%s AND user_id=%s
            FOR UPDATE
        """,(report_id,user_id))
        report=cursor.fetchone()
        if not report:
            connection.rollback()
            return "missing"
        if report["lifecycle_status"] != "active":
            connection.rollback()
            return "not_active"
        if report["removal_request_status"] == "pending":
            connection.rollback()
            return "already_pending"
        cursor.execute("""
            UPDATE items
            SET removal_request_status='pending',removal_request_reason=%s
            WHERE id=%s AND user_id=%s AND lifecycle_status='active'
        """,(reason,report_id,user_id))
        if cursor.rowcount != 1:
            connection.rollback()
            return "not_active"
        connection.commit()
        return "requested"
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        connection.close()

def get_removal_requests():
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT i.id AS report_id,i.item_name,i.item_description,i.status,i.approval_status,
                i.lifecycle_status,i.removal_request_status,i.removal_request_reason,
                i.location,i.date,i.image_location,i.created_at,
                u.id AS requester_id,u.name AS requester_name,u.username AS requester_username
            FROM items i
            JOIN users u ON u.id=i.user_id
            WHERE i.removal_request_status='pending'
            ORDER BY i.created_at DESC,i.id DESC
        """)
        return cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()

def review_removal_request(report_id,action):
    if action not in ("approve","reject"):
        raise ValueError("Invalid removal action")
    connection=get_db_connection()
    cursor=None
    try:
        connection.start_transaction()
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id,removal_request_status,lifecycle_status
            FROM items
            WHERE id=%s
            FOR UPDATE
        """,(report_id,))
        report=cursor.fetchone()
        if not report:
            connection.rollback()
            return "missing"
        if report["removal_request_status"] != "pending":
            connection.rollback()
            return "not_pending"
        if action=="approve":
            cursor.execute("""
                UPDATE items
                SET removal_request_status='approved',lifecycle_status='removed'
                WHERE id=%s AND removal_request_status='pending'
            """,(report_id,))
        else:
            cursor.execute("""
                UPDATE items
                SET removal_request_status='rejected',removal_request_reason=NULL,
                    lifecycle_status='active'
                WHERE id=%s AND removal_request_status='pending'
            """,(report_id,))
        if cursor.rowcount != 1:
            connection.rollback()
            return "not_pending"
        connection.commit()
        return "updated"
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        connection.close()
def get_report_for_edit(report_id,user_id):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id,user_id,item_name,item_description,verification_description,status,
                approval_status,lifecycle_status,location,date,mobile_number,image_location
            FROM items
            WHERE id=%s AND user_id=%s
        """,(report_id,user_id))
        return cursor.fetchone()
    finally:
        if cursor:
            cursor.close()
        connection.close()

def update_user_report(report_id,user_id,item_name,description,
                       verification_description,location,date,number,new_image_location=None):
    connection=get_db_connection()
    cursor=None
    try:
        connection.start_transaction()
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT id,user_id,approval_status,lifecycle_status
            FROM items
            WHERE id=%s AND user_id=%s
            FOR UPDATE
        """,(report_id,user_id))
        report=cursor.fetchone()
        if not report:
            connection.rollback()
            return "missing"
        if report["approval_status"] not in ("pending","approved"):
            connection.rollback()
            return "not_editable"
        if report["lifecycle_status"] not in ("active",None):
            connection.rollback()
            return "not_editable"

        if new_image_location:
            cursor.execute("""
                UPDATE items
                SET item_name=%s,item_description=%s,verification_description=%s,
                    location=%s,date=%s,mobile_number=%s,image_location=%s
                WHERE id=%s AND user_id=%s
                    AND approval_status IN ('pending','approved')
                    AND (lifecycle_status='active' OR lifecycle_status IS NULL)
            """,(item_name,description,verification_description,location,date,number,
                 new_image_location,report_id,user_id))
        else:
            cursor.execute("""
                UPDATE items
                SET item_name=%s,item_description=%s,verification_description=%s,
                    location=%s,date=%s,mobile_number=%s
                WHERE id=%s AND user_id=%s
                    AND approval_status IN ('pending','approved')
                    AND (lifecycle_status='active' OR lifecycle_status IS NULL)
            """,(item_name,description,verification_description,location,date,number,
                 report_id,user_id))
        if cursor.rowcount != 1:
            connection.rollback()
            return "not_editable"
        connection.commit()
        return "updated"
    except Exception:
        connection.rollback()
        raise
    finally:
        if cursor:
            cursor.close()
        connection.close()
def admin_display(search=None,status=None,item_type=None,claim_status=None,claim_search=None):
    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        cursor.execute("""
            SELECT
                COUNT(*) AS total_items,
                COALESCE(SUM(approval_status = 'pending'), 0) AS pending_approvals,
                COALESCE(SUM(approval_status = 'approved'), 0) AS approved_items,
                COALESCE(SUM(approval_status = 'rejected'), 0) AS rejected_items
            FROM items
        """)
        totals=cursor.fetchone()
        cursor.execute("""
            SELECT COUNT(DISTINCT item_id) AS claimed_items
            FROM claims
            WHERE status IN ('approved','claimed')
        """)
        totals.update(cursor.fetchone())

        query="""
            SELECT i.*, u.name AS reporter_name, u.username AS reporter_username,
                (SELECT GROUP_CONCAT(DISTINCT c.status ORDER BY c.status SEPARATOR ', ')
                 FROM claims c WHERE c.item_id = i.id) AS claim_statuses
            FROM items i
            LEFT JOIN users u ON u.id = i.user_id
            WHERE 1 = 1
        """
        values=[]
        if status:
            query+=" AND i.approval_status = %s"
            values.append(status)
        if item_type:
            query+=" AND i.status = %s"
            values.append(item_type)
        if search:
            query+=""" AND (
                i.item_name LIKE %s
                OR i.item_description LIKE %s
                OR i.location LIKE %s
                OR i.mobile_number LIKE %s
                OR u.name LIKE %s
                OR u.username LIKE %s
            )"""
            values.extend([f"%{search}%"] * 6)
        query+=" ORDER BY i.created_at DESC, i.id DESC"
        cursor.execute(query,values)
        items=cursor.fetchall()

        claims_query="""
            SELECT c.id AS claim_id,c.item_id,c.claimant_id,c.proof_description,
                c.proof_file,c.status AS claim_status,c.created_at,
                claimant.name AS claimant_name,claimant.username AS claimant_username,
                i.item_name,i.item_description,i.location,i.date AS item_date,
                i.status AS item_status,i.approval_status AS item_approval_status
            FROM claims c
            LEFT JOIN users claimant ON claimant.id=c.claimant_id
            LEFT JOIN items i ON i.id=c.item_id
            WHERE 1=1
        """
        claim_values=[]
        if claim_status:
            claims_query+=" AND c.status=%s"
            claim_values.append(claim_status)
        if claim_search:
            claims_query+=" AND (i.item_name LIKE %s OR claimant.name LIKE %s OR claimant.username LIKE %s)"
            claim_values.extend([f"%{claim_search}%"]*3)
        claims_query+=" ORDER BY CASE WHEN c.status='pending' THEN 0 ELSE 1 END,c.created_at DESC,c.id DESC"
        cursor.execute(claims_query,claim_values)
        return totals,items,cursor.fetchall()
    finally:
        if cursor:
            cursor.close()
        connection.close()

def update_item_approval(item_id,approval_status):
    if approval_status not in ("approved","rejected"):
        raise ValueError("Invalid approval status")

    connection=get_db_connection()
    cursor=None
    try:
        cursor=connection.cursor(dictionary=True)
        cursor.execute(
            "UPDATE items SET approval_status=%s WHERE id=%s AND approval_status=%s",
            (approval_status,item_id,"pending")
        )
        if cursor.rowcount == 1:
            connection.commit()
            return "updated"

        cursor.execute("SELECT approval_status FROM items WHERE id=%s",(item_id,))
        if cursor.fetchone() is None:
            return "missing"
        return "not_pending"
    finally:
        if cursor:
            cursor.close()
        connection.close()
