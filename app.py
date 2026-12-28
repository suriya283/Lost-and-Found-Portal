from utility import *
from db import *
from db import admin_display, update_item_approval
from flask import Flask, abort, flash, redirect, render_template, request, send_from_directory, session, url_for
from functools import wraps
import hmac
import mysql.connector
import os
import secrets

app=Flask(__name__)
app.secret_key=os.environ.get("FLASK_SECRET_KEY") or secrets.token_hex(32)
app.config["MAX_CONTENT_LENGTH"]=10*1024*1024

UPLOAD_FOLDER="static/uploads"
app.config["UPLOAD_FOLDER"]=UPLOAD_FOLDER

def generate_csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"]=secrets.token_urlsafe(32)
    return session["_csrf_token"]

@app.context_processor
def inject_csrf_token():
    return {"csrf_token":generate_csrf_token}

@app.before_request
def validate_csrf_token():
    if request.method == "POST":
        submitted_token=request.form.get("csrf_token","")
        expected_token=session.get("_csrf_token","")
        if not submitted_token or not expected_token or not hmac.compare_digest(submitted_token,expected_token):
            abort(400)

def admin_required(view):
    @wraps(view)
    def wrapped_view(*args,**kwargs):
        if not session.get("adminId"):
            flash("Administrator access is required.","error")
            return redirect(url_for("login"))
        return view(*args,**kwargs)
    return wrapped_view

@app.errorhandler(mysql.connector.Error)
def handle_database_error(error):
    app.logger.exception("Database operation failed")
    return "A database error occurred. Please try again later.",500

@app.route('/')
def login():
    return render_template("index.html")
@app.route("/signin", methods=['POST','GET'])
def signin():
    if request.method=="POST":
        res=check_user()
        if res=="admin":
            flash(f"Welcome back {session.get('adminName')}","success")
            return redirect("/admin")
        elif res=="user":
            flash(f"{session.get('name')} You are successfully logged in","success")
            return redirect("/home")
        else:
            flash("Username or password is incorrect","error")
            return redirect("/")
    return render_template("index.html")
@app.route("/signup",methods=["POST","GET"])
def signup():
    if request.method=="POST":
        if register():
            flash("Username is already exists!","error")
            return redirect("/")
        else:
            flash("Successfully registered!","success")
            return redirect("/")
    return render_template("index.html")
@app.route("/home",methods=["GET","POST"])
def home():
    search=request.args.get("search","").strip()[:100]
    status=request.args.get("filter","")
    if search or status:
        datas=search_items(search,status)
    else:
        datas=get_all_item()
    lost_count=sum(1 for item in datas if item["status"]=="lost")
    found_count=sum(1 for item in datas if item["status"]=="found")
    user_claims=get_user_claims(session["id"]) if session.get("id") else []
    user_reports=get_user_reports(session["id"]) if session.get("id") else []
    user_founders=get_user_founders(session["id"]) if session.get("id") else []
    return render_template("home.html",datas=datas,lost_count=lost_count,found_count=found_count,user_claims=user_claims,user_reports=user_reports,user_founders=user_founders)
@app.route("/report",methods=["GET","POST"])
def report_item():
    if request.method=="POST":
        form_type=request.form.get("form_type","")
        if form_type not in ("lost","found"):
            flash("Choose a valid lost or found report type.","error")
        elif item_form(form_type):
            flash(f"Successfully reported the {form_type.title()} item. It is awaiting administrator approval.","success")
        else:
            flash("Complete all required report details while signed in, then try again.","error")
        return redirect(url_for("home"))
    return redirect(url_for("home"))
@app.route("/claim",methods=["POST","GET"])
def claim():
    if request.method=="POST":
        result=claim_details()
        messages={
            "created":("Claim submitted. You can track its status below.","success"),
            "unauthenticated":("Sign in before submitting a claim.","error"),
            "invalid":("Provide a valid ownership description.","error"),
            "invalid_file":("Proof must be a valid PNG, JPG, GIF, WEBP or PDF file, up to 8 MB.","error"),
            "missing":("The requested item could not be found.","error"),
            "unapproved":("This item has not been approved for claims.","error"),
            "unavailable":("Only available found items can be claimed.","error"),
            "own_item":("You cannot claim an item that you reported.","error"),
            "claimed":("This item has already been claimed.","error"),
            "duplicate":("You already have a pending claim for this item.","error")
        }
        message,category=messages.get(result,("The claim could not be submitted.","error"))
        flash(message,category)
    return redirect(url_for("home"))
@app.route("/founder",methods=["POST","GET"])
def founderDetails():
    if request.method=="POST":
        result=founder()
        messages={
            "created":("Found-item submission sent for administrator review.","success"),
            "invalid":("Complete the found-item details while signed in, then try again.","error"),
            "unauthenticated":("Sign in before submitting a found-item report.","error"),
            "missing":("The lost item could not be found.","error"),
            "own_item":("You cannot submit a found-item report for your own listing.","error"),
            "unavailable":("Only approved, active lost items can receive found-item submissions.","error"),
            "duplicate":("You already have a pending or approved submission for this item.","error")
        }
        message,category=messages.get(result,("The found-item submission could not be created.","error"))
        flash(message,category)
    return redirect(url_for("home"))
@app.route("/logout")
def logout():
    session.clear()
    flash("Successfully logged out!","success")
    return redirect("/")
@app.route("/admin")
@admin_required
def admin():
    search=request.args.get("search","").strip()[:100]
    approval_status=request.args.get("approval_status","")
    item_type=request.args.get("item_type","")
    claim_status=request.args.get("claim_status","")
    claim_search=request.args.get("claim_search","").strip()[:100]
    founder_status=request.args.get("founder_status","")
    if (approval_status not in ("","pending","approved","rejected")
            or item_type not in ("","lost","found","clamied")
            or claim_status not in ("","pending","approved","rejected","claimed")
            or founder_status not in ("","pending","approved","rejected")):
        flash("Invalid filter selection.","error")
        return redirect(url_for("admin"))
    totals,items,claims=admin_display(search,approval_status,item_type,claim_status,claim_search)
    removal_requests=get_removal_requests()
    founders=get_founder_submissions(founder_status)
    return render_template(
        "admin.html",
        totals=totals,
        items=items,
        search=search,
        approval_status=approval_status,
        item_type=item_type,
        claims=claims,
        claim_status=claim_status,
        claim_search=claim_search,
        removal_requests=removal_requests,
        founders=founders,
        founder_status=founder_status
    )

@app.route("/admin/claims/<int:claim_id>/<action>",methods=["POST"])
@admin_required
def review_claim(claim_id,action):
    new_status={"approve":"approved","reject":"rejected"}.get(action)
    if not new_status:
        abort(404)
    result=update_claim_status(claim_id,new_status)
    messages={
        "updated":(f"Claim {new_status} successfully.","success"),
        "missing":("The requested claim could not be found.","error"),
        "not_pending":("Only pending claims can be reviewed.","error"),
        "unavailable":("The associated item is no longer eligible for claiming.","error"),
        "already_claimed":("Another claim has already been approved for this item.","error")
    }
    message,category=messages[result]
    flash(message,category)
    claim_status=request.form.get("claim_status","")
    return redirect(url_for("admin",claim_status=claim_status
                            if claim_status in ("","pending","approved","rejected","claimed") else "",
                            _anchor="claims"))

@app.route("/admin/claims/<int:claim_id>/proof")
@admin_required
def view_claim_proof(claim_id):
    proof_file=get_claim_proof_file(claim_id)
    if not proof_file or os.path.basename(proof_file) != proof_file:
        abort(404)
    proof_directory=os.path.join(app.instance_path,"claim_proofs")
    return send_from_directory(proof_directory,proof_file,as_attachment=False)

@app.route("/admin/items/<int:item_id>/<action>",methods=["POST"])
@admin_required
def review_item(item_id,action):
    actions={"approve":"approved","reject":"rejected"}
    new_status=actions.get(action)
    if new_status is None:
        abort(404)
    result=update_item_approval(item_id,new_status)
    if result == "updated":
        flash(f"Item {new_status} successfully.","success")
    elif result == "missing":
        flash("The requested item could not be found.","error")
    else:
        flash("Only pending items can be approved or rejected.","error")
    approval_status=request.form.get("approval_status","")
    item_type=request.form.get("item_type","")
    return redirect(url_for(
        "admin",
        search=request.form.get("search","")[:100],
        approval_status=approval_status if approval_status in ("","pending","approved","rejected") else "",
        item_type=item_type if item_type in ("","lost","found","clamied") else ""
    ))

@app.route("/reports/<int:report_id>/edit",methods=["POST"])
def edit_report(report_id):
    result=edit_report_details(report_id)
    messages={
        "updated":("Report updated successfully.","success"),
        "unauthenticated":("Sign in before editing a report.","error"),
        "invalid":("Provide valid report details.","error"),
        "invalid_file":("Replacement image must be a valid PNG, JPG, GIF or WEBP file, up to 8 MB.","error"),
        "missing":("The report could not be found or does not belong to you.","error"),
        "not_editable":("Only active pending or approved reports can be edited.","error")
    }
    message,category=messages.get(result,("The report could not be updated.","error"))
    flash(message,category)
    return redirect(url_for("home"))

@app.route("/reports/<int:report_id>/removal-request",methods=["POST"])
def request_removal(report_id):
    reason=request.form.get("reason","")
    user_id=session.get("id")
    if not user_id:
        flash("Sign in before requesting removal.","error")
        return redirect(url_for("home"))
    result=request_report_removal(report_id,user_id,reason)
    messages={
        "requested":("Removal request submitted.","success"),
        "invalid":("Provide a removal reason.","error"),
        "missing":("The report could not be found or does not belong to you.","error"),
        "not_active":("Only active reports can request removal.","error"),
        "already_pending":("A removal request is already pending.","error")
    }
    message,category=messages.get(result,("The removal request could not be submitted.","error"))
    flash(message,category)
    return redirect(url_for("home"))

@app.route("/admin/removal-requests/<int:report_id>/<action>",methods=["POST"])
@admin_required
def review_removal(report_id,action):
    if action not in ("approve","reject"):
        abort(404)
    result=review_removal_request(report_id,action)
    if result=="updated":
        flash(f"Removal request {action}d successfully.","success")
    elif result=="missing":
        flash("The requested report could not be found.","error")
    else:
        flash("Only pending removal requests can be reviewed.","error")
    return redirect(url_for("admin",_anchor="removal-requests"))

@app.route("/admin/founders/<int:founder_id>/<action>",methods=["POST"])
@admin_required
def review_founder(founder_id,action):
    if action not in ("approve","reject"):
        abort(404)
    result=review_founder_submission(founder_id,action)
    if result=="updated":
        flash(f"Found-item submission {action}d successfully.","success")
    elif result=="missing":
        flash("The found-item submission could not be found.","error")
    else:
        flash("Only pending found-item submissions can be reviewed.","error")
    founder_status=request.form.get("founder_status","")
    return redirect(url_for("admin",founder_status=founder_status if founder_status in ("","pending","approved","rejected") else "",_anchor="founders"))

if __name__ == "__main__":
    app.run(debug=True)